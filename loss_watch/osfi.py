"""Bank balance-sheet data from OSFI, the federal bank regulator.

OSFI publishes the returns every bank files with it on the Open Government
portal (https://open.canada.ca, dataset "Banks"). The full files are hundreds
of megabytes, so this module asks the portal's query API for just the rows it
needs: a few banks, a few month-ends, a few lines.

Two returns are used:

- M4, the monthly consolidated balance sheet, for total loans. EDGAR's API does
  not have this number for four of the five banks.
- P3, the quarterly income statement, only as an independent check on the PCL
  figures taken from EDGAR.

Amounts are in thousands of Canadian dollars in the source and are converted to
dollars here. No API key is needed.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import pandas as pd
import requests

API_URL = "https://open.canada.ca/data/api/action/datastore_search"
USER_AGENT = "portfolio-research-client"
M4_RESOURCE = "d0f6040e-671c-4301-a235-e9e7ba164604"  # M4 - Consolidated Balance Sheet
P3_RESOURCE = "027ee7f8-4b87-45cd-a10f-f95d3a5d4e09"  # P3 - Statement of Income
PAGE_SIZE = 1000
PAUSE_SECONDS = 1.0

# Column names in the source are bilingual. These are the ones used here.
COL_ID = "Id"
COL_MONTH = "Calendar Month/Mois civil"
COL_QUARTER = "Fiscal Quarter"
COL_LINE = "Data Point Address/Adresse de point de donnee"
COL_VALUE = "Measure Value/Valeur de mesure"

# The M4 has no "total loans" line, so total loans is the sum of these lines.
# Each is already net of the allowance for credit losses. Left out on purpose:
# reverse repurchase agreements (line 0666), which OSFI files under loans but
# banks report as a separate balance-sheet line, and the "of which" lines,
# which would double count.
LOAN_LINES = {
    "0524": "Non-mortgage loans to Canadian governments",
    "0526": "Non-mortgage loans to foreign governments",
    "0534": "Non-mortgage loans to individuals for non-business purposes",
    "0572": "Non-mortgage loans to individuals and others for business purposes",
    "2057": "Non-mortgage loans to regulated financial institutions",
    "2067": "Lease receivables",
    "2310": "Call and other short loans to investment dealers and brokers",
    "0540": "Residential mortgages, insured",
    "0542": "Residential mortgages, uninsured",
    "0608": "Reverse mortgages",
    "2117": "Non-residential mortgages",
}
TOTAL_ASSETS_LINE = "1045"
CHARGE_FOR_IMPAIRMENT_LINE = "8463"  # P3: OSFI's name for PCL, year to date

THOUSAND = 1_000


def query(resource_id: str, filters: dict, cache_file: Path, timeout: float = 60) -> list[dict]:
    """Rows of one OSFI table that match `filters`, cached as JSON.

    `filters` maps a column name to a value or a list of allowed values. The
    API returns at most PAGE_SIZE rows a call, so this pages until it has them all.
    """
    if cache_file.exists():
        return json.loads(cache_file.read_text())

    records: list[dict] = []
    while True:
        response = requests.get(
            API_URL,
            params={
                "resource_id": resource_id,
                "filters": json.dumps(filters),
                "limit": PAGE_SIZE,
                "offset": len(records),
                "sort": "_id",  # a fixed order, so pages never overlap or skip rows
            },
            headers={"User-Agent": USER_AGENT},
            timeout=timeout,
        )
        response.raise_for_status()
        result = response.json()["result"]
        records.extend(result["records"])
        time.sleep(PAUSE_SECONDS)
        if not result["records"] or len(records) >= result["total"]:
            break

    cache_file.parent.mkdir(parents=True, exist_ok=True)
    cache_file.write_text(json.dumps(records))
    return records


def october_month_ends(first_year: int, last_year: int) -> list[str]:
    """The fiscal year-end dates, as the M4 writes them: '2023-10-31'."""
    return [f"{year}-10-31" for year in range(first_year, last_year + 1)]


def fetch_balance_sheet_lines(
    osfi_ids: list[str], first_year: int, last_year: int, cache_dir: Path
) -> list[dict]:
    """Loan lines and total assets at each October 31, for the given banks."""
    filters = {
        COL_ID: osfi_ids,
        COL_MONTH: october_month_ends(first_year, last_year),
        COL_LINE: list(LOAN_LINES) + [TOTAL_ASSETS_LINE],
    }
    cache_file = cache_dir / f"m4_october_{first_year}_{last_year}.json"
    return query(M4_RESOURCE, filters, cache_file)


def balance_sheet_table(records: list[dict]) -> pd.DataFrame:
    """Total loans and total assets per bank per year end, in dollars.

    Returns columns: osfi_id, fiscal_year, loans, total_assets, loan_lines_found.
    `loan_lines_found` counts how many of the LOAN_LINES the bank reported, so
    a year with missing lines is easy to spot.
    """
    rows = pd.DataFrame(
        {
            "osfi_id": [r[COL_ID] for r in records],
            "fiscal_year": [int(r[COL_MONTH][:4]) for r in records],
            "line": [r[COL_LINE] for r in records],
            # A blank value means the bank reported nothing on that line.
            "value": [float(r[COL_VALUE] or 0) * THOUSAND for r in records],
        }
    )
    is_loan = rows["line"].isin(list(LOAN_LINES))
    keys = ["osfi_id", "fiscal_year"]
    loans = rows[is_loan].groupby(keys)["value"].agg(loans="sum", loan_lines_found="count")
    assets = rows[rows["line"] == TOTAL_ASSETS_LINE].groupby(keys)["value"].sum()
    table = loans.join(assets.rename("total_assets")).reset_index()
    return table[["osfi_id", "fiscal_year", "loans", "total_assets", "loan_lines_found"]]


def fetch_annual_charge_for_impairment(
    osfi_ids: list[str], first_year: int, last_year: int, cache_dir: Path
) -> pd.DataFrame:
    """Full-year "charge for impairment" from the P3, used to check EDGAR's PCL.

    P3 values are year to date, so the fourth-quarter value is the full year.
    Returns columns: osfi_id, fiscal_year, charge_for_impairment (dollars).
    """
    filters = {
        COL_ID: osfi_ids,
        COL_QUARTER: [f"Q4 - {year}" for year in range(first_year, last_year + 1)],
        COL_LINE: CHARGE_FOR_IMPAIRMENT_LINE,
    }
    cache_file = cache_dir / f"p3_q4_charge_{first_year}_{last_year}.json"
    records = query(P3_RESOURCE, filters, cache_file)
    return pd.DataFrame(
        {
            "osfi_id": [r[COL_ID] for r in records],
            "fiscal_year": [int(r[COL_QUARTER][-4:]) for r in records],
            "charge_for_impairment": [float(r[COL_VALUE] or 0) * THOUSAND for r in records],
        }
    )


# TODO(you): stretch goal 1, quarterly data. The P3 has every quarter, not just
# Q4, and the M4 has every month. To build a quarterly panel:
#   1. Ask the P3 for all four quarters. Values are year to date, so one
#      quarter's PCL is this quarter's value minus the previous quarter's
#      (and Q1 is used as is).
#   2. Ask the M4 for January, April, July and October month-ends.
#   3. Annualize the quarterly ratio: PCL for the quarter times 4, over loans.
# This would give about 40 observations per bank instead of 10, and it works
# for National Bank too, which would make the project a true "Big Six".
