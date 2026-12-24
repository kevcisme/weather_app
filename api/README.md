# Weather API

Read-only API over the weather Postgres. It serves the same `/latest`, `/history` and `/predictions/latest` as the old backend, so the dashboard works with either. `/healthz` says the process is up.

## Differences from the old backend

- There is no `/current`, because the API no longer runs next to the sensor. The dashboard never used it.
- Mock and failed readings are left out.
- "Today" starts at midnight at the station (`STATION_TZ`, default `Pacific/Honolulu`).
- `/latest` always has the pressure trend, measured against the reading closest to 3 and 6 hours earlier. It returns the newest reading however old it is, with `age_seconds`.
- If Postgres is down, it answers 503.

## Run locally

```bash
export DATABASE_URL="postgresql://weather_reader:$(ssh bossserver 'sed -n s/^WEATHER_READER_PASSWORD=//p ~/weather-db/.env')@192.168.86.201:5433/weather"
uv run uvicorn weather_api.app:app --port 8000
```

## Tests

`uv run pytest`. The database tests **empty the tables**, so point `TEST_DATABASE_URL` only at a throwaway Postgres built from `infra/postgres/init`.
