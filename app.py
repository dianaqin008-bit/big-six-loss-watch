"""Big Six Loss Watch: Streamlit app.

Run with:  streamlit run app.py

The app reads the small tables in data/processed/, so it works offline.
Run `python build_data.py` to refresh them from the sources.
"""

from pathlib import Path

import pandas as pd
import streamlit as st

from loss_watch import analysis, charts
from loss_watch.banks import BANK_ORDER

PROCESSED = Path(__file__).parent / "data" / "processed"

st.set_page_config(page_title="Big Six Loss Watch", page_icon="🏦", layout="wide")


@st.cache_data
def load_panel() -> pd.DataFrame:
    return pd.read_csv(PROCESSED / "pcl_panel.csv")


@st.cache_data
def load_macro() -> pd.DataFrame:
    return pd.read_csv(PROCESSED / "macro_monthly.csv", parse_dates=["month"], index_col="month")


@st.cache_data
def load_checks() -> pd.DataFrame:
    return pd.read_csv(PROCESSED / "source_checks.csv")


panel = load_panel()
macro = load_macro()
banks = [bank for bank in BANK_ORDER if bank in set(panel["bank"])]
years = sorted(int(year) for year in panel["fiscal_year"].unique())

# ---- Inputs -----------------------------------------------------------------
with st.sidebar:
    st.header("Robustness check")
    left_out = st.multiselect(
        "Fiscal years to leave out of the fitted lines",
        options=years,
        default=[],
        # Always keep enough years in for a line to be fitted.
        max_selections=len(years) - analysis.MIN_POINTS_FOR_A_FIT,
        help=(
            "With about ten points per bank, one year can change the answer. "
            "Try leaving out 2021, when unemployment was still high but banks "
            "were releasing the provisions they built in 2020."
        ),
    )
    st.caption(
        "Left-out years stay on the charts in grey. They are only removed "
        "from the fitted lines and the sensitivity table."
    )

fit_data = panel[~panel["fiscal_year"].isin(left_out)]
fits = analysis.sensitivity(fit_data)
fits = fits.set_index("bank").reindex(banks).reset_index()

# ---- Headline ---------------------------------------------------------------
st.title("Big Six Loss Watch")
st.caption(
    "How strongly do the big Canadian banks' provisions for credit losses (PCL) "
    "react to unemployment? Annual data for fiscal years ending October 31. "
    "Covers five of the Big Six: National Bank of Canada is not in the SEC data."
)

latest_year = years[-1]
latest = panel[panel["fiscal_year"] == latest_year].sort_values("pcl_ratio_bps")
peak = panel.loc[panel["pcl_ratio_bps"].idxmax()]

col1, col2, col3 = st.columns(3)
col1.metric("Highest PCL ratio in the data", f"{peak['pcl_ratio_bps']:.0f} bps")
col2.metric(f"Highest in fiscal {latest_year}", f"{latest.iloc[-1]['pcl_ratio_bps']:.0f} bps")
col3.metric(f"Lowest in fiscal {latest_year}", f"{latest.iloc[0]['pcl_ratio_bps']:.0f} bps")
st.caption(
    f"{peak['bank']} in fiscal {peak['fiscal_year']:.0f} had the highest ratio. "
    f"In fiscal {latest_year}, {latest.iloc[-1]['bank']} was highest and "
    f"{latest.iloc[0]['bank']} lowest. 100 basis points (bps) is 1% of loans."
)

# ---- PCL ratio over time ----------------------------------------------------
st.subheader("Provisions as a share of loans")
st.plotly_chart(charts.pcl_ratio_panels(panel, banks), width="stretch")
st.caption(
    "PCL for the fiscal year divided by the average of opening and closing loans. "
    "A negative value means the bank released provisions it had booked earlier. "
    "Sources: PCL from SEC EDGAR (Form 40-F), loans from OSFI's monthly balance sheet."
)

# TODO(you): stretch goal 1. Once osfi.py can build a quarterly panel, add a
# radio button here to switch these charts between annual and quarterly data,
# and add National Bank as a sixth panel.

