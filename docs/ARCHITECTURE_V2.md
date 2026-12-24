# Architecture v2

Status: in progress, started 2026-12-23. The problems this responds to are in [KNOWN_ISSUES.md](KNOWN_ISSUES.md).

## Goals

- The web app reads from Postgres on bossserver, with data on the DAS.
- The dashboard runs on the Pi Kubernetes cluster.
- The sensor Pi only collects readings.
- S3 holds all the data, as Delta Lake tables. Learning Delta is a goal in itself.

## Overview

```
Sensor Pi → local queue → Postgres (bossserver, DAS) → hourly export (bossserver) → Delta tables on S3
                              ↑↓                                                        ↓
                  API, dashboard, nightly forecast (K8s)                     training, analysis
```

| Part | Runs on | Job |
|---|---|---|
| Collector | Sensor Pi, systemd | Read the HAT every 15 minutes, queue locally, send to Postgres |
| Postgres | bossserver, Docker, port 5433 | Serve the app |
| Export | bossserver | Copy new rows to Delta on S3, hourly |
| API and dashboard | K8s, NodePort | Browser → dashboard → API → Postgres |
| Forecast | K8s CronJob | Read hourly averages, write predictions |

## Decisions

**Postgres is separate from the one `pe-rollup-radar` uses.** That one holds port 5432. Separate instances can be upgraded, restarted and restored independently.

**Postgres won't start without the DAS.** bossserver boots even if the DAS fails to mount. The container refuses to create a missing data folder, so it can't come up empty on the SSD.

**The collector queues first.** Each reading goes to SQLite on the Pi, then to Postgres. Inserts ignore duplicates on `(station, ts)`, so retries are safe. The Pi keeps 30 days after delivery, which covers losing the DAS between exports. It holds no AWS credentials.

**No silent mock data.** In production the collector exits if the HAT is unavailable. Every row has a `source`.

**Postgres stores measurements, not derived values.** Dew point, pressure trend and daily stats are calculated when queried. Days are `Pacific/Honolulu` days; timestamps are stored in UTC.

**Bad rows are kept and flagged.** `is_valid` is computed by the database, so every reader applies the same rule.

**The export follows arrival time (`ingested_at`), not measurement time.** Readings delayed by an outage would otherwise be skipped. Each run re-reads a short overlap and merges, so reruns are safe.

**Deploys are pulled, not pushed.** GitHub tests and builds; the cluster and the Pi fetch what passed. No runner sits inside the home network, because the repo is public. See [deploy/README.md](../deploy/README.md).

## Delta Lake

Uses `deltalake` (delta-rs) with DuckDB or Polars, not Spark. The data is small, about 35,000 rows a year, so this is for learning and tidy storage, not scale.

| Table | Contents |
|---|---|
| bronze | Readings as recorded, including flagged rows |
| silver | Valid readings averaged by hour |
| gold | Predictions, and how they compared with what happened |

- One writer, the export job, so there are no concurrent commits to manage.
- No partitions at first. Daily partitions would recreate today's thousands of tiny files.
- Build it on a local folder on the DAS first, read the `_delta_log` commits by hand, and then move to S3.
- Old `samples/`, `silver/` and `gold/` JSON stays where it is. Delta tables go under a new prefix.

## The existing history

Profiled from S3 on 2026-12-23:

- 16,959 readings from 2025-10-06 to 2026-04-23, and 22 prediction files, the last from 2026-01-24.
- 29 are mock: 24 generated files and 5 constant test readings.
- 11 have pressure 0, all on the first read after a restart. In most of them the temperature is wrong too. The new collector retries these.
- 9 were recorded before calibration, and the first 183 calibrated ones with a 12 °C offset instead of 6.2 °C. They are flagged. The 183 can be recalculated from the raw sensor value.
- Longest gaps: 2025-12-26 to 2026-01-10, and 2026-02-08 to 2026-02-12.
- `lstm_v1_onnx` predictions keep their original, wrong target times.

## Plan

1. Postgres and history import (`infra/postgres/`)
2. New collector on the sensor Pi (`collector/`; running since 2026-12-23)
3. API reads Postgres (`api/`; written, output matches the old backend)
4. API, dashboard and forecast on K8s; retire the web services and GitHub runner on the Pi (done, except the forecast)
5. Delta export, local first and then S3
6. Retrain the forecast from hourly silver

The old S3 upload stays until step 5 has proven itself.

## Open questions

- The Pi was off from 2026-04-23 to 2026-12-23. On boot the old backend stored one reading stamped 2026-04-23T20:46:33Z in S3, before the clock had synced. Ignore it.
- The old prediction timer runs from `/home/pi/apps/weather_app`, which no longer exists, so no forecasts are being made. The K8s job replaces it.
- The DAS is a single disk. Until step 5, the only other copy of new readings is the Pi's queue and the old S3 upload.
- The first calibration compared against one 29 °C reading. It should be rechecked before retraining.
