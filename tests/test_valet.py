import pandas as pd
import pytest

from loss_watch.valet import monthly_average, parse_observations

# Shape copied from a real Valet response; no network needed to run this test.
PAYLOAD = {
    "observations": [
        {"d": "2026-12-17", "V39079": {"v": "2.75"}},
        {"d": "2026-12-16", "V39079": {"v": "2.75"}},
        {"d": "2026-12-15"},  # a date with no value for this series
        {"d": "2026-12-14", "V39079": {"v": "3.00"}},
    ]
}


def test_parse_observations_returns_sorted_floats():
    series = parse_observations(PAYLOAD, "V39079")
    assert list(series.values) == [3.00, 2.75, 2.75]
    assert series.index[0] == pd.Timestamp("2026-12-14")
    assert series.index.is_monotonic_increasing


def test_parse_observations_handles_empty_payload():
    assert parse_observations({}, "V39079").empty


def test_monthly_average_weights_each_day_equally():
    # Synthetic: a rate cut from 1.00 to 0.50 after two of four days in March.
    daily = pd.Series(
        [1.0, 1.0, 0.5, 0.5, 0.5],
        index=pd.to_datetime(["2020-03-02", "2020-03-03", "2020-03-04", "2020-03-05", "2020-04-01"]),
    )
    monthly = monthly_average(daily)
    assert monthly[pd.Timestamp("2020-03-01")] == pytest.approx(0.75)
    assert monthly[pd.Timestamp("2020-04-01")] == pytest.approx(0.5)
