# CI/CD

A merge to `master` tests and deploys only the service whose files changed.

| Service | Files | Workflow | Deployed by |
|---|---|---|---|
| Dashboard | `frontend/` | `dashboard.yml` pushes `ghcr.io/kevcisme/weather-dashboard:master` | `follow-images` CronJob in the cluster, every 2 minutes |
| API | `api/` | `api.yml` pushes `ghcr.io/kevcisme/weather-api:master` | same |
| Collector | `collector/` | `collector.yml` moves the `deploy/collector` branch | `update-collector` timer on the sensor Pi, every 5 minutes |

Changes to `infra/postgres/init/` also run the API and collector tests. Pull requests run tests only.

GitHub never connects to the home network. The cluster and the Pi check for new versions themselves, because the repo is public and a self-hosted runner could run code from a stranger's pull request.

## If a new version is broken

- **Tests fail:** nothing is released.
- **Dashboard or API won't start:** the old pod keeps serving.
- **Collector can't read the sensor, or crashes within 20 seconds:** the Pi goes back to the previous version and skips the bad one.

Otherwise, revert the commit on `master`. A manual `kubectl rollout undo` is overwritten within 2 minutes.

## Checking a deploy

```bash
kubectl --context homelab -n weather logs -l batch.kubernetes.io/cronjob-name=follow-images
kubectl --context homelab -n weather get deploy -o wide
ssh pi@192.168.86.49 journalctl -u update-collector -n 20
```

A workflow can also be run by hand from the Actions tab, on `master`.

## Not automatic

- `deploy/k8s/`: run `deploy/k8s/apply.sh`. It keeps the versions that are running.
- `deploy/pi/`: copy `update-collector.sh` to `/usr/local/bin/update-collector` and the units to `/etc/systemd/system/`.
- Postgres and its schema: see `infra/postgres/README.md`.

## First release

GitHub makes new container packages private. After the first build, set `weather-api` and `weather-dashboard` to public under your profile → Packages → Package settings, or the cluster can't download them.
