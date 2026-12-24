# Weather collector

Runs on the sensor Pi. Every 15 minutes it reads the Sense HAT, saves the reading to a local SQLite queue, and sends the queue to Postgres. If Postgres is down, readings wait and are sent later.

If the HAT fails, the process exits and systemd restarts it. It never invents data.

Merges to `master` update it automatically; see [the CI/CD notes](../deploy/README.md). The steps below are for a new Pi.

## Install on the Pi

Copy this folder to `~/weather-releases/manual`, link it with `ln -s ~/weather-releases/manual ~/weather-collector`, then:

```bash
sudo apt update && sudo apt install -y python3-sense-hat libpq5
sudo systemctl enable --now systemd-time-wait-sync
cd ~/weather-collector
uv venv --system-site-packages --python /usr/bin/python3
uv sync --no-dev
sudo install -m 600 /dev/null /etc/weather-collector.env
sudoedit /etc/weather-collector.env
```

Put one line in that file, using `WEATHER_COLLECTOR_PASSWORD` from `~/weather-db/.env` on bossserver:

```
DATABASE_URL=postgresql://weather_collector:PASSWORD@192.168.86.201:5433/weather
```

Take a test reading, which is printed but not stored, and then start the service:

```bash
DATABASE_URL=unused .venv/bin/weather-collector once
sudo cp weather-collector.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now weather-collector
journalctl -u weather-collector -f
```

## If Postgres loses data

The Pi keeps delivered readings for 30 days. To send them all again:

```bash
sudo systemctl stop weather-collector
sudo sh -c 'set -a; . /etc/weather-collector.env; sudo -E -u pi /home/pi/weather-collector/.venv/bin/weather-collector replay'
sudo systemctl start weather-collector
```

## Settings

All optional: `SAMPLE_INTERVAL_SEC` (900), `TEMP_CALIBRATION_OFFSET_C` (6.2), `CPU_TEMP_FACTOR_C` (2.0, or 0 to turn it off), `QUEUE_KEEP_DAYS` (30), `QUEUE_PATH`, `WEATHER_SOURCE` (`sensor`, or `mock` for development).

## Tests

```bash
uv run pytest
```

The delivery test needs a throwaway Postgres built from `infra/postgres/init`, with `TEST_DATABASE_URL` set to its collector login. Don't point it at the real database.
