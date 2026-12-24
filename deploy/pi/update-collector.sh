#!/usr/bin/env bash
# Installs the newest collector that passed CI. Runs on the sensor Pi from a systemd timer.
# Each version gets its own folder; ~/weather-collector points at the live one.
set -euo pipefail

repo=${REPO:-https://github.com/kevcisme/weather_app.git}
branch=deploy/collector
releases=$HOME/weather-releases
live=$HOME/weather-collector
unit=/etc/systemd/system/weather-collector.service

[[ -L $live || ! -e $live ]] || { echo "$live is a real folder; move it away first." >&2; exit 1; }

wanted=$(git ls-remote "$repo" "refs/heads/$branch" | cut -f1)
[[ -n $wanted ]] || { echo "Nothing released yet."; exit 0; }
current=$(basename "$(readlink "$live" || true)")
[[ $wanted != "$current" ]] || exit 0
mkdir -p "$releases"
# Don't retry a version that already failed. A new commit clears it.
[[ $(cat "$releases/failed" 2>/dev/null) != "$wanted" ]] || { echo "Skipping $wanted: it failed before."; exit 0; }

new=$releases/$wanted
fail() { echo "$1" >&2; echo "$wanted" > "$releases/failed"; rm -rf "$new"; exit 1; }

echo "Installing $wanted (now: ${current:-none})"
checkout=$(mktemp -d)
trap 'rm -rf "$checkout"' EXIT
git clone -q --depth 1 --branch "$branch" "$repo" "$checkout"
[[ $(git -C "$checkout" rev-parse HEAD) == "$wanted" ]] || { echo "Branch moved; will retry."; exit 0; }
rm -rf "$new"
rm -rf "$checkout/.git"
cp -R "$checkout" "$new"
chmod 755 "$new"
cd "$new"
"$HOME/.local/bin/uv" venv -q --system-site-packages --python /usr/bin/python3
# No network is worth another try next time, so this does not count as a failed version.
"$HOME/.local/bin/uv" sync -q --frozen --no-dev
DATABASE_URL=unused .venv/bin/weather-collector once || fail "The new version cannot read the sensor."

activate() {
  ln -sfn "$1" "$live"
  sudo install -m 644 "$1/weather-collector.service" "$unit"
  sudo systemctl daemon-reload
  sudo systemctl restart weather-collector
}
healthy() { # still the same process after 20 seconds
  local pid
  pid=$(systemctl show -p MainPID --value weather-collector)
  sleep 20
  [[ $pid != 0 && $(systemctl show -p MainPID --value weather-collector) == "$pid" ]]
}

activate "$new"
if ! healthy; then
  [[ -z $current ]] || activate "$releases/$current"
  fail "The new version did not stay up; went back to ${current:-nothing}."
fi
echo "Running $wanted"
# Keep the three newest versions.
find "$releases" -mindepth 1 -maxdepth 1 -type d ! -name "$wanted" ! -name "${current:-none}" -printf '%T@ %p\n' \
  | sort -rn | tail -n +2 | cut -d' ' -f2- | xargs -r rm -rf
