# Weather Postgres

Runs on bossserver, with data on the DAS at `/mnt/storage/postgres/weather`. Listens on `192.168.86.201:5433`.

## First-time setup

Copy this folder to `~/weather-db` on bossserver, then run there:

```bash
mkdir -p /mnt/storage/postgres/weather
umask 077
for r in OWNER COLLECTOR READER; do echo "WEATHER_${r}_PASSWORD=$(openssl rand -hex 24)"; done > .env
docker compose up -d --wait
```

`.env` holds the only copy of the passwords. Don't regenerate it after the first start: Postgres reads it only when the data folder is empty.

## Import the S3 history

From the repo root on a machine with `models/.env`:

```bash
export DATABASE_URL="postgresql://weather_owner:$(ssh bossserver 'sed -n s/^WEATHER_OWNER_PASSWORD=//p ~/weather-db/.env')@192.168.86.201:5433/weather"
uv run infra/postgres/import_s3_history.py
```

It only reads from S3, and re-running it adds nothing twice.

## Open a SQL prompt

```bash
ssh -t bossserver 'cd ~/weather-db && docker compose exec postgres psql -U weather_owner weather'
```

## If it won't start

"bind source path does not exist" means the DAS is not mounted. Mount it, then run `docker compose up -d`. Don't create the folder by hand.
