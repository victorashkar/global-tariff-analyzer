"""Kenneth French data library: daily returns of 12 and of 49 US industry portfolios, and the market.

The raw returns are the library's copyright and are not stored in this repository.
The refresh script (or the Airflow DAG airflow/dags/refresh_markets.py) downloads them to the git-ignored
cache (.cache/french), and only the event-study results computed from them are kept, with the source named.
The placebo step reads the same cached files, so both use one download.

The two sets sort the same firms (by SIC code) into 12 broad or 49 narrow industries. Both are joined to the
one market return of the factors file, so an industry's abnormal return means the same in either set.
"""
import io
import re
import zipfile

import numpy as np

from . import http

BASE = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"
INDUSTRIES_URL = BASE + "12_Industry_Portfolios_daily_CSV.zip"
INDUSTRIES_49_URL = BASE + "49_Industry_Portfolios_daily_CSV.zip"
# Each set of industry portfolios: number of industries -> file.
SETS = {12: INDUSTRIES_URL, 49: INDUSTRIES_49_URL}
FACTORS_URL = BASE + "F-F_Research_Data_Factors_daily_CSV.zip"
LIBRARY_URL = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html"
NAMES = {"NoDur": "Consumer non-durables", "Durbl": "Consumer durables and cars", "Manuf": "Manufacturing",
         "Enrgy": "Energy", "Chems": "Chemicals", "BusEq": "Computers and electronics",
         "Telcm": "Telecom and TV", "Utils": "Utilities", "Shops": "Retail and wholesale",
         "Hlth": "Health and drugs", "Money": "Finance", "Other": "Other (mines, building, transport)"}
# The library's own names of the 49 industries (Siccodes49), in the file's column order.
NAMES_49 = {"Agric": "Agriculture", "Food": "Food products", "Soda": "Candy and soda", "Beer": "Beer and liquor",
            "Smoke": "Tobacco products", "Toys": "Recreation", "Fun": "Entertainment",
            "Books": "Printing and publishing", "Hshld": "Consumer goods", "Clths": "Apparel",
            "Hlth": "Healthcare", "MedEq": "Medical equipment", "Drugs": "Pharmaceutical products",
            "Chems": "Chemicals", "Rubbr": "Rubber and plastic products", "Txtls": "Textiles",
            "BldMt": "Construction materials", "Cnstr": "Construction", "Steel": "Steel works",
            "FabPr": "Fabricated products", "Mach": "Machinery", "ElcEq": "Electrical equipment",
            "Autos": "Automobiles and trucks", "Aero": "Aircraft", "Ships": "Shipbuilding, railroad equipment",
            "Guns": "Defense", "Gold": "Precious metals", "Mines": "Non-metallic and industrial metal mining",
            "Coal": "Coal", "Oil": "Petroleum and natural gas", "Util": "Utilities", "Telcm": "Communication",
            "PerSv": "Personal services", "BusSv": "Business services", "Hardw": "Computers",
            "Softw": "Computer software", "Chips": "Electronic equipment", "LabEq": "Measuring and control equipment",
            "Paper": "Business supplies", "Boxes": "Shipping containers", "Trans": "Transportation",
            "Whlsl": "Wholesale", "Rtail": "Retail", "Meals": "Restaurants, hotels, motels", "Banks": "Banking",
            "Insur": "Insurance", "RlEst": "Real estate", "Fin": "Trading", "Other": "Almost nothing"}
NAMES_BY_SET = {12: NAMES, 49: NAMES_49}


def file_name(url):
    return url.rsplit("/", 1)[1]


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


def download(url, cache, **kwargs):
    """One library file into `cache` (a directory); returns its bytes."""
    body = http.get(url, **kwargs)
    cache.mkdir(parents=True, exist_ok=True)
    (cache / file_name(url)).write_bytes(body)
    return body


def fetch(cache=None, sets=tuple(SETS), **kwargs):
    """Download the factors file and each set's industry file: {set: (dates, industries, market)}. With `cache`
    (a directory), keep the zip files there as well."""
    bodies = {}
    for key, url in [("factors", FACTORS_URL)] + [(size, SETS[size]) for size in sets]:
        bodies[key] = download(url, cache, **kwargs) if cache is not None else http.get(url, **kwargs)
    factors = parse_first_table(unzip(bodies["factors"]))
    return {size: join(parse_first_table(unzip(bodies[size])), factors) for size in sets}


def cached(cache, sets=tuple(SETS)):
    """{set: returns} from the zip files a refresh left in `cache`, or None when any of them is missing."""
    paths = {key: cache / file_name(url) for key, url in [("factors", FACTORS_URL)] + [(s, SETS[s]) for s in sets]}
    if not all(path.exists() for path in paths.values()):
        return None
    factors = parse_first_table(unzip(paths["factors"].read_bytes()))
    return {size: join(parse_first_table(unzip(paths[size].read_bytes())), factors) for size in sets}
