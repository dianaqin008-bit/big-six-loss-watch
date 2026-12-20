"""The calculations: fiscal years, the PCL ratio, and its sensitivity.

Vocabulary used throughout:

- PCL, provision for credit losses: the expense a bank books in a year for
  loans it expects not to be repaid. It is a judgment about the future, so it
  rises when the outlook gets worse, often before borrowers actually default.
- PCL ratio: PCL divided by loans, in basis points (1 bp = 0.01%). Dividing by
  loans makes a big bank and a small bank comparable.
- Sensitivity: how many basis points the PCL ratio moves, on average, when the
  unemployment rate is one percentage point higher. It is the slope of a
  straight line fitted through one bank's yearly points.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

FISCAL_YEAR_END_MONTH = 10  # the banks' year runs November 1 to October 31
BASIS_POINTS = 10_000
MIN_POINTS_FOR_A_FIT = 3  # two points always fit a line perfectly, which says nothing


def fiscal_year(dates: pd.DatetimeIndex) -> np.ndarray:
    """Bank fiscal year for each date: November and December count toward next year.

    November 2022 to October 2023 is fiscal 2023.
    """
    return np.where(dates.month > FISCAL_YEAR_END_MONTH, dates.year + 1, dates.year)


def fiscal_year_average(monthly: pd.Series) -> pd.Series:
    """Average a monthly series over each bank fiscal year.

    Only fiscal years with all twelve months are returned, so a year that has
    just started cannot show up as a misleading partial average.
    """
    years = pd.Series(fiscal_year(monthly.index), index=monthly.index)
    grouped = monthly.groupby(years)
    averages = grouped.mean()[grouped.count() == 12]
    averages.index.name = "fiscal_year"
    return averages


def add_average_loans(loans: pd.DataFrame) -> pd.DataFrame:
    """Add `average_loans`: the mean of this year-end and the previous one.

    PCL builds up over a whole year, while a loan balance is a snapshot on one
    day. Averaging the opening and closing balance gives a fairer denominator,
    and it matters when a bank buys another bank mid-year and its year-end
    loans jump. The first year of each bank has no opening balance and gets NaN.

    `loans` needs columns: bank, fiscal_year, loans.
    """
    loans = loans.sort_values(["bank", "fiscal_year"]).reset_index(drop=True)
    previous = loans.groupby("bank")["loans"].shift(1)
    # Only use the previous row if it really is the year before.
    consecutive = loans.groupby("bank")["fiscal_year"].diff() == 1
    loans["average_loans"] = ((loans["loans"] + previous) / 2).where(consecutive)
    return loans


def pcl_ratio_bps(pcl, average_loans):
    """PCL as a share of loans, in basis points.

    Example: 2,468 of PCL on 836,000 of average loans is 29.5 bps, meaning the
    bank expensed about 30 cents for every 100 dollars it had lent.
    """
    return pcl / average_loans * BASIS_POINTS


def build_panel(pcl: pd.DataFrame, loans: pd.DataFrame, macro: pd.DataFrame) -> pd.DataFrame:
    """One row per bank per fiscal year, ready for charts and the regression.

    pcl:   bank, fiscal_year, pcl
    loans: bank, fiscal_year, loans (year-end balance)
    macro: fiscal_year, unemployment_rate, policy_rate (fiscal-year averages)

    Rows without an opening loan balance are dropped, since they have no ratio.
    """
    panel = pcl.merge(add_average_loans(loans), on=["bank", "fiscal_year"], how="inner")
    panel = panel.dropna(subset=["average_loans"])
    panel["pcl_ratio_bps"] = pcl_ratio_bps(panel["pcl"], panel["average_loans"])
    panel = panel.merge(macro, on="fiscal_year", how="left")
    return panel.sort_values(["bank", "fiscal_year"]).reset_index(drop=True)


def sensitivity(panel: pd.DataFrame, driver: str = "unemployment_rate") -> pd.DataFrame:
    """Fit a straight line per bank: PCL ratio = intercept + slope x driver.

    Returns one row per bank with:
      observations: how many fiscal years went into the fit
      slope:        bps of PCL ratio per one percentage point of the driver
      slope_error:  standard error of the slope; a slope within about two
                    standard errors of zero cannot be told apart from zero
      r_squared:    share of the year-to-year variation the line explains
      intercept:    the fitted PCL ratio when the driver is zero; only
                    needed to draw the line

    With about ten yearly points per bank this is a description of what
    happened, not a tested model. One unusual year can move the slope a lot.
    """
    rows = []
    for bank, group in panel.groupby("bank", sort=False):
        group = group.dropna(subset=[driver, "pcl_ratio_bps"])
        row = {"bank": bank, "observations": len(group)}
        if len(group) >= MIN_POINTS_FOR_A_FIT and group[driver].nunique() > 1:
            fit = stats.linregress(group[driver], group["pcl_ratio_bps"])
            row.update(
                slope=fit.slope,
                slope_error=fit.stderr,
                r_squared=fit.rvalue**2,
                intercept=fit.intercept,
            )
        else:
            row.update(slope=np.nan, slope_error=np.nan, r_squared=np.nan, intercept=np.nan)
        rows.append(row)
    return pd.DataFrame(rows)


# TODO(you): stretch goal 2, a regression with two drivers per bank:
#     pcl_ratio_bps = a + b1 * unemployment_rate + b2 * policy_rate
# Hints:
#   - statsmodels makes this short:
#         import statsmodels.formula.api as smf
#         fit = smf.ols("pcl_ratio_bps ~ unemployment_rate + policy_rate", data=group).fit()
#     and fit.params, fit.bse and fit.rsquared_adj hold the results.
#   - Count your degrees of freedom first. Ten yearly points and three
#     coefficients leaves seven, so the estimates will be very uncertain.
#     Do stretch goal 1 (quarterly data) before this one.
#   - Unemployment and the policy rate move together (rates were cut when
#     unemployment jumped in 2020), so check their correlation before reading
#     either coefficient on its own.
#   - Think about timing: a rate rise hurts borrowers a year or two later, when
#     their mortgages renew. Try the policy rate lagged by one year.
