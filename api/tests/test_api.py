"""Needs a throwaway Postgres built from infra/postgres/init. TEST_DATABASE_URL is its owner login."""
import os
from datetime import datetime, timedelta, timezone

import psycopg
import pytest
from fastapi.testclient import TestClient

from weather_api import app as app_module

URL = os.getenv("TEST_DATABASE_URL")
needs_db = pytest.mark.skipif(not URL, reason="needs a throwaway Postgres")
# 11:00 in Honolulu. The local day began at 10:00 UTC.
NOW = datetime(2026, 1, 15, 21, 0, tzinfo=timezone.utc)


def add(conn, hours_ago, temp_c=25.0, pressure=1013.0, source="sensor", humidity=50.0):
    conn.execute("INSERT INTO readings (ts, source, temp_c, humidity, pressure) VALUES (%s, %s, %s, %s, %s)",
                 (NOW - timedelta(hours=hours_ago), source, temp_c, humidity, pressure))


@pytest.fixture
def db():
    with psycopg.connect(URL, autocommit=True) as conn:
        conn.execute("TRUNCATE readings, predictions")
        yield conn


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", URL or "postgresql://x@127.0.0.1:1/x")
    monkeypatch.setattr(app_module, "utcnow", lambda: NOW)
    with TestClient(app_module.app) as c:
        yield c


@needs_db
def test_empty_database(db, client):
    assert "error" in client.get("/latest").json()
    assert client.get("/history").json() == {"hours": 24, "count": 0, "readings": []}
    assert client.get("/predictions/latest").json()["predictions"] == []


@needs_db
def test_latest_trend_and_local_day(db, client):
    add(db, 0.1, temp_c=25, pressure=1010)
    add(db, 2.7, temp_c=24, pressure=1019)     # in the 3 h window, but not the closest
    add(db, 3.15, temp_c=23, pressure=1012)    # closest to 3 h before the latest
    add(db, 10.9, temp_c=20)                   # 00:06 local: today
    add(db, 11.1, temp_c=10)                   # 23:54 local: yesterday, though the same UTC day
    add(db, 0.05, temp_c=-6, pressure=0)       # failed read
    add(db, 0.01, temp_c=40, source="mock")
    r = client.get("/latest").json()
    assert (r["temp_c"], r["temp_f"], r["age_seconds"]) == (25, 77, 360)
    assert (r["pressure_trend_3h"], r["pressure_trend_6h"], r["pressure_trend_label"]) == (-2, None, "falling")
    assert (r["daily_temp_min"], r["daily_temp_max"], r["daily_temp_avg"]) == (68, 77, 73.4)


@needs_db
def test_old_reading_has_no_daily_stats(db, client):
    add(db, 24 * 90)
    r = client.get("/latest").json()
    assert r["age_seconds"] == 90 * 86400 and r["daily_temp_min"] is None


@needs_db
def test_history_window_and_order(db, client):
    for h in (1, 5, 30):
        add(db, h)
    body = client.get("/history?hours=24").json()
    assert body["count"] == 2 and body["readings"][0]["ts"] == "2026-01-15T16:00:00Z"
    assert client.get("/history?hours=169").status_code == 422


@needs_db
def test_newest_prediction_only(db, client):
    for days, temp in ((1, 20.0), (2, 30.0), (10, 40.0)):
        for step in (2, 1):
            made = NOW - timedelta(days=days)
            db.execute("INSERT INTO predictions (model_version, made_at, step, target_ts, temp_c) "
                       "VALUES ('v', %s, %s, %s, %s)", (made, step, made + timedelta(hours=step), temp))
    p = client.get("/predictions/latest").json()
    assert [(x["hour_offset"], x["predicted_temp_f"]) for x in p["predictions"]] == [(1, 68), (2, 68)]
    db.execute("DELETE FROM predictions WHERE made_at > %s", (NOW - timedelta(days=5),))
    assert "error" in client.get("/predictions/latest").json()


def test_database_down(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://x@127.0.0.1:1/x")
    with TestClient(app_module.app) as c:
        assert c.get("/healthz").status_code == 200
        assert c.get("/latest").status_code == 503
