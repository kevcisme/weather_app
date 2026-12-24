#!/usr/bin/env bash
# Applies the cluster settings. New versions of the app don't need this: follow-images rolls them out.
set -euo pipefail
cd "$(dirname "$0")"

ns=weather
kube=(kubectl --context "${KUBE_CONTEXT:-homelab}")

# bossserver holds the only copy of the database passwords. The app gets the read-only one.
password=$(ssh -o BatchMode=yes bossserver 'sed -n s/^WEATHER_READER_PASSWORD=//p ~/weather-db/.env')
[[ -n $password ]] || { echo "Could not read the database password from bossserver." >&2; exit 1; }

"${kube[@]}" create namespace "$ns" --dry-run=client -o yaml | "${kube[@]}" apply -f -
"${kube[@]}" -n "$ns" create secret generic weather-db --dry-run=client -o yaml --from-env-file=<(
  echo "DATABASE_URL=postgresql://weather_reader:$password@192.168.86.201:5433/weather"
) | "${kube[@]}" apply -f -

# Keep whatever is running now; on a new cluster, start from the newest build.
image() {
  local running
  running=$("${kube[@]}" -n "$ns" get deployment "$1" --ignore-not-found -o jsonpath='{.spec.template.spec.containers[0].image}')
  echo "${running:-ghcr.io/kevcisme/weather-$1:master}"
}
api=$(image api)
dashboard=$(image dashboard)
sed -e "s|API_IMAGE|$api|" -e "s|DASHBOARD_IMAGE|$dashboard|" weather.yaml | "${kube[@]}" apply -f -

"${kube[@]}" -n "$ns" create configmap follow-images --from-file=follow_images.py --dry-run=client -o yaml | "${kube[@]}" apply -f -
"${kube[@]}" apply -f follow-images.yaml

for name in api dashboard; do
  "${kube[@]}" -n "$ns" rollout status "deployment/$name" --timeout=180s
done
