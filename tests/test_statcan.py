import zipfile

import pandas as pd

from loss_watch import statcan

HEADER = (
    '"REF_DATE","GEO","Labour force characteristics","Gender","Age group",'
    '"Statistics","Data type","VALUE"\n'
)
# Synthetic rows in the layout of table 14-10-0287. Only two match the filter.
ROWS = [
    '"2020-05","Canada","Unemployment rate","Total - Gender","15 years and over","Estimate","Seasonally adjusted","14.1"',
    '"2020-04","Canada","Unemployment rate","Total - Gender","15 years and over","Estimate","Seasonally adjusted","13.4"',
    '"2020-05","Ontario","Unemployment rate","Total - Gender","15 years and over","Estimate","Seasonally adjusted","13.9"',
    '"2020-05","Canada","Employment rate","Total - Gender","15 years and over","Estimate","Seasonally adjusted","52.1"',
    '"2020-05","Canada","Unemployment rate","Men+","15 years and over","Estimate","Seasonally adjusted","13.8"',
    '"2020-05","Canada","Unemployment rate","Total - Gender","15 to 24 years","Estimate","Seasonally adjusted","29.1"',
    '"2020-05","Canada","Unemployment rate","Total - Gender","15 years and over","Estimate","Unadjusted","13.5"',
    '"2020-05","Canada","Unemployment rate","Total - Gender","15 years and over","Standard error of estimate","Seasonally adjusted","0.2"',
]


def make_zip(folder):
    zip_path = folder / "14100287-eng.zip"
    with zipfile.ZipFile(zip_path, "w") as archive:
        archive.writestr("14100287.csv", HEADER + "\n".join(ROWS) + "\n")
    return zip_path


def test_read_unemployment_rate_keeps_only_the_headline_series(tmp_path):
    series = statcan.read_unemployment_rate(make_zip(tmp_path))
    assert list(series.values) == [13.4, 14.1]  # sorted by month
    assert list(series.index) == [pd.Timestamp("2020-04-01"), pd.Timestamp("2020-05-01")]


def test_keep_series_needs_every_filter_value_to_match():
    table = pd.DataFrame({"GEO": ["Canada", "Canada", "Ontario"], "kind": ["a", "b", "a"]})
    kept = statcan.keep_series(table, {"GEO": "Canada", "kind": "a"})
    assert len(kept) == 1
