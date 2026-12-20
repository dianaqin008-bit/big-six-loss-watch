"""Small client for the SEC EDGAR "company facts" API.

Docs: https://www.sec.gov/search-filings/edgar-application-programming-interfaces

One URL per company returns every number the company has tagged in its
filings, as JSON. The Canadian banks file an annual report on Form 40-F and
tag it with the IFRS taxonomy ("ifrs-full"), in Canadian dollars.

Two things make the raw data awkward, and this module deals with both:

1. The same fact appears many times. Each annual report repeats last year's
   numbers as comparatives, and quarterly reports (Form 6-K) add shorter
   periods under the same tag. `annual_facts` keeps one value per fiscal year.
2. The API only carries standard taxonomy tags. Anything a bank tagged with its
   own custom tag (total loans, for four of the five banks) is not here at all.
   That is why loans come from OSFI instead; see `osfi.py`.

The SEC asks automated clients to identify themselves in the User-Agent header.
Set the SEC_USER_AGENT environment variable to your own name and email before
running `build_data.py`. The default below is a generic placeholder.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

import pandas as pd
import requests

FACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"
USER_AGENT = os.environ.get("SEC_USER_AGENT", "portfolio-research-client")

ANNUAL_FORMS = ("40-F", "40-F/A")  # the annual report and its amendments
PAUSE_SECONDS = 0.5  # the SEC allows 10 requests a second; stay far below it
FISCAL_YEAR_END_MONTH = 10  # all of these banks close their year on October 31


def fetch_company_facts(cik: int, cache_dir: Path, timeout: float = 60) -> dict:
    """Download one company's facts, or read them from the cache if present."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache_file = cache_dir / f"CIK{cik:010d}.json"
    if cache_file.exists():
        return json.loads(cache_file.read_text())

    response = requests.get(
        FACTS_URL.format(cik=cik), headers={"User-Agent": USER_AGENT}, timeout=timeout
    )
    response.raise_for_status()
    cache_file.write_text(response.text)
    time.sleep(PAUSE_SECONDS)
    return response.json()


def _tagged_facts(company_facts: dict, tag: str, taxonomy: str, unit: str) -> pd.DataFrame:
    """Every reported value for one tag, one row per appearance in a filing."""
    concept = company_facts.get("facts", {}).get(taxonomy, {}).get(tag)
    if concept is None:
        raise KeyError(f"{tag} is not in this company's {taxonomy} facts")
    facts = pd.DataFrame(concept["units"][unit])
    if "start" not in facts.columns:
        facts["start"] = None  # balance-sheet tags have an end date only
    for column in ("start", "end", "filed"):
        facts[column] = pd.to_datetime(facts[column])
    return facts


def _one_per_period(facts: pd.DataFrame, keep: str) -> pd.DataFrame:
    """Collapse repeats of the same period end to a single row.

    keep="latest" takes the most recently filed value, so a later restatement
    replaces the original. keep="first" takes the value as first reported.
    """
    if keep not in ("latest", "first"):
        raise ValueError("keep must be 'latest' or 'first'")
    facts = facts.sort_values("filed")
    facts = facts.drop_duplicates("end", keep="last" if keep == "latest" else "first")
    return facts.sort_values("end").reset_index(drop=True)


def annual_facts(
    company_facts: dict,
    tag: str,
    taxonomy: str = "ifrs-full",
    unit: str = "CAD",
    keep: str = "latest",
) -> pd.DataFrame:
    """Full-year values of a flow (income or cash flow item), one per fiscal year.

    Returns columns: fiscal_year, start, end, value, filed.

    A fact counts as annual when it comes from an annual report and its period
    is about a year long. The length check matters because quarterly and
    year-to-date values share the tag. The fiscal year is the year the period
    ends in: the year ended October 31, 2023 is fiscal 2023.
    """
    facts = _tagged_facts(company_facts, tag, taxonomy, unit)
    days = (facts["end"] - facts["start"]).dt.days
    facts = facts[facts["form"].isin(ANNUAL_FORMS) & days.between(350, 380)]
    facts = _one_per_period(facts, keep)
    return pd.DataFrame(
        {
            "fiscal_year": facts["end"].dt.year,
            "start": facts["start"],
            "end": facts["end"],
            "value": facts["val"].astype(float),
            "filed": facts["filed"],
        }
    )


def year_end_facts(
    company_facts: dict,
    tag: str,
    taxonomy: str = "ifrs-full",
    unit: str = "CAD",
    keep: str = "latest",
) -> pd.DataFrame:
    """Year-end values of a balance (a balance-sheet item), one per fiscal year.

    Returns columns: fiscal_year, end, value, filed.

    Only October 31 balances are kept. Annual reports also tag a few opening
    balances on other dates (November 1 after an accounting change, for
    example), and those are not year-end figures.
    """
    facts = _tagged_facts(company_facts, tag, taxonomy, unit)
    is_year_end = (facts["end"].dt.month == FISCAL_YEAR_END_MONTH) & facts["end"].dt.is_month_end
    facts = facts[facts["form"].isin(ANNUAL_FORMS) & facts["start"].isna() & is_year_end]
    facts = _one_per_period(facts, keep)
    return pd.DataFrame(
        {
            "fiscal_year": facts["end"].dt.year,
            "end": facts["end"],
            "value": facts["val"].astype(float),
            "filed": facts["filed"],
        }
    )
