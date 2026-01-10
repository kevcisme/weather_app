import random
import time

# Retry configuration
MAX_INIT_RETRIES = 5
INIT_RETRY_DELAY_SEC = 2
MAX_READ_RETRIES = 3
READ_RETRY_DELAY_SEC = 0.5


class MockSenseHat:
    """Mock SenseHat for local development without emulator"""
    def get_temperature(self) -> float:
        return 20.0 + random.random() * 5.0
    
    def get_temperature_from_humidity(self) -> float:
        return self.get_temperature()
    
    def get_temperature_from_pressure(self) -> float:
        return self.get_temperature() - 1.0
    
    def get_humidity(self) -> float:
        return 40.0 + random.random() * 20.0
    
    def get_pressure(self) -> float:
        return 1000.0 + random.random() * 26.0


class ResilientSenseHat:
    """
    Wrapper around SenseHat that handles temporary sensor failures gracefully.
    Retries failed reads and can re-initialize the sensor if needed.
    """
    def __init__(self, sense_hat, sense_hat_class):
        self._sense = sense_hat
        self._sense_hat_class = sense_hat_class
        self._consecutive_failures = 0
        self._max_failures_before_reinit = 5
    
    def _reinitialize(self):
        """Attempt to re-initialize the SenseHat after repeated failures."""
        print("Attempting to re-initialize SenseHat...", flush=True)
        for attempt in range(MAX_INIT_RETRIES):
            try:
                self._sense = self._sense_hat_class()
                self._consecutive_failures = 0
                print(f"SenseHat re-initialized successfully on attempt {attempt + 1}", flush=True)
                return True
            except Exception as e:
                print(f"Re-init attempt {attempt + 1}/{MAX_INIT_RETRIES} failed: {e}", flush=True)
                time.sleep(INIT_RETRY_DELAY_SEC)
        return False
    
    def _retry_read(self, read_func, name: str):
        """Execute a sensor read with retry logic."""
        last_error = None
        for attempt in range(MAX_READ_RETRIES):
            try:
                result = read_func()
                self._consecutive_failures = 0
                return result
            except Exception as e:
                last_error = e
                self._consecutive_failures += 1
                if attempt < MAX_READ_RETRIES - 1:
                    print(f"{name} read failed (attempt {attempt + 1}), retrying...", flush=True)
                    time.sleep(READ_RETRY_DELAY_SEC)
        
        # All retries failed - try re-initialization if we've had many failures
        if self._consecutive_failures >= self._max_failures_before_reinit:
            if self._reinitialize():
                # Try one more time after re-init
                try:
                    return read_func()
                except Exception as e:
                    last_error = e
        
        raise last_error
    
    def get_temperature(self) -> float:
        return self._retry_read(self._sense.get_temperature, "Temperature")
    
    def get_temperature_from_humidity(self) -> float:
        return self._retry_read(self._sense.get_temperature_from_humidity, "Temperature (humidity sensor)")
    
    def get_temperature_from_pressure(self) -> float:
        return self._retry_read(self._sense.get_temperature_from_pressure, "Temperature (pressure sensor)")
    
    def get_humidity(self) -> float:
        return self._retry_read(self._sense.get_humidity, "Humidity")
    
    def get_pressure(self) -> float:
        return self._retry_read(self._sense.get_pressure, "Pressure")


def get_cpu_temp() -> float | None:
    """
    Get Raspberry Pi CPU temperature in Celsius.
    Returns None if not on a Pi or unable to read.
    """
    try:
        with open('/sys/class/thermal/thermal_zone0/temp', 'r') as f:
            temp_milli = int(f.read().strip())
            return temp_milli / 1000.0
    except (FileNotFoundError, ValueError, PermissionError):
        return None


def _init_sense_hat_with_retry(sense_hat_class, name: str):
    """Initialize SenseHat with retry logic for transient hardware failures."""
    last_error = None
    for attempt in range(MAX_INIT_RETRIES):
        try:
            sense = sense_hat_class()
            print(f"{name} initialized successfully" + (f" on attempt {attempt + 1}" if attempt > 0 else ""), flush=True)
            return ResilientSenseHat(sense, sense_hat_class)
        except Exception as e:
            last_error = e
            print(f"{name} init attempt {attempt + 1}/{MAX_INIT_RETRIES} failed: {e}", flush=True)
            if attempt < MAX_INIT_RETRIES - 1:
                print(f"Retrying in {INIT_RETRY_DELAY_SEC}s...", flush=True)
                time.sleep(INIT_RETRY_DELAY_SEC)
    raise last_error


def get_sense():
    """
    Get a SenseHat instance with retry logic for initialization.
    Falls back to emulator or mock if hardware is unavailable.
    """
    # Try real SenseHat on Raspberry Pi
    try:
        from sense_hat import SenseHat
        print("Imported sense_hat, initializing hardware with retry...", flush=True)
        return _init_sense_hat_with_retry(SenseHat, "SenseHat")
    except ImportError:
        print("sense_hat module not available", flush=True)
    except Exception as e:
        print(f"Failed to initialize real SenseHat after retries: {e}", flush=True)
    
    # Try emulator
    try:
        from sense_emu import SenseHat
        print("Using sense_emu emulator", flush=True)
        return _init_sense_hat_with_retry(SenseHat, "SenseHat (emulator)")
    except ImportError:
        print("sense_emu module not available", flush=True)
    except Exception as e:
        print(f"Failed to initialize emulator: {e}", flush=True)
    
    # Fallback to mock
    print("Using MockSenseHat for development", flush=True)
    return MockSenseHat()
