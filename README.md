# Big Six Loss Watch

A scorecard that compares how the big Canadian banks' loan-loss provisions react to the economy.

<!-- TODO(you): add a screenshot or GIF of the app here, and the live link once deployed. -->

> **Five banks, not six.** The app covers RBC, TD, BMO, Scotiabank and CIBC. National Bank of Canada is left out because it does not file annual reports with the SEC (its last Form 40-F on EDGAR is from 2003), so EDGAR has no figures for it. See the roadmap for how to add it.

## The question

Every year a bank sets aside money for loans it expects not to be repaid. That expense is the provision for credit losses (PCL). When the economy weakens, PCL rises and profit falls. Whose PCL, as a share of loans, is most sensitive to unemployment? Credit-risk teams ask this to size stress losses, and equity analysts ask it to forecast earnings.

## Findings

- Loan-loss provisions jumped at every bank in fiscal 2020, when average unemployment rose from 5.7% to 9.2%. The PCL ratio was about 1.9 to 3.2 times its fiscal 2019 level at all five banks. At TD, for example, it went from 44.5 to 100.7 basis points of average loans.
- The data cannot rank the banks by how sensitive they are to unemployment. The slopes range from 3.8 (CIBC) to 10.6 (Scotiabank) basis points per point of unemployment, but with only 9 or 10 yearly points per bank every error bar overlaps the others. Leaving out one year, fiscal 2021, raises every slope by about 40% to 110%.
- Unemployment is not the whole story. In fiscal 2025 average unemployment (6.9%) was lower than in fiscal 2016 (7.1%), yet the PCL ratio was higher at all four banks that have 2016 data: TD 46.0 against 40.4, BMO 53.4 against 22.6, Scotiabank 60.9 against 49.4 and CIBC 40.8 against 35.7. Interest rates were much higher in fiscal 2023 to 2025 than in 2016, which is one possible reason, but this project does not test it.

## Results from the first run (2026-12-20)

These are the numbers the code produced, stated without interpretation. They cover 49 bank-years: fiscal 2016 to 2025 for four banks and fiscal 2017 to 2025 for RBC.

PCL ratio, in basis points of average loans (100 bps = 1%):

| Fiscal year | RBC | TD | BMO | Scotiabank | CIBC | Unemployment (avg) |
|---|---|---|---|---|---|---|
| 2016 | n/a | 40.4 | 22.6 | 49.4 | 35.7 | 7.1% |
| 2017 | 21.8 | 36.3 | 20.7 | 44.0 | 25.0 | 6.5% |
| 2018 | 23.5 | 38.6 | 17.8 | 48.0 | 23.9 | 5.9% |
| 2019 | 31.2 | 44.5 | 21.5 | 51.6 | 33.8 | 5.7% |
| 2020 | 68.0 | 100.7 | 67.8 | 99.9 | 62.6 | 9.2% |
| 2021 | -10.9 | -3.0 | 0.4 | 28.8 | 3.7 | 7.9% |
| 2022 | 6.3 | 13.4 | 6.2 | 19.8 | 21.8 | 5.4% |
| 2023 | 29.5 | 33.2 | 36.1 | 45.3 | 38.4 | 5.3% |
| 2024 | 35.2 | 44.9 | 56.4 | 53.1 | 36.8 | 6.2% |
| 2025 | 43.1 | 46.0 | 53.4 | 60.9 | 40.8 | 6.9% |

Sensitivity: the slope of each bank's PCL ratio on the unemployment rate, in bps per percentage point, with its standard error.

| Bank | Fiscal years | Slope, all years | Std. error | R squared | Slope without fiscal 2021 | Std. error | R squared |
|---|---|---|---|---|---|---|---|
| RBC | 9 | 5.8 | 6.1 | 0.12 | 12.1 | 2.9 | 0.74 |
| TD | 10 | 10.1 | 6.7 | 0.22 | 17.1 | 3.3 | 0.79 |
| BMO | 10 | 6.4 | 6.0 | 0.13 | 11.2 | 4.9 | 0.42 |
| Scotiabank | 10 | 10.6 | 4.7 | 0.39 | 15.0 | 3.2 | 0.76 |
| CIBC | 10 | 3.8 | 4.2 | 0.10 | 8.0 | 2.3 | 0.63 |

