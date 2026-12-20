"""Canada's unemployment rate from Statistics Canada's Labour Force Survey.

Table 14-10-0287-01: labour force characteristics, monthly, seasonally adjusted.

Statistics Canada hands out whole tables as a zipped CSV. This one is about
60 MB zipped and over 1 GB unzipped, because it holds every province, age
group and measure since 1976. The project needs one series out of it, so the
file is downloaded once, read in pieces without unzipping it to disk, and
filtered down to about 600 rows.
"""

from __future__ import annotations

import zipfile
from pathlib import Path

import pandas as pd
import requests

TABLE_ID = "14100287"
DOWNLOAD_INFO_URL = (
    f"https://www150.statcan.gc.ca/t1/wds/rest/getFullTableDownloadCSV/{TABLE_ID}/en"
)
USER_AGENT = "portfolio-research-client"

# The one series to keep: the headline national unemployment rate.
SERIES_FILTER = {
    "GEO": "Canada",
    "Labour force characteristics": "Unemployment rate",
    "Gender": "Total - Gender",
    "Age group": "15 years and over",
    "Statistics": "Estimate",
    "Data type": "Seasonally adjusted",
}


def fetch_table_zip(cache_dir: Path, timeout: float = 300) -> Path:
    """Download the full table zip unless it is already cached. Returns its path."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    zip_path = cache_dir / f"{TABLE_ID}-eng.zip"
    if zip_path.exists():
        return zip_path

    headers = {"User-Agent": USER_AGENT}
    # The first call does not return the data, only the address of the zip file.
    info = requests.get(DOWNLOAD_INFO_URL, headers=headers, timeout=60)
    info.raise_for_status()
    zip_url = info.json()["object"]

    with requests.get(zip_url, headers=headers, timeout=timeout, stream=True) as response:
        response.raise_for_status()
        with open(zip_path, "wb") as file:
            for chunk in response.iter_content(chunk_size=1 << 20):
                file.write(chunk)
    return zip_path


def keep_series(table: pd.DataFrame, series_filter: dict = SERIES_FILTER) -> pd.DataFrame:
    """Rows of a Statistics Canada table that match every value in the filter."""
    keep = pd.Series(True, index=table.index)
    for column, wanted in series_filter.items():
        keep &= table[column] == wanted
    return table[keep]


def read_unemployment_rate(zip_path: Path) -> pd.Series:
    """Monthly unemployment rate in percent, indexed by the first day of the month."""
    columns = ["REF_DATE", "VALUE"] + list(SERIES_FILTER)
    pieces = []
    with zipfile.ZipFile(zip_path) as archive:
        with archive.open(f"{TABLE_ID}.csv") as file:
            # Reading 500,000 rows at a time keeps memory use small.
            for chunk in pd.read_csv(file, usecols=columns, chunksize=500_000):
                pieces.append(keep_series(chunk))
    rows = pd.concat(pieces)
    series = pd.Series(
        rows["VALUE"].astype(float).values,
        index=pd.to_datetime(rows["REF_DATE"], format="%Y-%m"),
        name="unemployment_rate",
    )
    return series.sort_index()
