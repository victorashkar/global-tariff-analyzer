"""Kenneth French data library: daily returns of 12 US industry portfolios and the market.

The raw returns are the library's copyright and are not stored in this repository.
The refresh script downloads them to the git-ignored cache, and only the event-study
results computed from them are kept, with the source named.
"""
import io
import re
import zipfile

import numpy as np

from . import http

BASE = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"
INDUSTRIES_URL = BASE + "12_Industry_Portfolios_daily_CSV.zip"
FACTORS_URL = BASE + "F-F_Research_Data_Factors_daily_CSV.zip"
LIBRARY_URL = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html"
NAMES = {"NoDur": "Consumer non-durables", "Durbl": "Consumer durables and cars", "Manuf": "Manufacturing",
         "Enrgy": "Energy", "Chems": "Chemicals", "BusEq": "Computers and electronics",
         "Telcm": "Telecom and TV", "Utils": "Utilities", "Shops": "Retail and wholesale",
         "Hlth": "Health and drugs", "Money": "Finance", "Other": "Other (mines, building, transport)"}


def parse_first_table(text):
    """(dates, {column: returns in percent}) of the first daily table in a library CSV."""
    header, dates, rows = None, [], []
    for line in text.splitlines():
        cells = [c.strip() for c in line.split(",")]
        if re.fullmatch(r"\d{8}", cells[0]):
            dates.append(int(cells[0]))
            rows.append([float(c) for c in cells[1:len(header) + 1]])
        elif dates:
            break                                   # the second (equal-weighted) table follows
        elif len(cells) > 1:
            header = cells[1:]
    values = np.array(rows)
    values[values <= -99] = np.nan                  # the library's missing-value codes
    return np.array(dates), {name: values[:, i] for i, name in enumerate(header)}


def unzip(body):
    with zipfile.ZipFile(io.BytesIO(body)) as archive:
        return archive.read(archive.namelist()[0]).decode("latin-1")


def join(industries, factors):
    """(dates, {industry: return}, market return) on the days both files have."""
    dates, columns = industries
    factor_dates, factor_columns = factors
    common, i, j = np.intersect1d(dates, factor_dates, return_indices=True)
    market = factor_columns["Mkt-RF"][j] + factor_columns["RF"][j]
    return common, {k: v[i] for k, v in columns.items()}, market


def fetch(**kwargs):
    return join(parse_first_table(unzip(http.get(INDUSTRIES_URL, **kwargs))),
                parse_first_table(unzip(http.get(FACTORS_URL, **kwargs))))
