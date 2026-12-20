"""Small client for the Bank of Canada Valet API.

Docs: https://www.bankofcanada.ca/valet/docs
No API key is needed. Values come back in percent (2.75 means 2.75%).
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import requests

BASE_URL = "https://www.bankofcanada.ca/valet"
POLICY_RATE = "V39079"  # target for the overnight rate, one value per business day
USER_AGENT = "portfolio-research-client"


def parse_observations(payload: dict, series_id: str) -> pd.Series:
    """Turn a Valet JSON response into a date-indexed Series of floats."""
    dates, values = [], []
    for obs in payload.get("observations", []):
        point = obs.get(series_id)
        if not point or point.get("v") in (None, ""):
            continue  # some dates have no value for a given series
        dates.append(obs["d"])
        values.append(float(point["v"]))
    return pd.Series(values, index=pd.to_datetime(dates), name=series_id).sort_index()


def fetch_series(
    series_id: str, start_date: str, cache_dir: Path, timeout: float = 30
) -> pd.Series:
    """Download one series from `start_date` ('YYYY-MM-DD'), or read the cached copy."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache_file = cache_dir / f"{series_id}_from_{start_date}.json"
    if cache_file.exists():
        return parse_observations(json.loads(cache_file.read_text()), series_id)

    response = requests.get(
        f"{BASE_URL}/observations/{series_id}/json",
        params={"start_date": start_date},
        headers={"User-Agent": USER_AGENT},
        timeout=timeout,
    )
    response.raise_for_status()
    cache_file.write_text(response.text)
    return parse_observations(response.json(), series_id)


def monthly_average(daily: pd.Series) -> pd.Series:
    """Average of the daily values in each month, indexed by the first of the month."""
    monthly = daily.groupby(daily.index.to_period("M")).mean()
    monthly.index = monthly.index.to_timestamp()
    return monthly
