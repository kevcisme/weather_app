# /// script
# requires-python = ">=3.11"
# dependencies = ["boto3", "psycopg[binary]>=3.2", "python-dotenv"]
# ///
"""Copy the S3 history (samples/ and gold/) into Postgres. Reads S3, never writes to it."""
import json
import os
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import boto3
import psycopg
from botocore.config import Config
from dotenv import dotenv_values

REPO = Path(__file__).resolve().parents[2]
WORKERS = 48
MOCK_FILES = {p.name for p in (REPO / "backend/mock_data").glob("*.json")}


def is_mock(key: str, d: dict) -> bool:
    # Generated files that were uploaded, and the constant reading used in upload tests.
    return key.rsplit("/", 1)[1] in MOCK_FILES or (
        d.get("cpu_temp") is None and (d["temp_c"], d["humidity"], d["pressure"]) == (22.5, 55.0, 1013.25)
    )


def reading_row(key: str, d: dict) -> dict:
    mock = is_mock(key, d)
    raw, cpu = d.get("temp_from_pressure"), d.get("cpu_temp")
    offset = issue = None
    if not mock:
        if raw is None:
            issue = "uncalibrated"
        elif cpu is not None:
            # Undo the CPU correction in collector.py to recover the static offset.
            offset = round(raw - max(0, (cpu - 50) / 30 * 2) - d["temp_c"], 1)
            if offset != 6.2:
                issue = "old_calibration"
    return {
        "ts": d["ts"], "source": "mock" if mock else "sensor", "temp_c": d["temp_c"],
        "humidity": d["humidity"], "pressure": d["pressure"],
        "temp_from_humidity_c": d.get("temp_from_humidity"), "temp_from_pressure_c": raw,
        "cpu_temp_c": cpu, "calibration_offset_c": offset, "issue": issue,
    }


def prediction_rows(d: dict) -> list[dict]:
    return [{
        "model_version": d["model_version"], "made_at": d["prediction_timestamp"], "step": p["hour_offset"],
        "target_ts": p["predicted_timestamp"], "temp_c": p["predicted_temp_c"],
        "backfilled": d.get("backfilled", False),
    } for p in d["predictions"]]


def insert(cur, table: str, rows: list[dict]) -> int:
    if not rows:
        return 0
    before = cur.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
    cols = list(rows[0])
    cur.executemany(
        f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join(f'%({c})s' for c in cols)}) "
        "ON CONFLICT DO NOTHING", rows)
    return cur.execute(f"SELECT count(*) FROM {table}").fetchone()[0] - before


def main() -> None:
    env = {**dotenv_values(REPO / "models/.env"), **os.environ}
    bucket = env.get("S3_BUCKET", "manoa-raspi-weather")
    s3 = boto3.client(
        "s3", aws_access_key_id=env["AWS_ACCESS_KEY_ID"], aws_secret_access_key=env["AWS_SECRET_ACCESS_KEY"],
        region_name=env.get("AWS_REGION", "us-west-2"),
        config=Config(max_pool_connections=WORKERS, retries={"max_attempts": 5}))

    def list_keys(prefix):
        pages = s3.get_paginator("list_objects_v2").paginate(Bucket=bucket, Prefix=prefix)
        return [o["Key"] for page in pages for o in page.get("Contents", []) if o["Key"].endswith(".json")]

    def fetch(key):
        return key, json.loads(s3.get_object(Bucket=bucket, Key=key)["Body"].read())

    # A failed download raises here, before anything is written.
    with ThreadPoolExecutor(WORKERS) as pool:
        samples = list(pool.map(fetch, list_keys("samples/")))
        gold = list(pool.map(fetch, list_keys("gold/")))

    readings = [reading_row(k, d) for k, d in samples]
    predictions = [r for _, d in gold for r in prediction_rows(d)]
    print("readings by source and issue:", dict(Counter((r["source"], r["issue"]) for r in readings)))

    with psycopg.connect(env["DATABASE_URL"]) as conn, conn.cursor() as cur:
        print(f"readings: {len(readings)} in S3, {insert(cur, 'readings', readings)} added")
        print(f"predictions: {len(predictions)} in S3, {insert(cur, 'predictions', predictions)} added")


if __name__ == "__main__":
    main()
