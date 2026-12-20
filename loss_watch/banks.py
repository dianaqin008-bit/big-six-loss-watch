"""The banks this project covers, and where each one's numbers live.

Each bank needs three identifiers:

- `cik`: the SEC's company number, used in the EDGAR company-facts URL. These
  were looked up on EDGAR's own company search on 2026-12-20, not from memory.
- `osfi_id`: the institution number in OSFI's open data (the bank regulator).
- `pcl_tag`: the XBRL tag the bank uses for its provision for credit losses.

Why a tag per bank? The banks file under IFRS, and IFRS has no single tag
called "provision for credit losses". Each bank picks the closest standard tag
for the PCL line in its cash flow statement, and they did not all pick the same
one. Royal, TD, Scotia and CIBC use the "impairment loss" adjustment. BMO uses
the "provisions" adjustment, and its "impairment loss" tag holds something else
(26 million in fiscal 2024, against a PCL of 3,761 million). Using one tag for
everyone would silently give a wrong BMO number, so the mapping is explicit.

National Bank of Canada is the sixth of the Big Six but is not in this list:
it last filed an annual report with the SEC in 2003 and has no XBRL data there.
"""

from __future__ import annotations

IMPAIRMENT_TAG = "AdjustmentsForImpairmentLossReversalOfImpairmentLossRecognisedInProfitOrLoss"
PROVISIONS_TAG = "AdjustmentsForProvisions"

# Ordered by total assets at October 31, 2025, largest first. Charts and
# tables keep this order.
BANKS = [
    {
        "bank": "RBC",
        "name": "Royal Bank of Canada",
        "cik": 1000275,
        "osfi_id": "27997",
        "pcl_tag": IMPAIRMENT_TAG,
    },
    {
        "bank": "TD",
        "name": "Toronto-Dominion Bank",
        "cik": 947263,
        "osfi_id": "27999",
        "pcl_tag": IMPAIRMENT_TAG,
    },
    {
        "bank": "BMO",
        "name": "Bank of Montreal",
        "cik": 927971,
        "osfi_id": "27998",
        "pcl_tag": PROVISIONS_TAG,
    },
    {
        "bank": "Scotiabank",
        "name": "Bank of Nova Scotia",
        "cik": 9631,
        "osfi_id": "28000",
        "pcl_tag": IMPAIRMENT_TAG,
    },
    {
        "bank": "CIBC",
        "name": "Canadian Imperial Bank of Commerce",
        "cik": 1045520,
        "osfi_id": "27996",
        "pcl_tag": IMPAIRMENT_TAG,
    },
]

BANK_ORDER = [b["bank"] for b in BANKS]

# TODO(you): stretch goal 1. National Bank of Canada (OSFI id "28002") can be
# added once PCL comes from OSFI's quarterly income statement instead of EDGAR.
# See `osfi.fetch_annual_charge_for_impairment` for the data point to use.
