import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Config:
    database_url: str
    queue_path: str = "/var/lib/weather-collector/queue.db"
    source: str = "sensor"  # "mock" must be asked for; there is no automatic fallback
    interval_sec: int = 900
    keep_days: int = 30
    calibration_offset_c: float = 6.2
    cpu_factor_c: float = 2.0

    def __post_init__(self):
        if self.source not in ("sensor", "mock"):
            raise ValueError(f"WEATHER_SOURCE must be 'sensor' or 'mock', not {self.source!r}")
        if self.interval_sec <= 0:
            raise ValueError("SAMPLE_INTERVAL_SEC must be positive")

    @classmethod
    def from_env(cls, env=os.environ) -> "Config":
        return cls(
            database_url=env["DATABASE_URL"],
            queue_path=env.get("QUEUE_PATH", cls.queue_path),
            source=env.get("WEATHER_SOURCE", cls.source),
            interval_sec=int(env.get("SAMPLE_INTERVAL_SEC", cls.interval_sec)),
            keep_days=int(env.get("QUEUE_KEEP_DAYS", cls.keep_days)),
            calibration_offset_c=float(env.get("TEMP_CALIBRATION_OFFSET_C", cls.calibration_offset_c)),
            cpu_factor_c=float(env.get("CPU_TEMP_FACTOR_C", cls.cpu_factor_c)),
        )
