"""The dated history of the stored schedule, read from data/history/ as plain CSV.

The files are written by the dbt project in warehouse/ (scripts/warehouse.py, run by scripts/refresh.py).
Each row is one period of a heading or a line: its state held from valid_from until the day before
valid_to (a blank valid_to means it still holds). This module needs neither dbt nor DuckDB, and
`changes_between` gives the same list as the dbt model of that name, which a test checks.
"""
import csv
import datetime
from dataclasses import dataclass

from .paths import DATA

HISTORY = DATA / "history"
PARTS = {"chapter 99": "headings.csv", "ordinary": "ordinary_lines.csv"}
LINE_FIELDS = (("general", "general"), ("special", "special"), ("column 2", "column_2"))
COLUMNS = ("part", "htsno", "change", "field", "before_value", "after_value", "before_points", "after_points",
           "status", "status_basis", "countries", "effective_on", "documents", "description")


class DateError(ValueError):
    """A date the page cannot use; the message is meant for the page."""


@dataclass(frozen=True)
class Change:
    part: str
    htsno: str
    change: str
    field: str
    before_value: str
    after_value: str
    before_points: float
    after_points: float
    status: str
    status_basis: str
    countries: str
    effective_on: datetime.date
    documents: str
    description: str

    @property
    def document_numbers(self):
        return self.documents.split()

    def row(self):
        return [getattr(self, name) for name in COLUMNS]


def _day(text):
    return datetime.date.fromisoformat(text) if text else None


def _points(text):
    return float(text) if text not in ("", None) else None


def _read(path):
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    for row in rows:
        row["valid_from"], row["valid_to"] = _day(row["valid_from"]), _day(row["valid_to"])
        if "points" in row:
            row["points"] = _points(row["points"])
    return rows


def read_date(text, name):
    try:
        return datetime.date.fromisoformat((text or "").strip())
    except ValueError:
        raise DateError("Enter the %s as a date, for example 2026-12-09." % name)


class History:
    def __init__(self, parts):
        """parts: {part: [period rows]} as read from the CSV files."""
        self.parts = parts

    @classmethod
    def load(cls, directory=HISTORY):
        return cls({part: _read(directory / name) for part, name in PARTS.items()})

    def first(self, part):
        """The first date the part was recorded, or None."""
        return min((r["valid_from"] for r in self.parts[part]), default=None)

    def dates(self, part=None):
        """Every date on which a refresh started or ended a period."""
        rows = self.parts[part] if part else [r for rows in self.parts.values() for r in rows]
        return sorted({r["valid_from"] for r in rows} | {r["valid_to"] for r in rows if r["valid_to"]})

    def state(self, part, day):
        """{htsno: row} of the periods that hold on a day."""
        return {r["htsno"]: r for r in self.parts[part]
                if r["valid_from"] <= day and (r["valid_to"] is None or r["valid_to"] > day)}

    def compared(self, part, start):
        """A part whose history starts after `start` has nothing to compare and is left out."""
        first = self.first(part)
        return first is not None and first <= start

    def changes_between(self, start, end):
        """[Change] between the state on `start` and the state on `end`, ordered like the dbt model."""
        if end < start:
            raise DateError("The second date (%s) is before the first (%s)." % (end, start))
        out = []
        if self.compared("chapter 99", start):
            out += _heading_changes(self.state("chapter 99", start), self.state("chapter 99", end))
        if self.compared("ordinary", start):
            out += _line_changes(self.state("ordinary", start), self.state("ordinary", end))
        return sorted(out, key=lambda c: (c.part, c.htsno, c.change, c.field))


def _heading(row, change, field, before, after, before_points, after_points, effective_on):
    return Change("chapter 99", row["htsno"], change, field, before, after, before_points, after_points,
                  row["status"], row["status_basis"], row["countries"], effective_on, row["documents"],
                  row["description"])


def _heading_changes(start, end):
    out = []
    for htsno in end.keys() - start.keys():
        e = end[htsno]
        out.append(_heading(e, "added", "rate", "", e["rate_text"], None, e["points"], e["valid_from"]))
    for htsno in start.keys() - end.keys():
        s = start[htsno]
        out.append(_heading(s, "ended", "rate", s["rate_text"], "", s["points"], None, s["valid_to"]))
    for htsno in start.keys() & end.keys():
        s, e = start[htsno], end[htsno]
        if (s["rate_text"], s["rate_kind"], s["points"]) != (e["rate_text"], e["rate_kind"], e["points"]):
            out.append(_heading(e, "re-rated", "rate", s["rate_text"], e["rate_text"], s["points"], e["points"],
                                e["valid_from"]))
        if s["status"] != e["status"]:
            out.append(_heading(e, "new status", "status", s["status"], e["status"], s["points"], e["points"],
                                e["valid_from"]))
        if s["countries"] != e["countries"]:
            out.append(_heading(e, "new countries", "countries", s["countries"], e["countries"], s["points"],
                                e["points"], e["valid_from"]))
    return out


def _line(row, change, field, before, after, effective_on):
    return Change("ordinary", row["htsno"], change, field, before, after, None, None, "", "", "", effective_on, "",
                  row["description"])


def _line_changes(start, end):
    out = []
    for htsno in end.keys() - start.keys():
        e = end[htsno]
        out.append(_line(e, "added", "general", "", e["general"], e["valid_from"]))
    for htsno in start.keys() - end.keys():
        s = start[htsno]
        out.append(_line(s, "ended", "general", s["general"], "", s["valid_to"]))
    for htsno in start.keys() & end.keys():
        s, e = start[htsno], end[htsno]
        out += [_line(e, "rate text changed", field, s[column], e[column], e["valid_from"])
                for field, column in LINE_FIELDS if s[column] != e[column]]
    return out


def touching(changes, codes, origin):
    """The changes that can move one shipment's duty: its own lines and headings, and any chapter 99
    heading that names its origin (before or after the change)."""
    def names_origin(change):
        named = {change.countries, change.before_value if change.field == "countries" else "",
                 change.after_value if change.field == "countries" else ""}
        return any(origin in text.split() for text in named)
    return [c for c in changes if c.htsno in codes or (c.part == "chapter 99" and names_origin(c))]
