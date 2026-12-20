"""Checks on the committed tables in data/processed/, the ones the app reads."""

from pathlib import Path

import pandas as pd
import pytest

from loss_watch.banks import BANK_ORDER

PROCESSED = Path(__file__).parent.parent / "data" / "processed"


@pytest.fixture(scope="module")
def panel():
    return pd.read_csv(PROCESSED / "pcl_panel.csv")


@pytest.fixture(scope="module")
def checks():
    return pd.read_csv(PROCESSED / "source_checks.csv")


def test_panel_has_one_row_per_bank_and_year(panel):
    assert set(panel["bank"]) == set(BANK_ORDER)
    assert not panel.duplicated(["bank", "fiscal_year"]).any()
    assert panel.notna().all().all()


def test_royal_bank_pcl_matches_its_reported_figure(panel):
    # Royal Bank reported a provision for credit losses of $2,468 million for
    # fiscal 2023 in its Form 40-F, and OSFI's P3 return shows $2,467.6 million.
    row = panel[(panel["bank"] == "RBC") & (panel["fiscal_year"] == 2023)].iloc[0]
    assert row["pcl_millions"] == 2468.0


def test_ratio_column_agrees_with_its_inputs(panel):
    recomputed = panel["pcl_millions"] / panel["average_loans_millions"] * 10_000
    assert recomputed.tolist() == pytest.approx(panel["pcl_ratio_bps"].tolist(), abs=0.01)


def test_edgar_and_osfi_agree_on_pcl_except_for_two_known_years(checks):
    gap = (checks["pcl_edgar_millions"] - checks["pcl_osfi_millions"]).abs()
    differs = checks[gap > 1.0]
    # BMO's fiscal 2016 and 2017 figures differ between the two sources.
    # See "Limitations" in the README.
    assert set(zip(differs["bank"], differs["fiscal_year"])) == {("BMO", 2016), ("BMO", 2017)}


def test_edgar_and_osfi_agree_on_total_assets(checks):
    both = checks.dropna(subset=["assets_edgar_millions", "assets_osfi_millions"])
    assert len(both) >= 40
    ratio = both["assets_edgar_millions"] / both["assets_osfi_millions"]
    assert ratio.tolist() == pytest.approx([1.0] * len(both), abs=1e-4)
