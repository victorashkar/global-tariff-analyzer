"""The US tariff schedule, chapters 1 to 97, in an SQLite database built in memory at start.

The tables and every query are plain SQL files in `tariffatlas/sql/`; this module only
loads the stored rows and runs those files. Nothing is written to disk.

The schedule prints a line's rates on its 8-digit subheading. The 10-digit lines under it
exist for statistics (and carry the unit of quantity), so a 10-digit code with no rate of
its own takes the rate of its 8-digit parent.
"""
import json
import re
import sqlite3
import threading
from dataclasses import dataclass
from pathlib import Path

SQL = Path(__file__).resolve().parent / "sql"
PROGRAM = re.compile(r"[A-Z]{1,2}[+*]?")
PARENS = re.compile(r"\(([^()]*)\)")
LINE_FIELDS = ("code", "htsno", "indent", "description", "full_description", "unit", "general", "special",
               "column_2")


def query(name):
    return (SQL / name).read_text(encoding="utf-8")


def digits(code):
    """'0101.21.00.10' -> '0101210010'; spaces and dots are ignored."""
    return re.sub(r"[\s.]", "", code or "")


def special_rates(text):
    """[(program, rate text)] from a special column as printed.

    "Free (A+,AU,KR) 3% (JP)" gives Free for A+, AU and KR and 3% for JP. A bracket counts as a list
    of programs only when every item in it looks like an indicator; any other bracket is part of
    the rate text.
    """
    out, start = [], 0
    for match in PARENS.finditer(text or ""):
        codes = [c.strip() for c in match.group(1).split(",")]
        if not codes or not all(PROGRAM.fullmatch(c) for c in codes):
            continue
        rate = re.sub(r"\s+", " ", text[start:match.start()]).strip()
        out += [(code, rate) for code in codes if rate]
        start = match.end()
    return out


def joined_lines(rows):
    """Rows with a code, each with its description and those of the headings above it."""
    above, out = [], []
    for row in rows:
        while above and above[-1][0] >= row["indent"]:
            above.pop()
        own = row["description"].rstrip(":").strip()
        above.append((row["indent"], own))
        if not row["htsno"]:
            continue
        out.append({"code": digits(row["htsno"]), "htsno": row["htsno"], "indent": row["indent"],
                    "description": own, "full_description": " > ".join(text for _, text in above if text),
                    "unit": ", ".join(row["units"]), "general": row["general"], "special": row["special"],
                    "column_2": row["other"]})
    return out


@dataclass(frozen=True)
class Line:
    code: str
    htsno: str
    indent: int
    description: str
    full_description: str
    unit: str
    general: str
    special: str
    column_2: str


class TariffBook:
    """Lines of the schedule and their special-program rates, with the release they came from."""

    def __init__(self, rows, release):
        """rows: the stored rows (see sources.hts.parse_chapters); release: {name, title, start, retrieved}."""
        self.release = release
        self.connection = sqlite3.connect(":memory:", check_same_thread=False)
        self.lock = threading.Lock()
        self.connection.executescript(query("schema.sql") + query("programs.sql"))
        lines = joined_lines(rows)
        with self.connection:
            self.connection.executemany(
                "INSERT INTO tariff_line VALUES (%s)" % ", ".join(":" + f for f in LINE_FIELDS), lines)
            self.connection.executemany(
                "INSERT OR IGNORE INTO special_program VALUES (?, ?, ?)",
                [(line["code"], program, rate) for line in lines for program, rate in special_rates(line["special"])])

    @classmethod
    def load(cls, path, release):
        with open(path, encoding="utf-8") as handle:
            rows = [json.loads(text) for text in handle if text.strip()]
        return cls(rows, release)

    def _rows(self, name, **parameters):
        with self.lock:
            return self.connection.execute(query(name), parameters).fetchall()

    def _line(self, name, code):
        found = self._rows(name, code=code)
        return Line(*found[0]) if found else None

    def line(self, code):
        """The line with exactly this code, or None."""
        return self._line("rate_by_code.sql", digits(code))

    def parent(self, code):
        """The 8-digit line above a 10-digit code, when it prints a rate; else None."""
        return self._line("statistical_parent.sql", digits(code))

    def starting_with(self, prefix, limit=10):
        """[(htsno, full description, unit, general rate)] of lines whose code starts with these digits."""
        return [row[1:] for row in self._rows("prefix_search.sql", prefix=digits(prefix), limit=limit)]

    def special(self, code):
        """[(program, rate, name)] printed for a line."""
        return self._rows("special_rates.sql", code=digits(code))

    def special_for(self, code, iso3):
        """[(program, rate, name)] of the agreements whose partner list holds this origin."""
        return self._rows("special_for_origin.sql", code=digits(code), iso3=iso3)

    def counts(self):
        names = ("lines", "statistical_lines", "rate_lines", "special_rates")
        return dict(zip(names, self._rows("counts.sql")[0]))

    def citation(self):
        return "USITC HTS, %s, in effect from %s, retrieved %s" % (
            self.release["description"], self.release["start"], self.release["retrieved"])
