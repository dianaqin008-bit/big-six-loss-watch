import pandas as pd
import pytest

from loss_watch.edgar import annual_facts, year_end_facts

PCL_TAG = "AdjustmentsForImpairmentLossReversalOfImpairmentLossRecognisedInProfitOrLoss"


def fact(end, val, form, filed, start=None):
    """One fact in the shape the EDGAR company-facts API returns."""
    row = {"end": end, "val": val, "form": form, "filed": filed}
    if start:
        row["start"] = start
    return row


# Shape and PCL values copied from Royal Bank's real response (CIK 1000275),
# so no network is needed. The 2,400 "restated" row and the Assets values are
# made up for the test, to exercise the restatement rule.
COMPANY_FACTS = {
    "facts": {
        "ifrs-full": {
            PCL_TAG: {
                "units": {
                    "CAD": [
                        # Fiscal 2023, as first reported
                        fact("2023-10-31", 2_468_000_000, "40-F", "2023-11-30", "2022-11-01"),
                        # Fiscal 2023 again, repeated as a comparative a year later
                        fact("2023-10-31", 2_468_000_000, "40-F", "2024-12-04", "2022-11-01"),
                        # Fiscal 2024
                        fact("2024-10-31", 3_232_000_000, "40-F", "2024-12-04", "2023-11-01"),
                        # A quarter and a nine-month total from quarterly reports
                        fact("2025-01-31", 1_050_000_000, "6-K", "2025-02-27", "2024-11-01"),
                        fact("2025-07-31", 3_355_000_000, "6-K", "2025-08-27", "2024-11-01"),
                        # Synthetic: fiscal 2022 first reported, then restated
                        fact("2022-10-31", 484_000_000, "40-F", "2022-11-30", "2021-11-01"),
                        fact("2022-10-31", 2_400_000_000, "40-F", "2023-11-30", "2021-11-01"),
                    ]
                }
            },
            "Assets": {
                "units": {
                    "CAD": [
                        fact("2023-10-31", 2_000, "40-F", "2023-11-30"),
                        fact("2023-10-31", 2_010, "40-F", "2024-12-04"),  # restated
                        fact("2023-11-01", 1_990, "40-F", "2024-12-04"),  # opening balance
                        fact("2024-01-31", 2_050, "6-K", "2024-02-28"),  # quarter end
                        fact("2024-10-31", 2_170, "40-F", "2024-12-04"),
                    ]
                }
            },
        }
    }
}


def test_annual_facts_keeps_one_full_year_value_per_fiscal_year():
    annual = annual_facts(COMPANY_FACTS, PCL_TAG)
    assert list(annual["fiscal_year"]) == [2022, 2023, 2024]
    # Royal Bank's PCL was $2,468 million in fiscal 2023 and $3,232 million in 2024.
    assert annual.set_index("fiscal_year")["value"][2023] == 2_468_000_000
    assert annual.set_index("fiscal_year")["value"][2024] == 3_232_000_000


def test_annual_facts_ignores_quarterly_and_year_to_date_values():
    annual = annual_facts(COMPANY_FACTS, PCL_TAG)
    assert 1_050_000_000 not in set(annual["value"])
    assert 3_355_000_000 not in set(annual["value"])


def test_latest_filing_wins_by_default_and_first_is_available():
    latest = annual_facts(COMPANY_FACTS, PCL_TAG).set_index("fiscal_year")["value"]
    first = annual_facts(COMPANY_FACTS, PCL_TAG, keep="first").set_index("fiscal_year")["value"]
    assert latest[2022] == 2_400_000_000
    assert first[2022] == 484_000_000


def test_year_end_facts_keeps_only_october_31_balances_from_annual_reports():
    assets = year_end_facts(COMPANY_FACTS, "Assets", keep="first")
    assert list(assets["fiscal_year"]) == [2023, 2024]
    assert list(assets["value"]) == [2_000, 2_170]
    assert list(assets["end"]) == [pd.Timestamp("2023-10-31"), pd.Timestamp("2024-10-31")]


def test_missing_tag_raises_a_clear_error():
    with pytest.raises(KeyError):
        annual_facts(COMPANY_FACTS, "AdjustmentsForProvisions")


def test_unknown_keep_option_raises():
    with pytest.raises(ValueError):
        annual_facts(COMPANY_FACTS, PCL_TAG, keep="middle")
