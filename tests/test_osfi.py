import pytest

from loss_watch import osfi


def record(bank_id, month, line, value):
    """One row in the shape the Open Government API returns for the M4."""
    return {
        osfi.COL_ID: bank_id,
        osfi.COL_MONTH: month,
        osfi.COL_LINE: line,
        osfi.COL_VALUE: value,
    }


# Synthetic rows, in thousands of dollars like the source.
RECORDS = [
    record("1", "2023-10-31", "0534", "100.00"),  # personal loans
    record("1", "2023-10-31", "0542", "250.00"),  # uninsured mortgages
    record("1", "2023-10-31", "0572", "150.00"),  # business loans
    record("1", "2023-10-31", "0608", None),  # reported blank
    record("1", "2023-10-31", "0666", "999.00"),  # reverse repos: not a loan line here
    record("1", "2023-10-31", "1045", "1200.00"),  # total assets
    record("1", "2024-10-31", "0534", "110.00"),
    record("1", "2024-10-31", "1045", "1300.00"),
    record("2", "2023-10-31", "0534", "40.00"),
    record("2", "2023-10-31", "1045", "90.00"),
]


def test_total_loans_is_the_sum_of_the_loan_lines_in_dollars():
    table = osfi.balance_sheet_table(RECORDS).set_index(["osfi_id", "fiscal_year"])
    # 100 + 250 + 150 thousand; the blank line adds nothing.
    assert table.loc[("1", 2023), "loans"] == pytest.approx(500_000)
    assert table.loc[("1", 2024), "loans"] == pytest.approx(110_000)
    assert table.loc[("2", 2023), "loans"] == pytest.approx(40_000)


def test_reverse_repos_and_total_assets_are_not_counted_as_loans():
    table = osfi.balance_sheet_table(RECORDS).set_index(["osfi_id", "fiscal_year"])
    assert table.loc[("1", 2023), "loans"] < 999_000
    assert table.loc[("1", 2023), "total_assets"] == pytest.approx(1_200_000)
    assert table.loc[("1", 2023), "loan_lines_found"] == 4


def test_loan_lines_leave_out_reverse_repos():
    assert "0666" not in osfi.LOAN_LINES
    assert osfi.TOTAL_ASSETS_LINE not in osfi.LOAN_LINES


def test_october_month_ends():
    assert osfi.october_month_ends(2022, 2024) == ["2022-10-31", "2023-10-31", "2024-10-31"]
