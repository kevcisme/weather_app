"""All database reads. `now` is a parameter so past moments can be tested."""
from datetime import datetime, timedelta, timezone

from psycopg import Connection
from psycopg.rows import dict_row

from .metrics import c_to_f, comfort_index, dew_point_c, pressure_label

FIELDS = "ts, temp_c, humidity, pressure, temp_from_humidity_c, temp_from_pressure_c, cpu_temp_c"
PREDICTION_MAX_AGE = timedelta(days=7)


def iso(ts: datetime) -> str:
    return ts.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def to_reading(row: dict) -> dict:
    """Field names are the ones the dashboard already uses."""
    reading = {
        "ts": iso(row["ts"]),
        "temp_c": row["temp_c"],
        "temp_f": c_to_f(row["temp_c"]),
        "humidity": row["humidity"],
        "pressure": row["pressure"],
        "temp_from_humidity": row["temp_from_humidity_c"],
        "temp_from_pressure": row["temp_from_pressure_c"],
        "cpu_temp": row["cpu_temp_c"],
    }
    dew_c = dew_point_c(row["temp_c"], row["humidity"])
    if dew_c is not None:
        dew_f = c_to_f(dew_c)
        reading |= {"dew_point_c": dew_c, "dew_point_f": dew_f,
                    "comfort_index": comfort_index(reading["temp_f"], row["humidity"], dew_f)}
    return reading


def history(conn: Connection, station: str, hours: int, now: datetime) -> list[dict]:
    rows = conn.cursor(row_factory=dict_row).execute(
        f"SELECT {FIELDS} FROM readings WHERE station = %s AND is_valid AND ts >= %s AND ts <= %s ORDER BY ts",
        (station, now - timedelta(hours=hours), now))
    return [to_reading(r) for r in rows]


def latest(conn: Connection, station: str, tz: str, now: datetime) -> dict | None:
    cur = conn.cursor(row_factory=dict_row)
    row = cur.execute(
        f"SELECT {FIELDS} FROM readings WHERE station = %s AND is_valid AND ts <= %s ORDER BY ts DESC LIMIT 1",
        (station, now)).fetchone()
    if row is None:
        return None
    changes = {h: pressure_change(cur, station, row, h) for h in (3, 6)}
    return {
        **to_reading(row),
        "age_seconds": int((now - row["ts"]).total_seconds()),
        "pressure_trend_3h": changes[3],
        "pressure_trend_6h": changes[6],
        "pressure_trend_label": pressure_label(changes[3], changes[6]),
        **daily_stats(cur, station, tz, now),
    }


def pressure_change(cur, station: str, row: dict, hours: int) -> float | None:
    """Change since the reading closest to `hours` ago, if there is one within 30 minutes of that."""
    target = row["ts"] - timedelta(hours=hours)
    window = timedelta(minutes=30)
    before = cur.execute(
        "SELECT pressure FROM readings WHERE station = %s AND is_valid AND ts BETWEEN %s AND %s "
        "ORDER BY abs(extract(epoch FROM ts - %s)) LIMIT 1",
        (station, target - window, target + window, target)).fetchone()
    return None if before is None else round(row["pressure"] - before["pressure"], 2)


def daily_stats(cur, station: str, tz: str, now: datetime) -> dict:
    """Since midnight at the station. All null when there are no readings today."""
    row = cur.execute(
        "SELECT min(temp_c) AS lo, max(temp_c) AS hi, avg(temp_c) AS mean, avg(humidity) AS hum, avg(pressure) AS pres "
        "FROM readings WHERE station = %(station)s AND is_valid AND ts <= %(now)s "
        "AND ts >= date_trunc('day', %(now)s::timestamptz, %(tz)s)",
        {"station": station, "now": now, "tz": tz}).fetchone()

    def r1(value):
        return None if value is None else round(value, 1)

    def f1(value):
        return None if value is None else round(value * 1.8 + 32, 1)

    return {"daily_temp_min": f1(row["lo"]), "daily_temp_max": f1(row["hi"]), "daily_temp_avg": f1(row["mean"]),
            "daily_humidity_avg": r1(row["hum"]), "daily_pressure_avg": r1(row["pres"])}


def latest_prediction(conn: Connection, station: str, now: datetime) -> dict | None:
    rows = conn.cursor(row_factory=dict_row).execute(
        "SELECT p.* FROM predictions p JOIN ("
        "  SELECT station, model_version, made_at FROM predictions"
        "  WHERE station = %s AND made_at <= %s AND made_at >= %s ORDER BY made_at DESC LIMIT 1"
        ") newest USING (station, model_version, made_at) ORDER BY step",
        (station, now, now - PREDICTION_MAX_AGE)).fetchall()
    if not rows:
        return None
    return {
        "prediction_timestamp": iso(rows[0]["made_at"]),
        "model_version": rows[0]["model_version"],
        "prediction_horizon_hours": len(rows),
        "backfilled": rows[0]["backfilled"],
        "predictions": [{
            "hour_offset": r["step"], "predicted_timestamp": iso(r["target_ts"]),
            "predicted_temp_f": c_to_f(r["temp_c"]), "predicted_temp_c": r["temp_c"],
        } for r in rows],
    }
