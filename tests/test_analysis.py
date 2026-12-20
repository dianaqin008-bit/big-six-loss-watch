import numpy as np
import pandas as pd
import pytest

from loss_watch.analysis import (
    add_average_loans,
    build_panel,
    fiscal_year,
    fiscal_year_average,
    pcl_ratio_bps,
    sensitivity,
)


def test_fiscal_year_starts_in_november():
    dates = pd.to_datetime(["2022-10-31", "2022-11-01", "2022-12-15", "2023-01-10", "2023-10-31"])
    assert list(fiscal_year(dates)) == [2022, 2023, 2023, 2023, 2023]


def test_fiscal_year_average_uses_november_to_october():
    # Synthetic: 4.0 for November and December 2022, 7.0 for January to October 2023.
    months = pd.date_range("2022-11-01", "2023-10-01", freq="MS")
    monthly = pd.Series([4.0, 4.0] + [7.0] * 10, index=months)
    averages = fiscal_year_average(monthly)
    assert list(averages.index) == [2023]
    assert averages[2023] == pytest.approx((2 * 4.0 + 10 * 7.0) / 12)  # 6.5


def test_fiscal_year_average_drops_incomplete_years():
    # Fiscal 2023 is complete; fiscal 2024 only has November and December 2023.
    months = pd.date_range("2022-11-01", "2023-12-01", freq="MS")
    averages = fiscal_year_average(pd.Series(5.0, index=months))
    assert list(averages.index) == [2023]


def test_pcl_ratio_matches_hand_calculation_for_rbc_2023():
    # Royal Bank, fiscal 2023, from data/processed/pcl_panel.csv: PCL $2,468M,
    # loans $819,965.0M at the start of the year and $852,772.9M at the end.
    # Average loans = 836,368.95. 2,468 / 836,368.95 = 0.2951% = 29.51 bps.
    average = (819_965.0 + 852_772.9) / 2
    assert pcl_ratio_bps(2_468, average) == pytest.approx(29.51, abs=0.005)


def test_pcl_ratio_is_negative_when_provisions_are_released():
    assert pcl_ratio_bps(-753, 689_283) < 0


def test_average_loans_is_the_mean_of_opening_and_closing_balances():
    loans = pd.DataFrame(
        {"bank": ["A", "A", "A", "B"], "fiscal_year": [2021, 2022, 2023, 2023], "loans": [100.0, 200.0, 260.0, 50.0]}
    )
    result = add_average_loans(loans).set_index(["bank", "fiscal_year"])["average_loans"]
    assert np.isnan(result[("A", 2021)])  # no opening balance for the first year
    assert result[("A", 2022)] == pytest.approx(150.0)
    assert result[("A", 2023)] == pytest.approx(230.0)
    assert np.isnan(result[("B", 2023)])  # bank B has one year only


def test_average_loans_is_not_taken_across_a_gap_in_years():
    loans = pd.DataFrame({"bank": ["A", "A"], "fiscal_year": [2020, 2022], "loans": [100.0, 200.0]})
    result = add_average_loans(loans)
    assert result["average_loans"].isna().all()


def test_build_panel_joins_everything_and_drops_years_without_a_ratio():
    pcl = pd.DataFrame({"bank": ["A", "A"], "fiscal_year": [2022, 2023], "pcl": [3.0, 4.6]})
    loans = pd.DataFrame(
        {"bank": ["A", "A", "A"], "fiscal_year": [2021, 2022, 2023], "loans": [1000.0, 2000.0, 2600.0]}
    )
    macro = pd.DataFrame(
        {"fiscal_year": [2022, 2023], "unemployment_rate": [5.4, 5.3], "policy_rate": [1.3, 4.6]}
    )
    panel = build_panel(pcl, loans, macro)
    assert list(panel["fiscal_year"]) == [2022, 2023]
    assert panel["pcl_ratio_bps"].tolist() == pytest.approx([20.0, 20.0])  # 3/1500 and 4.6/2300
    assert panel["unemployment_rate"].tolist() == [5.4, 5.3]


def test_sensitivity_matches_hand_computed_slope():
    # Synthetic points. By hand: mean x = 6.75, mean y = 33.75,
    # sum of (x - mean x)(y - mean y) = 83.75, sum of (x - mean x)^2 = 8.75,
    # slope = 83.75 / 8.75 = 9.5714, intercept = 33.75 - 9.5714 * 6.75 = -30.857.
    panel = pd.DataFrame(
        {
            "bank": ["A"] * 4,
            "unemployment_rate": [5.0, 6.0, 7.0, 9.0],
            "pcl_ratio_bps": [20.0, 30.0, 25.0, 60.0],
        }
    )
    fit = sensitivity(panel).iloc[0]
    assert fit["observations"] == 4
    assert fit["slope"] == pytest.approx(83.75 / 8.75)
    assert fit["intercept"] == pytest.approx(33.75 - 83.75 / 8.75 * 6.75)
    assert 0 < fit["r_squared"] < 1
    assert fit["slope_error"] > 0


def test_sensitivity_of_a_perfect_line_has_r_squared_one():
    panel = pd.DataFrame(
        {"bank": ["A"] * 3, "unemployment_rate": [5.0, 6.0, 7.0], "pcl_ratio_bps": [10.0, 20.0, 30.0]}
    )
    fit = sensitivity(panel).iloc[0]
    assert fit["slope"] == pytest.approx(10.0)
    assert fit["r_squared"] == pytest.approx(1.0)


def test_sensitivity_gives_no_slope_for_fewer_than_three_points():
    panel = pd.DataFrame(
        {"bank": ["A", "A"], "unemployment_rate": [5.0, 6.0], "pcl_ratio_bps": [10.0, 20.0]}
    )
    fit = sensitivity(panel).iloc[0]
    assert fit["observations"] == 2
    assert np.isnan(fit["slope"])
