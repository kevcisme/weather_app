import math
import random
import time
from datetime import datetime, timezone

from .config import Config

ATTEMPTS = 5
RETRY_DELAY_SEC = 1.0


class SensorError(Exception):
    pass


class MockHat:
    def get_temperature_from_humidity(self): return 35 + random.random()
    def get_temperature_from_pressure(self): return 32 + random.random()
    def get_humidity(self): return 50 + random.random()
    def get_pressure(self): return 1013 + random.random()


def open_hat(source: str):
    if source == "mock":
        return MockHat()
    from sense_hat import SenseHat
    return SenseHat()


def read_cpu_temp() -> float | None:
    try:
        with open("/sys/class/thermal/thermal_zone0/temp") as f:
            return int(f.read()) / 1000
    except (OSError, ValueError):
        return None


def calibrate(temp_from_pressure: float, cpu_temp: float | None, cfg: Config) -> float:
    """Same formula as the old backend, so new and imported temperatures are comparable."""
    cpu_correction = 0.0 if cpu_temp is None else max(0.0, (cpu_temp - 50) / 30 * cfg.cpu_factor_c)
    return temp_from_pressure - cfg.calibration_offset_c - cpu_correction


def read(hat, cfg: Config, sleep=time.sleep, cpu_temp=read_cpu_temp) -> dict:
    """Take one reading, retrying failures. Raises SensorError if none of the attempts work."""
    error = None
    for attempt in range(ATTEMPTS):
        if attempt:
            sleep(RETRY_DELAY_SEC)
        try:
            raw_h, raw_p = hat.get_temperature_from_humidity(), hat.get_temperature_from_pressure()
            humidity, pressure = hat.get_humidity(), hat.get_pressure()
        except Exception as e:  # the HAT library raises several unrelated types
            error = repr(e)
            continue
        # The pressure sensor returns 0 on its first read after startup.
        if not all(map(math.isfinite, (raw_h, raw_p, humidity, pressure))) or pressure <= 0:
            error = f"implausible values: pressure={pressure} humidity={humidity} temp={raw_p}"
            continue
        cpu = cpu_temp()
        return {
            "ts": datetime.now(timezone.utc).isoformat(),
            "source": cfg.source,
            "temp_c": round(calibrate(raw_p, cpu, cfg), 2),
            "humidity": round(humidity, 2),
            "pressure": round(pressure, 2),
            "temp_from_humidity_c": round(raw_h, 2),
            "temp_from_pressure_c": round(raw_p, 2),
            "cpu_temp_c": None if cpu is None else round(cpu, 2),
            "calibration_offset_c": cfg.calibration_offset_c,
        }
    raise SensorError(f"no good reading after {ATTEMPTS} attempts; last problem: {error}")
