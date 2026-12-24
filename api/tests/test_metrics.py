import pytest

from weather_api.metrics import comfort_index, dew_point_c, pressure_label


def test_dew_point():
    assert dew_point_c(20, 50) == pytest.approx(9.3, abs=0.1)
    assert dew_point_c(24, 108.16) == 24  # capped at saturation
    assert dew_point_c(24, 0) is None


@pytest.mark.parametrize("args,expected", [
    ((59, 50, 40), "too_cold"), ((81, 50, 60), "too_hot"), ((70, 29, 35), "too_dry"),
    ((75, 65, 66), "too_humid"), ((65, 71, 55), "too_humid"), ((72, 50, 52), "comfortable")])
def test_comfort(args, expected):
    assert comfort_index(*args) == expected


@pytest.mark.parametrize("change,expected", [
    ((-3.1, None), "rapidly_falling"), ((-1.1, None), "falling"), ((0, 9), "steady"),
    ((3, None), "rising"), ((3.1, None), "rapidly_rising"), ((None, -2), "falling"), ((None, None), "unknown")])
def test_pressure_label(change, expected):
    assert pressure_label(*change) == expected
