import os
from datetime import datetime, timedelta, timezone

import psycopg
import pytest

from weather_collector.config import Config
from weather_collector.main import deliver, seconds_until_next
from weather_collector.queue import Queue
from weather_collector.sensor import ATTEMPTS, SensorError, calibrate, open_hat, read

CFG = Config(database_url="unused")
DOWN = "postgresql://x@127.0.0.1:1/x"


class FakeHat:
    def __init__(self, pressures):
        self.pressures = iter(pressures)

    def get_temperature_from_humidity(self): return 38.0
    def get_temperature_from_pressure(self): return 35.2
    def get_humidity(self): return 50.0

    def get_pressure(self):
        p = next(self.pressures)
        if isinstance(p, Exception):
            raise p
        return p


def take(pressures, cpu=40.0):
    return read(FakeHat(pressures), CFG, sleep=lambda s: None, cpu_temp=lambda: cpu)


def reading(minute=0):
    ts = datetime(2020, 1, 1, tzinfo=timezone.utc) + timedelta(minutes=minute)
    return {**take([1013.0]), "ts": ts.isoformat()}


@pytest.fixture
def queue(tmp_path):
    return Queue(str(tmp_path / "q.db"))


def test_zero_pressure_and_errors_are_retried():
    r = take([0, OSError("i2c"), float("nan"), 1013.0])
    assert (r["pressure"], r["temp_c"], r["source"]) == (1013.0, 29.0, "sensor")


def test_gives_up_when_sensor_stays_broken():
    with pytest.raises(SensorError):
        take([0] * ATTEMPTS)


# Recorded by the old backend: (temp_from_pressure, cpu_temp, temp_c), including a CPU-corrected case.
@pytest.mark.parametrize("raw,cpu,expected", [(30.17, 37.0, 23.97), (30.5, 36.02, 24.3), (35.2, 65.0, 28.0)])
def test_calibration_matches_old_backend(raw, cpu, expected):
    assert round(calibrate(raw, cpu, CFG), 2) == expected


def test_no_silent_mock(monkeypatch):
    monkeypatch.setitem(__import__("sys").modules, "sense_hat", None)
    with pytest.raises(ImportError):
        open_hat("sensor")
    with pytest.raises(ValueError):
        Config(database_url="x", source="emulator")


def test_queue_survives_reopen_and_failed_delivery(tmp_path):
    path = str(tmp_path / "q.db")
    Queue(path).add(reading())
    q = Queue(path)
    assert deliver(q, DOWN) is False
    assert q.pending() == [reading()]


def test_prune_keeps_undelivered(queue):
    old, new = reading(0), reading(1)
    queue.add(old), queue.add(new)
    queue.mark_delivered([old])
    queue.db.execute("UPDATE readings SET delivered_at = '2020-01-01' WHERE delivered_at IS NOT NULL")
    queue.prune(30)
    assert queue.pending() == [new]
    assert queue.replay() == 0


def test_schedule():
    assert seconds_until_next(900, 1800) == 900
    assert seconds_until_next(900, 1801.5) == 898.5


@pytest.mark.skipif("TEST_DATABASE_URL" not in os.environ, reason="needs a throwaway Postgres")
def test_delivers_once_and_replays(queue):
    url = os.environ["TEST_DATABASE_URL"]
    rows = [reading(i) for i in range(1201)]  # more than two batches
    for r in rows:
        queue.add(r)

    def stored():
        with psycopg.connect(url) as c:
            return c.execute("SELECT count(*), bool_and(is_valid), min(temp_c) FROM readings "
                             "WHERE ts < '2020-02-01'").fetchone()

    assert deliver(queue, url) and queue.pending_count() == 0
    assert stored() == (1201, True, 29.0)
    assert queue.replay() == 1201
    assert deliver(queue, url) and stored() == (1201, True, 29.0)
