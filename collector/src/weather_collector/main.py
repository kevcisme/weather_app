import argparse
import logging
import time

import psycopg

from .config import Config
from .queue import Queue
from .sensor import open_hat, read

log = logging.getLogger("weather_collector")

COLUMNS = ("ts", "source", "temp_c", "humidity", "pressure", "temp_from_humidity_c",
           "temp_from_pressure_c", "cpu_temp_c", "calibration_offset_c")
INSERT = (f"INSERT INTO readings ({', '.join(COLUMNS)}) VALUES ({', '.join(f'%({c})s' for c in COLUMNS)}) "
          "ON CONFLICT (station, ts) DO NOTHING")
RETRY_SEC = 60


def deliver(queue: Queue, database_url: str) -> bool:
    """Send everything pending. Returns False if Postgres could not take it; the queue keeps it."""
    if not queue.pending_count():
        return True
    sent = 0
    try:
        with psycopg.connect(database_url, connect_timeout=10, options="-c statement_timeout=30000",
                             tcp_user_timeout=30000) as conn:
            while batch := queue.pending():
                with conn.cursor() as cur:
                    cur.executemany(INSERT, batch)
                conn.commit()  # mark as delivered only after Postgres has it
                queue.mark_delivered(batch)
                sent += len(batch)
    except psycopg.Error as e:
        log.warning("delivery failed, %d waiting: %s", queue.pending_count(), str(e).strip())
        return False
    log.info("delivered %d", sent)
    return True


def seconds_until_next(interval: int, now: float) -> float:
    """Aim for fixed clock times (:00, :15, ...), so the schedule does not drift."""
    return interval - now % interval


def run(cfg: Config) -> None:
    queue = Queue(cfg.queue_path)
    deliver(queue, cfg.database_url)  # before opening the HAT, so a broken HAT can't hold up old readings
    hat = open_hat(cfg.source)
    while True:
        # A SensorError ends the process. systemd restarts it, which reopens the HAT.
        reading = read(hat, cfg)
        queue.add(reading)
        log.info("read %.2f C, %.1f %%, %.1f hPa", reading["temp_c"], reading["humidity"], reading["pressure"])
        next_read = time.monotonic() + seconds_until_next(cfg.interval_sec, time.time())
        while not deliver(queue, cfg.database_url) and time.monotonic() + RETRY_SEC < next_read:
            time.sleep(RETRY_SEC)
        queue.prune(cfg.keep_days)
        time.sleep(max(0, next_read - time.monotonic()))


def main() -> None:
    parser = argparse.ArgumentParser(prog="weather-collector")
    parser.add_argument("command", nargs="?", default="run", choices=["run", "once", "status", "replay"],
                        help="run: collect forever; once: print one reading without storing it; "
                             "status: count undelivered readings; replay: send all kept readings again")
    command = parser.parse_args().command
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    cfg = Config.from_env()
    if command == "run":
        run(cfg)
    elif command == "once":
        print(read(open_hat(cfg.source), cfg))
    elif command == "status":
        print(f"{Queue(cfg.queue_path).pending_count()} undelivered")
    elif command == "replay":
        print(f"{Queue(cfg.queue_path).replay()} readings will be sent again")


if __name__ == "__main__":
    main()
