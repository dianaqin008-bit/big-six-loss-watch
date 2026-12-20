"""Download the source data and rebuild the small tables the app reads.

Run with:  python build_data.py

Downloads are cached in data/raw/ (not committed), so a second run is fast and
does not hit the sources again. Delete data/raw/ to force a fresh download.
The first run downloads about 70 MB, most of it the Statistics Canada table.

Outputs, all in data/processed/:
  pcl_panel.csv      one row per bank per fiscal year, with the PCL ratio
  macro_monthly.csv  monthly unemployment rate and policy rate
  source_checks.csv  the same figures from two sources, side by side
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from loss_watch import analysis, edgar, osfi, statcan, valet
from loss_watch.banks import BANKS

ROOT = Path(__file__).parent
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"

MILLION = 1_000_000
MACRO_START = "2014-11-01"  # first month of fiscal 2015, a year before the first PCL


def load_pcl() -> pd.DataFrame:
    """Annual PCL per bank from EDGAR, using each bank's own tag."""
    frames = []
    for bank in BANKS:
        facts = edgar.fetch_company_facts(bank["cik"], RAW / "edgar")
        annual = edgar.annual_facts(facts, bank["pcl_tag"])
        frames.append(
            pd.DataFrame(
                {"bank": bank["bank"], "fiscal_year": annual["fiscal_year"], "pcl": annual["value"]}
            )
        )
    return pd.concat(frames, ignore_index=True)


def load_total_assets_from_edgar() -> pd.DataFrame:
    """Year-end total assets as first reported, only used to check OSFI against."""
    frames = []
    for bank in BANKS:
        facts = edgar.fetch_company_facts(bank["cik"], RAW / "edgar")
        # keep="first": OSFI holds the figure as originally filed, not a later restatement.
        assets = edgar.year_end_facts(facts, "Assets", keep="first")
        frames.append(
            pd.DataFrame(
                {
                    "bank": bank["bank"],
                    "fiscal_year": assets["fiscal_year"],
                    "assets_edgar": assets["value"],
                }
            )
        )
    return pd.concat(frames, ignore_index=True)


def load_balance_sheets(first_year: int, last_year: int) -> pd.DataFrame:
    """Year-end loans and total assets per bank from OSFI."""
    osfi_ids = [bank["osfi_id"] for bank in BANKS]
    records = osfi.fetch_balance_sheet_lines(osfi_ids, first_year, last_year, RAW / "osfi")
    table = osfi.balance_sheet_table(records)
    names = {bank["osfi_id"]: bank["bank"] for bank in BANKS}
    table.insert(0, "bank", table["osfi_id"].map(names))
    return table.drop(columns="osfi_id")


def load_macro_monthly() -> pd.DataFrame:
    """Monthly unemployment rate and policy rate, both in percent."""
    unemployment = statcan.read_unemployment_rate(statcan.fetch_table_zip(RAW / "statcan"))
    policy_daily = valet.fetch_series(valet.POLICY_RATE, MACRO_START, RAW / "valet")
    macro = pd.DataFrame(
        {
            "unemployment_rate": unemployment,
            "policy_rate": valet.monthly_average(policy_daily),
        }
    )
    macro = macro[macro.index >= MACRO_START].dropna()
    macro.index.name = "month"
    return macro


def build_source_checks(pcl: pd.DataFrame, balance_sheets: pd.DataFrame) -> pd.DataFrame:
    """Put EDGAR and OSFI side by side where both report the same thing.

    PCL: EDGAR's cash flow tag against OSFI's "charge for impairment".
    Total assets: EDGAR's balance sheet against OSFI's.
    If the per-bank tag mapping were wrong, the PCL columns would disagree.
    """
    osfi_ids = [bank["osfi_id"] for bank in BANKS]
    names = {bank["osfi_id"]: bank["bank"] for bank in BANKS}
    first_year, last_year = int(pcl["fiscal_year"].min()), int(pcl["fiscal_year"].max())
    charge = osfi.fetch_annual_charge_for_impairment(osfi_ids, first_year, last_year, RAW / "osfi")
    charge["bank"] = charge["osfi_id"].map(names)

    checks = pcl.rename(columns={"pcl": "pcl_edgar"}).merge(
        charge[["bank", "fiscal_year", "charge_for_impairment"]].rename(
            columns={"charge_for_impairment": "pcl_osfi"}
        ),
        on=["bank", "fiscal_year"],
        how="left",
    )
    checks = checks.merge(load_total_assets_from_edgar(), on=["bank", "fiscal_year"], how="left")
    checks = checks.merge(
        balance_sheets[["bank", "fiscal_year", "total_assets"]].rename(
            columns={"total_assets": "assets_osfi"}
        ),
        on=["bank", "fiscal_year"],
        how="left",
    )
    return checks


def in_millions(table: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """Convert dollar columns to millions and add a `_millions` suffix."""
    table = table.copy()
    for column in columns:
        table[f"{column}_millions"] = (table[column] / MILLION).round(1)
    return table.drop(columns=columns)


def main() -> None:
    PROCESSED.mkdir(parents=True, exist_ok=True)

    pcl = load_pcl()
    first_year, last_year = int(pcl["fiscal_year"].min()), int(pcl["fiscal_year"].max())
    # One extra year at the start: average loans needs an opening balance.
    balance_sheets = load_balance_sheets(first_year - 1, last_year)
    macro_monthly = load_macro_monthly()

    macro_by_year = pd.DataFrame(
        {
            "unemployment_rate": analysis.fiscal_year_average(macro_monthly["unemployment_rate"]),
            "policy_rate": analysis.fiscal_year_average(macro_monthly["policy_rate"]),
        }
    ).reset_index()

    panel = analysis.build_panel(pcl, balance_sheets[["bank", "fiscal_year", "loans"]], macro_by_year)
    panel = in_millions(panel, ["pcl", "loans", "average_loans"])
    panel = panel[
        [
            "bank",
            "fiscal_year",
            "pcl_millions",
            "loans_millions",
            "average_loans_millions",
            "pcl_ratio_bps",
            "unemployment_rate",
            "policy_rate",
        ]
    ].round({"pcl_ratio_bps": 2, "unemployment_rate": 3, "policy_rate": 3})
    panel.to_csv(PROCESSED / "pcl_panel.csv", index=False)

    macro_monthly.round(3).to_csv(PROCESSED / "macro_monthly.csv")

    checks = build_source_checks(pcl, balance_sheets)
    checks = in_millions(checks, ["pcl_edgar", "pcl_osfi", "assets_edgar", "assets_osfi"])
    checks.to_csv(PROCESSED / "source_checks.csv", index=False)

    print(f"pcl_panel.csv: {len(panel)} rows, fiscal {panel['fiscal_year'].min()}"
          f" to {panel['fiscal_year'].max()}, {panel['bank'].nunique()} banks")
    print(f"macro_monthly.csv: {len(macro_monthly)} months to {macro_monthly.index.max():%Y-%m}")
    pcl_gap = (checks["pcl_edgar_millions"] - checks["pcl_osfi_millions"]).abs().max()
    assets_gap = (checks["assets_edgar_millions"] / checks["assets_osfi_millions"] - 1).abs().max()
    print(f"largest PCL gap, EDGAR vs OSFI: {pcl_gap:,.1f} million")
    print(f"largest total assets gap, EDGAR vs OSFI: {assets_gap:.3%}")


if __name__ == "__main__":
    main()
