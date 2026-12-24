import logging
import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone

import psycopg
from fastapi import FastAPI, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from psycopg_pool import ConnectionPool, PoolTimeout

from . import queries

log = logging.getLogger("uvicorn.error")
STATION = os.getenv("STATION", "manoa")
STATION_TZ = os.getenv("STATION_TZ", "Pacific/Honolulu")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Opens in the background, so the API starts, and recovers, even if Postgres is down.
    app.state.pool = ConnectionPool(
        os.environ["DATABASE_URL"], min_size=1, max_size=5, timeout=5, open=False,
        check=ConnectionPool.check_connection,
        kwargs={"connect_timeout": 5, "autocommit": True, "options": "-c statement_timeout=10000"})
    app.state.pool.open()
    yield
    app.state.pool.close()


app = FastAPI(title="Weather API", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET"])


@app.exception_handler(psycopg.OperationalError)
@app.exception_handler(PoolTimeout)
def database_unavailable(request: Request, exc: Exception):
    log.error("database unavailable: %s", exc)
    return JSONResponse({"error": "Database unavailable"}, status_code=503)


@app.get("/healthz")
def healthz():
    """Only says the process is up, so a Postgres outage doesn't restart the API."""
    return {"status": "ok"}


@app.get("/latest")
def get_latest(request: Request):
    """Newest valid reading, however old (see age_seconds), with pressure trend and today's stats."""
    with request.app.state.pool.connection() as conn:
        reading = queries.latest(conn, STATION, STATION_TZ, utcnow())
    return reading or {"error": "No readings found"}


@app.get("/history")
def get_history(request: Request, hours: int = Query(default=24, ge=1, le=168)):
    """Valid readings from the last N hours, oldest first."""
    with request.app.state.pool.connection() as conn:
        readings = queries.history(conn, STATION, hours, utcnow())
    return {"hours": hours, "count": len(readings), "readings": readings}


@app.get("/predictions/latest")
def get_latest_prediction(request: Request):
    """Newest forecast from the last 7 days."""
    with request.app.state.pool.connection() as conn:
        prediction = queries.latest_prediction(conn, STATION, utcnow())
    return prediction or {"error": "No forecast from the last 7 days.", "prediction_timestamp": None, "predictions": []}
