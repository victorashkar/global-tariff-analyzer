# Data

Every real figure in the app comes from one of the public sources below. `scripts/refresh.py` downloads them again;
`data/manifest.json` records, for each, the link, retrieval date, record count and the gaps the download left. The
stored copies are committed, so the tests and the app run offline.

| Source | URL | Licence | Retrieved | Records | Stored in |
|---|---|---|---|---|---|
| World Bank WITS, country profile tables (UNCTAD TRAINS / WTO IDB tariffs): applied and MFN rates and imports by product group | https://wits.worldbank.org | World Bank terms of use; cite WITS | 2026-12-01 | 11,676 | `data/wits/tariffs.csv`, `data/wits/gaps.csv` |
| World Bank WITS country metadata | https://wits.worldbank.org/API/V1/wits/datasource/tradestats-tariff/country/ALL | World Bank terms of use; cite WITS | 2026-12-01 | 235 | `data/countries.csv` |
| USITC Harmonized Tariff Schedule, 2026 Revision 23, headings 9903 (chapter 99) | https://hts.usitc.gov/reststop/exportList?from=9903&to=9904&format=JSON&styles=false | US government work | 2026-12-01 | 637 | `data/hts/chapter99.json` |
| Federal Register API: presidential documents naming the HTS, section 232 and section 301 notices since 20 January 2025 | https://www.federalregister.gov/api/v1/documents.json | US government work | 2026-12-01 | 125 | `data/federal_register/documents.jsonl` |
| World Bank World Development Indicators: GDP and goods exports | https://api.worldbank.org/v2/ | CC BY 4.0 | 2026-12-01 | 235 | `data/worldbank/economy.csv` |
| Kenneth R. French data library, 12 industry portfolios, daily returns | https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html | Returns copyright E. F. Fama and K. R. French; only computed results are stored | 2026-12-01 | 27 events | `data/markets/event_study.json` |
| Merchandise processing fee limits for fiscal 2027 (typed in by hand) | https://public-inspection.federalregister.gov/2026-15530.pdf | US government work | 2026-12-01 | 2 limits | `tariffatlas/customs/fees.py` |

## Typed by hand

- `data/programs.json` gives each tariff action (a group of chapter 99 headings) a status: in force, ended or
  lapsed. Each status carries a quote, and a test checks that the quote appears word for word in a
  stored Federal Register document.
- `data/events.json` lists the 27 signed tariff actions used as event dates, each with a direction (raise or
  lower), and the actions left out with the reason (for example, a day that paused some duties and raised others).
  These choices, and the mapping from product groups to industries, are the author's.

## Synthetic

Two sets of made-up data exist, and every page that shows them says so:

- `data/synthetic/shipments.csv`, the sample of 60 shipments on the "Many shipments" page, made by
  `scripts/make_synthetic_shipments.py`. No real importer's entries are in it.
- The returns that test the event study in `benchmarks/run.py`, made by `scripts/make_synthetic_returns.py` at run
  time and not stored.

## Known gaps

- WITS: 49 of 235 countries and territories have no table of rates charged on all partners; each gap and its reason
  is in `data/wits/gaps.csv` and on the "Sources and gaps" page.
- HTS: the rate text of 65 of 637 chapter 99 headings could not be read into a number; they are listed, not used.
- Federal Register: 21 long documents are cut at 24,000 characters, before their annexes.