Caveats that go with these numbers:

- **Nine or ten points per bank is very little.** Using all years, only Scotiabank's slope is more than two standard errors from zero, and every bank's error bar overlaps every other bank's. The data cannot rank the banks with any confidence.
- **One year changes the answer.** Leaving out fiscal 2021 raises every slope, by about 40% (Scotiabank) to about 110% (RBC and CIBC). That is a sign the straight line is fragile, not that the second set of numbers is the right one.
- **Fiscal 2020 drives the fit.** It is the only year with average unemployment above 8%, so each line is mostly a line between 2020 and everything else.

Checks on the data, also from this run:

- PCL from EDGAR matches OSFI's "charge for impairment" to within $0.6 million in 47 of 49 bank-years. The two exceptions are BMO in fiscal 2016 (EDGAR $771M, OSFI $815M) and fiscal 2017 (EDGAR $746M, OSFI $775M). See Limitations.
- Total assets from EDGAR match OSFI to within $1.3 million (on balance sheets above $500 billion) in all 46 bank-years where EDGAR has the figure.
- CIBC is the one bank whose total loans are in EDGAR's API. Its EDGAR figure is 0.4% to 0.9% higher than the OSFI loan total used here, for fiscal 2018 to 2025.

## Run it

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

The app reads the small tables in `data/processed/`, so it runs offline.

Refresh the data from the sources (downloads about 70 MB the first time, then uses the cache in `data/raw/`):

```bash
export SEC_USER_AGENT="Your Name your.email@example.com"   # the SEC asks for this
python build_data.py
```

Run the tests:

```bash
pytest
```

## How it works

| File | What it does |
|---|---|
| `loss_watch/banks.py` | The five banks, their SEC and OSFI identifiers, and the XBRL tag each one uses for PCL |
| `loss_watch/edgar.py` | Downloads a bank's tagged figures from SEC EDGAR and keeps one value per fiscal year |
| `loss_watch/osfi.py` | Gets loans and total assets from OSFI's monthly balance sheet |
| `loss_watch/statcan.py` | Pulls the unemployment rate out of Statistics Canada's Labour Force Survey table |
| `loss_watch/valet.py` | Downloads the policy rate from the Bank of Canada |
| `loss_watch/analysis.py` | Fiscal-year averages, the PCL ratio, and the sensitivity slope |
| `loss_watch/charts.py` | Builds the Plotly charts |
| `build_data.py` | Runs the downloads and writes the tables in `data/processed/` |
| `app.py` | The Streamlit page that ties it together |
| `tests/` | Checks the calculations by hand and the committed data against a reported figure |

**PCL.** Each bank's annual report on SEC Form 40-F is tagged in XBRL, so every number has a machine-readable label. IFRS has no single label for "provision for credit losses", and the banks did not all choose the same one: RBC, TD, Scotiabank and CIBC use an "impairment loss" tag, BMO uses a "provisions" tag. `banks.py` holds that mapping. Each figure also appears several times (this year, then again next year as a comparative, plus quarterly values under the same tag), so `edgar.py` keeps only full-year values from annual reports and one per fiscal year.

**Loans.** EDGAR's API only carries standard tags, and four of the five banks tag total loans with a custom one, so the number is not there. Loans come from OSFI instead: the sum of eleven loan lines on the monthly balance sheet (return M4) at October 31, already net of the allowance for credit losses. Reverse repurchase agreements are left out because banks report them separately from loans.

**PCL ratio.** PCL for the fiscal year, divided by the average of loans at the start and end of the year, in basis points. The average is used because PCL accumulates over twelve months while a loan balance is a one-day snapshot.

**Aligning the economy.** The banks' fiscal year ends October 31. Unemployment and the policy rate are averaged over the same twelve months, November to October.

**Sensitivity.** For each bank, a straight line is fitted through its yearly points (PCL ratio against unemployment). The slope is the sensitivity. The standard error says how uncertain that slope is.

