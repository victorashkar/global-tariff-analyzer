"""Whether a tariff-rate quota still had room on the day goods were entered.

Heading 9903.94.31 charges the United Kingdom's passenger vehicles 7.5 points instead of passenger-vehicle list
9903.94.01's 25, "when entered under the terms of subdivision (i) of U.S. note 33" (data/hts/quotas.csv, quoted from
the note): at most 100,000 vehicles a calendar year from 2026 (65,205 in 2025), and at most 25,000 in each quarter
(January to March, April to June, July to September, October to December), with what the first quarter leaves
unused carried to the third and what the second leaves carried to the fourth. Cars beyond the room pay 25.

The dbt mart quota_fill_monthly (kept in data/history/quota_fill_monthly.csv) fills the quota from Census's monthly
count of the UK's cars, in the order the months came, and gives each month the room before and after it and, in
the month the room ran out, the day it ran out on if that month's cars came evenly over its days. `QuotaMonths.status`
reads it for one entry date:

  before       the date is before the heading took effect (June 30, 2025, in the heading's own words): 25
  within       the quarter still had room on that date: 7.5
  beyond       the quarter's room had run out by that date: 25
  not known    Census has not yet published the month of the date, and the quarter's room had not run out by the
               last month it has: the cars are charged 7.5 as claimed, which a later month may overturn (the
               SharePoint review flags a kept version when it does)

Census counts a month, not a day, so the day the room ran out is an estimate; an entry in that month before it is
taken to fit, on it or after not.
"""
import csv
import datetime
from dataclasses import dataclass

QUARTER_MONTHS = {1: "January to March", 2: "April to June", 3: "July to September", 4: "October to December"}
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December")
BASES = ("as entered", "standing")


def quarter_of(day):
    return (day.month - 1) // 3 + 1


def month_name(year, month):
    return "%s %d" % (MONTHS[month - 1], year)


def period(year, quarter):
    """'2026 Q3 (July to September)'."""
    return "%d Q%d (%s)" % (year, quarter, QUARTER_MONTHS[quarter])


@dataclass(frozen=True)
class Month:
    """One month of quota_fill_monthly."""
    year: int
    month: int
    quarter: int
    in_force: bool
    vehicles: int
    year_limit: int
    quarter_limit: int
    carried_in: int
    quarter_room: int
    room_before: int
    room_after: int
    within: int
    beyond: int
    before: int
    fill_date: datetime.date = None


@dataclass(frozen=True)
class Status:
    """The quota on one entry date."""
    heading: str             # the quota heading (9903.94.31)
    list_heading: str        # the list heading charged beyond it (9903.94.01)
    partner: str
    entered: datetime.date
    state: str               # 'before', 'within', 'beyond' or 'not known'
    year: int
    quarter: int
    quota_points: float
    list_points: float
    quota_from: datetime.date = None
    quarter_room: int = None          # the quarter's room: its limit plus what was carried in (None: not published)
    carried_in: int = 0
    room_at_month: int = None         # the room left when the entry's month began (None: month not published)
    fill_date: datetime.date = None   # the day the quarter's room ran out, if it has
    latest: tuple = None              # (year, month) of the latest month Census has published
    room_latest: int = None           # the room left at the end of the latest month of the quarter published

    @property
    def within(self):
        """True where the goods pay the quota's points: within the room, or not yet known (claimed)."""
        return self.state in ("within", "not known")

    @property
    def points(self):
        return self.quota_points if self.within else self.list_points

    @property
    def heading_charged(self):
        return self.heading if self.within else self.list_heading

    @property
    def period(self):
        return period(self.year, self.quarter)

    @property
    def filled_month(self):
        return month_name(self.fill_date.year, self.fill_date.month) if self.fill_date else ""

    def sentence(self):
        """What the page, the workbook and the brief say, in one sentence."""
        if self.state == "before":
            return ("Entered %s, before heading %s took effect on %s: heading %s applies at %g points."
                    % (self.entered, self.heading, self.quota_from, self.list_heading, self.list_points))
        if self.state == "beyond":
            return ("Entered %s, after the room of %s ran out on about %s (during %s; %s cars of room, %s carried "
                    "in): heading %s applies at %g points, not %s's %g." % (
                        self.entered, self.period, self.fill_date, self.filled_month, format(self.quarter_room, ","),
                        format(self.carried_in, ","), self.list_heading, self.list_points, self.heading,
                        self.quota_points))
        if self.state == "within":
            if self.fill_date:
                ran = " It ran out on about %s (during %s), after this date." % (self.fill_date, self.filled_month)
            elif self.latest >= (self.year, self.quarter * 3):
                ran = " The quarter ended with %s of its room unused." % format(self.room_latest, ",")
            else:
                ran = " It had not run out by the end of %s, the latest month published (%s left)." % (
                    month_name(*self.latest), format(self.room_latest, ","))
            return ("Entered %s, within the room of %s: %s of its %s cars (%s carried in) were left when %s began, "
                    "so heading %s applies at %g points.%s" % (
                        self.entered, self.period, format(self.room_at_month, ","), format(self.quarter_room, ","),
                        format(self.carried_in, ","), month_name(self.entered.year, self.entered.month),
                        self.heading, self.quota_points, ran))
        left = ("; %s of the quarter's room were left at the end of it" % format(self.room_latest, ",")
                if self.room_latest is not None else "")
        return ("Entered %s, in a month Census has not published yet (its latest is %s%s): heading %s is charged at "
                "%g points as claimed; if the quarter's room ran out before this date, heading %s's %g applies."
                % (self.entered, month_name(*self.latest), left, self.heading, self.quota_points,
                   self.list_heading, self.list_points))