# ---- The economy ------------------------------------------------------------
st.subheader("The economy over the same years")
left, right = st.columns(2)
with left:
    st.markdown("**Unemployment rate**")
    st.plotly_chart(charts.monthly_line(macro["unemployment_rate"], charts.BLUE), width="stretch")
    st.caption(
        "Canada, ages 15 and over, seasonally adjusted, monthly to "
        f"{macro.index[-1]:%B %Y}. Source: Statistics Canada."
    )
with right:
    st.markdown("**Bank of Canada policy rate**")
    st.plotly_chart(
        charts.monthly_line(macro["policy_rate"], charts.ORANGE, label_peak=False),
        width="stretch",
    )
    st.caption(
        "Target for the overnight rate, monthly average to "
        f"{macro.index[-1]:%B %Y}. Source: Bank of Canada."
    )

# ---- Sensitivity ------------------------------------------------------------
st.subheader("Do provisions move with unemployment?")
st.plotly_chart(charts.sensitivity_panels(panel, fits, banks, left_out), width="stretch")
st.caption(
    "Each dot is one fiscal year. The grey line is a straight-line fit for that bank. "
    "Its slope is the bank's sensitivity: the change in PCL ratio for each extra "
    "percentage point of unemployment."
)

left, right = st.columns(2)
with left:
    st.markdown("**Sensitivity by bank, with its uncertainty**")
    st.plotly_chart(charts.slope_chart(fits), width="stretch")
    st.caption(
        "Dot: the slope. Bar: two standard errors either side. A bar that crosses "
        "zero means the data cannot rule out no relationship at all."
    )
with right:
    st.markdown("**Summary table**")
    st.dataframe(
        fits[["bank", "observations", "slope", "slope_error", "r_squared"]],
        column_config={
            "bank": "Bank",
            "observations": st.column_config.NumberColumn("Fiscal years used"),
            "slope": st.column_config.NumberColumn("Slope (bps per point)", format="%.1f"),
            "slope_error": st.column_config.NumberColumn("Standard error", format="%.1f"),
            "r_squared": st.column_config.NumberColumn("R squared", format="%.2f"),
        },
        hide_index=True,
    )
    st.warning(
        f"Each slope comes from only {int(fits['observations'].min())} to "
        f"{int(fits['observations'].max())} yearly points. Treat the ranking as a "
        "description of this period, not a prediction."
    )

# TODO(you): stretch goal 2. Add the two-driver regression (unemployment and the
# policy rate) from analysis.py here, as a second table next to this one.

# ---- Tables and method ------------------------------------------------------
with st.expander("The data behind the charts"):
    st.dataframe(
        panel,
        column_config={
            "bank": "Bank",
            "fiscal_year": st.column_config.NumberColumn("Fiscal year", format="%d"),
            "pcl_millions": st.column_config.NumberColumn("PCL ($M)", format="%.0f"),
            "loans_millions": st.column_config.NumberColumn("Year-end loans ($M)", format="%.0f"),
            "average_loans_millions": st.column_config.NumberColumn(
                "Average loans ($M)", format="%.0f"
            ),
            "pcl_ratio_bps": st.column_config.NumberColumn("PCL ratio (bps)", format="%.1f"),
            "unemployment_rate": st.column_config.NumberColumn("Unemployment (%)", format="%.2f"),
            "policy_rate": st.column_config.NumberColumn("Policy rate (%)", format="%.2f"),
        },
        hide_index=True,
    )

with st.expander("How the numbers were checked"):
    st.markdown(
        "PCL and total assets are each reported to two places: the SEC (EDGAR) and "
        "the Canadian regulator (OSFI). The two should agree. This table puts them "
        "side by side, in millions of dollars."
    )
    st.dataframe(load_checks(), hide_index=True)

with st.expander("How it works"):
    st.markdown(
        """
**PCL ratio** = provision for credit losses for the fiscal year, divided by the
average of loans at the start and end of the year, times 10,000 to express it
in basis points.

**Fiscal years** end October 31. Unemployment and the policy rate are averaged
over the same twelve months (November to October), so fiscal 2020 covers
November 2019 to October 2020.

**Sensitivity** is the slope of a straight line fitted through one bank's
yearly points, with the PCL ratio on the vertical axis and unemployment on the
horizontal axis.

**Five banks, not six.** National Bank of Canada does not file annual reports
with the SEC, so it has no PCL figure in EDGAR.
"""
    )