## Data

| What | Source | ID | Frequency |
|---|---|---|---|
| PCL, total assets | [SEC EDGAR company-facts API](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) | CIKs 1000275 (RBC), 947263 (TD), 927971 (BMO), 9631 (Scotiabank), 1045520 (CIBC) | Annual (Form 40-F) |
| Loans, total assets | [OSFI, "Banks" dataset on open.canada.ca](https://open.canada.ca/data/en/dataset/91ed76b4-a1a2-4f87-9c4c-59cd64f7a9de) | Return M4, lines listed in `osfi.py` | Monthly (October used) |
| PCL cross-check | Same OSFI dataset | Return P3, line 8463 | Quarterly (Q4 used) |
| Unemployment rate | [Statistics Canada, Labour Force Survey](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1410028701) | Table 14-10-0287-01, vector v2062815 | Monthly |
| Policy rate | [Bank of Canada Valet API](https://www.bankofcanada.ca/valet/docs) | `V39079` | Daily, averaged by month |

None of these needs an account or a key. The SEC asks automated clients to identify themselves, which is what the `SEC_USER_AGENT` variable is for. On the first run the API accepted the generic default, but the SEC's main website refused it, so set your own before relying on it.

Licences and attribution: the OSFI figures contain information licensed under the Open Government Licence - Canada. The unemployment rate is adapted from Statistics Canada, Table 14-10-0287-01, retrieved 2026-12-20, under the Statistics Canada Open Licence; this does not constitute an endorsement by Statistics Canada of this project. The policy rate is from the Bank of Canada. Both licences allow reuse with attribution, which is why the small tables in `data/processed/` are committed.

When this was run on 2026-12-20, the banks' fiscal 2026 annual reports had been filed (early December 2026) but their figures were not yet in EDGAR's API, so the data ends at fiscal 2025.

## Limitations

- **Very few observations.** Nine or ten yearly points per bank, covering one downturn. The slopes describe this period and should not be read as forecasts.
- **Five banks.** National Bank of Canada is missing because it is not in EDGAR.
- **Two sources in one ratio.** PCL is from EDGAR and loans are from OSFI. OSFI's loan total follows the regulator's definitions and can differ from the "Loans, net of allowance" line in a bank's own annual report. It has not been compared with the annual reports line by line.
- **BMO, fiscal 2016 and 2017.** EDGAR and OSFI disagree by $44 million and $29 million. EDGAR's values come from the comparative columns of BMO's fiscal 2018 report, the first one filed in XBRL, so the likely reason is a restatement, but this has not been confirmed against the filings.
- **PCL is not only about loans.** The total includes small provisions on securities and off-balance-sheet commitments, and the denominator leaves out acceptances, which banks usually include when they publish their own PCL ratio.
- **Accounting changed in fiscal 2018.** Under IFRS 9 banks provision for expected losses, including on loans that are still performing, so PCL reacts to forecasts. Fiscal 2016 and 2017 used the older incurred-loss rules and are not fully comparable.
- **Unemployment is one driver of many.** Interest rates, house prices, each bank's mix of mortgages, cards and business loans, and its share of lending outside Canada all matter and are not modelled.
- **Acquisitions.** BMO bought Bank of the West in fiscal 2023 and RBC bought HSBC Canada in fiscal 2024. Both raise loans and add one-time provisions in the year of purchase.

## Roadmap

- [x] PCL from EDGAR with a per-bank tag mapping
- [x] Loans from OSFI, PCL ratio in basis points
- [x] Unemployment and policy rate aligned to the fiscal year
- [x] Scorecard app with sensitivity slopes and their uncertainty
- [x] Write the Findings section
- [ ] Deploy on Streamlit Community Cloud and link it above
- [ ] Compare the OSFI loan totals with each bank's annual report, and settle the BMO 2016 and 2017 difference
- [ ] Quarterly data from OSFI (returns P3 and M4), which also adds National Bank and makes it a true Big Six
- [ ] A per-bank regression with both unemployment and the policy rate
