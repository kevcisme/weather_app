#!/usr/bin/env bash
# Builds the images, loads them onto every worker (there is no registry) and rolls them out.
set -euo pipefail
cd "$(dirname "$0")/../.."

ns=weather
kube=(kubectl --context "${KUBE_CONTEXT:-homelab}")

# The image tag is the commit, so uncommitted code would be mislabelled.
[[ -z $(git status --porcelain) ]] || { echo "Commit your changes first." >&2; exit 1; }
tag=$(git rev-parse --short HEAD)

# bossserver holds the only copy of the database passwords. The app gets the read-only one.
password=$(ssh -o BatchMode=yes bossserver 'sed -n s/^WEATHER_READER_PASSWORD=//p ~/weather-db/.env')
[[ -n $password ]] || { echo "Could not read the database password from bossserver." >&2; exit 1; }

images=("docker.io/library/weather-api:$tag" "docker.io/library/weather-dashboard:$tag")
pids=()
docker build --platform linux/arm64 --provenance=false -t "${images[0]}" api & pids+=($!)
docker build --platform linux/arm64 --provenance=false -t "${images[1]}" frontend & pids+=($!)
# Wait for each one separately: a bare `wait` would hide failures.
for pid in "${pids[@]}"; do wait "$pid"; done

nodes=$("${kube[@]}" get nodes -l '!node-role.kubernetes.io/control-plane' \
  -o jsonpath='{.items[*].status.addresses[?(@.type=="InternalIP")].address}')
pids=()
for node in $nodes; do
  echo "Loading images onto $node"
  docker save "${images[@]}" | ssh "pi@$node" sudo ctr -n k8s.io images import - & pids+=($!)
done
for pid in "${pids[@]}"; do wait "$pid"; done

"${kube[@]}" create namespace "$ns" --dry-run=client -o yaml | "${kube[@]}" apply -f -
"${kube[@]}" -n "$ns" create secret generic weather-db --dry-run=client -o yaml --from-env-file=<(
  echo "DATABASE_URL=postgresql://weather_reader:$password@192.168.86.201:5433/weather"
) | "${kube[@]}" apply -f -

sed "s|TAG_PLACEHOLDER|$tag|" deploy/k8s/weather.yaml | "${kube[@]}" apply -f -
for name in api dashboard; do
  "${kube[@]}" -n "$ns" rollout status "deployment/$name" --timeout=180s
done