def _int(text):
    return int(float(text)) if text not in (None, "") else 0


class QuotaMonths:
    """The months of quota_fill_monthly of one basis ('as entered' by default), by quota heading."""

    def __init__(self, rows, quotas, headings, lists, basis="as entered"):
        """rows: dicts of quota_fill_monthly (the newest as_of is kept); quotas: rows of data/hts/quotas.csv;
        headings: {htsno: heading dict} of the stored chapter 99; lists: {list key: list heading} of
        data/hts/lists.csv."""
        if basis not in BASES:
            raise ValueError("basis must be one of %s" % ", ".join(BASES))
        self.basis = basis
        newest = max((r["as_of"] for r in rows), default=None)
        self.as_of = datetime.date.fromisoformat(newest) if newest else None
        self.months = {}
        for r in rows:
            if r["as_of"] != newest or r["basis"] != basis:
                continue
            self.months.setdefault(r["quota_heading"], {})[int(r["year"]), int(r["month"])] = Month(
                int(r["year"]), int(r["month"]), int(r["quarter"]), r["in_force"] == "true", _int(r["vehicles"]),
                _int(r["year_limit"]), _int(r["quarter_limit"]), _int(r["carried_in"]), _int(r["quarter_room"]),
                _int(r["room_before"]), _int(r["room_after"]), _int(r["within_quota"]), _int(r["beyond_quota"]),
                _int(r["before_quota"]),
                datetime.date.fromisoformat(r["fill_date"]) if r.get("fill_date") else None)
        self.quotas = {}
        for q in quotas:
            heading = headings.get(q["heading"], {})
            self.quotas[q["heading"]] = dict(q, quota_from=starts_on(heading.get("description", "")),
                                             quota_points=heading.get("points"), list_heading=lists[q["list_key"]])
        self.headings = headings

    @classmethod
    def load(cls, data, headings, basis="as entered"):
        """From data/history/quota_fill_monthly.csv and data/hts/quotas.csv; no months where the mart is missing."""
        def read(path):
            if not path.exists():
                return []
            with path.open(newline="", encoding="utf-8") as handle:
                return list(csv.DictReader(handle))
        lists = {r["list_key"]: r["heading"] for r in read(data / "hts" / "lists.csv")}
        return cls(read(data / "history" / "quota_fill_monthly.csv"), read(data / "hts" / "quotas.csv"),
                   headings, lists, basis)

    def quota_for(self, origin, code=None, chosen=()):
        """The quota heading that applies to goods of `origin` with HTS `code` (any number of digits, or None) when
        the headings `chosen` were picked: the quota's own heading, or its list's heading for goods of the quota's
        partner under a subheading it names. None when no quota applies."""
        for heading, q in self.quotas.items():
            if q["partner"] != origin:
                continue
            list_heading = self.list_heading(heading)
            if heading in chosen:
                return heading
            digits = (code or "").replace(".", "")
            if list_heading in chosen and digits and any(digits.startswith(s) for s in q["subheadings"].split()):
                return heading
        return None

    def list_heading(self, heading):
        """The heading of the list the quota belongs to: the passenger-vehicle list 9903.94.01 for note 33(b)."""
        return self.quotas[heading]["list_heading"]

    def latest(self, heading):
        months = self.months.get(heading)
        return max(months) if months else None

    def quarter_months(self, heading, year, quarter):
        return [m for key, m in sorted(self.months.get(heading, {}).items())
                if key[0] == year and m.quarter == quarter]

    def year_months(self, heading, year):
        return [m for key, m in sorted(self.months.get(heading, {}).items()) if key[0] == year]

    def status(self, heading, entered):
        """Status of the quota `heading` for goods entered on `entered` (a date)."""
        q = self.quotas[heading]
        list_heading = self.list_heading(heading)
        list_points = self.headings.get(list_heading, {}).get("points")
        year, quarter = entered.year, quarter_of(entered)
        base = dict(heading=heading, list_heading=list_heading, partner=q["partner"], entered=entered, year=year,
                    quarter=quarter, quota_points=q["quota_points"], list_points=list_points,
                    quota_from=q["quota_from"] if self.basis == "as entered" else None, latest=self.latest(heading))
        if self.basis == "as entered" and q["quota_from"] and entered < q["quota_from"]:
            return Status(state="before", **base)
        months = self.quarter_months(heading, year, quarter)
        this = self.months.get(heading, {}).get((year, entered.month))
        filled = next((m for m in months if m.fill_date is not None), None)
        known = dict(quarter_room=months[0].quarter_room, carried_in=months[0].carried_in,
                     room_latest=months[-1].room_after) if months else {}
        if filled is not None and entered >= filled.fill_date:
            return Status(state="beyond", fill_date=filled.fill_date,
                          room_at_month=this.room_before if this else 0, **known, **base)
        if this is not None:
            return Status(state="within", fill_date=filled.fill_date if filled else None,
                          room_at_month=this.room_before, **known, **base)
        return Status(state="not known", **known, **base)


def starts_on(description):
    """The day a heading's own words start it ('Effective with respect to entries on or after June 30, 2025'), or
    None."""
    import re
    found = re.match(r"Effective with respect to entries,? on or after ([A-Z][a-z]+ \d{1,2}, \d{4})", description)
    return datetime.datetime.strptime(found.group(1), "%B %d, %Y").date() if found else None
