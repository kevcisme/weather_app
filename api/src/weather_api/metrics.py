"""Values derived from measurements. Dew point and comfort match the old backend."""
import math


def c_to_f(c: float) -> float:
    return round(c * 1.8 + 32, 2)


def dew_point_c(temp_c: float, humidity: float) -> float | None:
    """Magnus formula. The sensor can overshoot 100 % near saturation, so cap it there."""
    if humidity <= 0:
        return None
    a, b = 17.27, 237.7
    alpha = a * temp_c / (b + temp_c) + math.log(min(humidity, 100) / 100)
    return round(b * alpha / (a - alpha), 2)


def comfort_index(temp_f: float, humidity: float, dew_f: float) -> str:
    if temp_f < 60:
        return "too_cold"
    if temp_f > 80:
        return "too_hot"
    if humidity < 30:
        return "too_dry"
    if dew_f > 65 or humidity > 70:
        return "too_humid"
    return "comfortable"


def pressure_label(change_3h: float | None, change_6h: float | None) -> str:
    change = change_3h if change_3h is not None else change_6h
    if change is None:
        return "unknown"
    if change < -3:
        return "rapidly_falling"
    if change < -1:
        return "falling"
    if change <= 1:
        return "steady"
    if change <= 3:
        return "rising"
    return "rapidly_rising"
