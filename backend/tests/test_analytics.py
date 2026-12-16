from app.analytics import forecast_series


def test_forecast_returns_nonnegative_values_and_interval():
    result = forecast_series([10, 12, 11, 14, 15, 14, 17, 19, 18, 20], horizon=4)
    assert len(result["values"]) == 4
    assert all(value >= 0 for value in result["values"])
    assert all(low <= value <= high for low, value, high in zip(result["lower"], result["values"], result["upper"]))


def test_forecast_handles_empty_and_short_series():
    assert forecast_series([], horizon=3)["method"] == "unavailable"
    short = forecast_series([7], horizon=3)
    assert short["values"] == [7, 7, 7]


def test_forecast_is_explicit_about_method_and_error():
    result = forecast_series([20, 21, 19, 20, 22, 24, 23, 25])
    assert result["method"] in {"persistence", "linear_trend"}
    assert result["mae"] is not None
