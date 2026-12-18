"""A WTO Schedule's HS edition converted to the trade's (HS2022) in SQLite, as the app shows it.

Each Schedule read line by line is printed in an older edition of the Harmonized System (data/wto/bound_editions.csv:
the EU's, Japan's and China's in HS2002, India's, Mexico's and Brazil's in HS2007, Canada's and Korea's in HS2012),
while US exports by code are HS2022. A code the Schedule does not print finds its lines by walking the WCO's
correlation tables (the dbt seed hs_correlations, read by sources/hs_correlation.py) from the Schedule's edition to
HS2022: tariffatlas/sql/bound_chain_walk.sql. The rules, the same in the dbt mart bound_rates_by_group and the PySpark
job bound_rates:

* the Schedule prints the code: its own lines (matched directly);
* it does not, but one code it prints ends on it (renumbered, or split into several new codes): the new code takes
  that code's lines and bounds as they are;
* several codes it prints end on it (merged): the new code is bound at the highest of their bounds, the lowest kept
  beside it, flagged 'merged, bounds differ' when they differ; unbound if any of them is, per unit if any is;
* no code: unmatched.

The database is built the first time it is asked for, from the stored files, and kept.
"""
import csv
import sqlite3
import threading
from pathlib import Path

from .paths import HS_CORRELATIONS
from .tariff_book import query

EXPORT_FILES = ("us_exports_hs6.csv", "us_exports_bound_hs6.csv")
LIMIT = 12


def _csv(path):
    with Path(path).open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


class BoundConversion:
    def __init__(self, data, groups, correlations=HS_CORRELATIONS):
        """`data` the data folder (wto/ and hs/ under it); `groups` [(first chapter, last chapter, product group)]."""
        self.data, self.groups, self.correlations = Path(data), groups, Path(correlations)
        self.lock = threading.Lock()
        self._connection = None

    def available(self):
        wto, hs = self.data / "wto", self.data / "hs"
        return all(p.exists() for p in (wto / "bound_lines.csv", wto / "bound_places.csv",
                                         wto / "bound_editions.csv", hs / "hs6_codes.csv", self.correlations))

    def connection(self):
        if self._connection is None:
            self._connection = self.build()
        return self._connection

    def build(self):
        wto, hs = self.data / "wto", self.data / "hs"
        db = sqlite3.connect(":memory:", check_same_thread=False)
        db.executescript(query("bound_chain_schema.sql"))
        db.executemany("INSERT INTO hs_correlation VALUES (?, ?, ?, ?, ?, ?, ?)",
                       [(r["from_edition"], r["to_edition"], r["from_hs6"], r["to_hs6"], int(r["partial"]),
                         r["relation"], int(r["page"])) for r in _csv(self.correlations)])
        db.executemany("INSERT INTO hs6_code VALUES (?, ?)", [(r["edition"], r["hs6"]) for r in _csv(hs / "hs6_codes.csv")])
        # The CTS repeats a few lines; the first is kept, as the Spark job and the dbt mart do.
        db.executemany("INSERT OR IGNORE INTO bound_line VALUES (?, ?, ?, ?, ?)",
                       [(r["schedule"], r["line"], r["hs6"], r["kind"],
                         float(r["bound_rate"]) if r["bound_rate"] else None) for r in _csv(wto / "bound_lines.csv")])
        db.executemany("INSERT INTO bound_place VALUES (?, ?)",
                       [(r["schedule"], r["place"]) for r in _csv(wto / "bound_places.csv")])
        db.executemany("INSERT INTO bound_edition VALUES (?, ?)",
                       [(r["schedule"], r["hs_edition"]) for r in _csv(wto / "bound_editions.csv")])
        places = {r["place"] for r in _csv(wto / "bound_places.csv")}
        for name in EXPORT_FILES:
            if (wto / name).exists():
                db.executemany("INSERT INTO us_export VALUES (?, ?, ?, ?)",
                               [(r["partner"], int(r["year"]), r["hs6"], float(r["value_usd"]))
                                for r in _csv(wto / name) if r["partner"] in places])
        db.executemany("INSERT INTO product_group VALUES (?, ?, ?)", self.groups)
        db.executescript(query("bound_chain_walk.sql"))
        return db

    def _rows(self, name, **parameters):
        with self.lock:
            cursor = self.connection().execute(query(name), parameters)
            fields = [c[0] for c in cursor.description]
            return [dict(zip(fields, row)) for row in cursor.fetchall()]

    def by_group(self):
        """{(place, product group): {exports_usd, direct_usd, correlated_usd, unmatched_usd, bound_weighted,
        bound_weighted_direct}}, 'All Products' included."""
        return {(r["place"], r["product_group"]): r for r in self._rows("bound_weighted_by_place.sql")}

    def converted(self, iso3, limit=LIMIT):
        """[{hs6, value_usd, old_codes, how, kind, bound_low, bound_high, flag}] of the place's US goods matched
        through the correlation, largest first; [] when its Schedule has not been read."""
        if not self.available():
            return []
        return self._rows("bound_converted_codes.sql", place=iso3, limit=limit)

    def chain(self, edition, hs6):
        """[(HS2022 code, path)] a code of `edition` ends on."""
        with self.lock:
            return self.connection().execute(
                "SELECT hs2022, path FROM hs_chain WHERE edition = ? AND hs6 = ? ORDER BY hs2022",
                (edition, hs6)).fetchall()
