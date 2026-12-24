#!/usr/bin/env bash
# weather_collector: the sensor Pi. weather_reader: API, dashboard, exports.
set -euo pipefail
psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" \
  -v collector_pw="$WEATHER_COLLECTOR_PASSWORD" -v reader_pw="$WEATHER_READER_PASSWORD" <<'SQL'
CREATE ROLE weather_collector LOGIN PASSWORD :'collector_pw';
CREATE ROLE weather_reader LOGIN PASSWORD :'reader_pw';
-- SELECT is needed for INSERT ... ON CONFLICT DO NOTHING.
GRANT SELECT, INSERT ON readings TO weather_collector;
GRANT SELECT ON readings, predictions TO weather_reader;
SQL
