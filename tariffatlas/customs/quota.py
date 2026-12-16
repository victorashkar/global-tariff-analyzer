"""The UK's car quota on one shipment and on a file of them, by date of entry.

US note 33(i) gives the United Kingdom's passenger vehicles of twelve subheadings of 8703 heading 9903.94.31's 7.5
points on at most 100,000 vehicles a year, and no more than 25,000 of them in a calendar quarter "except to the
extent of any unused quantity carried forward from a prior quarter" (the first quarter's to the third, the
second's to the fourth); "Articles entered in excess of this quantity are subject to all applicable tariffs", the 25
points of the passenger-vehicle list, 9903.94.01. The quota is filled in order of entry, so which rate a car pays
depends on the day it enters and on how many cars entered under the quota before it, that quarter and that year:

    room left   = MAX(0, MIN(25,000 + carried in - used this quarter, 100,000 - used this year))
    within      = MIN(the shipment's vehicles, room left)          at 7.5 points
    beyond      = vehicles - within                                at 25 points

The shipment's value is split at its own value per car, so the chapter 99 lines are

    9903.94.31  value x 7.5 / 100 x within / vehicles
    9903.94.01  value x 25 / 100 x beyond / vehicles

"Used" is the national fill: the count the broker types as CBP reports it, or failing that an estimate from Census's
monthly counts (data/census/quota_monthly_hts10.csv, the months the dbt mart quota_fill_monthly fills) filled up to
the month before entry, which is said as such. Census's 2025 months stand in for a year whose months are not stored.

In a file, the file's own cars are added in order of entry date (then line): each row's used counts are its own fill
plus the cars within the quota of the file's earlier rows of the same quarter (for the quarter) and year (for the
year), so a row that crosses the line splits into a within part and a beyond part.
"""
import csv
import datetime
import functools
from dataclasses import dataclass, replace

from .. import quota_fill
from ..paths import DATA
from ..tariff_book import digits
from .stacking import StackingError

QUOTAS_FILE = DATA / "hts" / "quotas.csv"
MONTHLY_FILE = DATA / "census" / "quota_monthly_hts10.csv"
LIST_HEADING = "9903.94.01"          # the passenger-vehicle list (note 33(b)) whose rate the cars beyond pay
TYPED, ESTIMATED = "typed", "estimated"
SOURCES = {TYPED: "CBP's fill, typed", ESTIMATED: "estimated from Census months"}
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December")


class QuotaError(StackingError):
    """The quota cannot be applied to the shipment as entered; the message is for the user."""


@dataclass(frozen=True)
class Terms:
    heading: str                 # 9903.94.31
    partner: str                 # GBR
    subheadings: frozenset       # 8-digit subheadings, no dots
    annual_from: datetime.date   # the day the 100,000 and 25,000 limits start
    annual_limit: int
    quarter_limit: int
    first_year: int
    first_year_limit: int
    note: str                    # "33(i)"
    quote: str


@functools.lru_cache(maxsize=None)
def terms():
    with QUOTAS_FILE.open(newline="", encoding="utf-8") as handle:
        row = next(r for r in csv.DictReader(handle) if r["heading"] == "9903.94.31")
    return Terms(row["heading"], row["partner"], frozenset(row["subheadings"].split()),
                 datetime.date.fromisoformat(row["annual_from"]), int(row["annual_limit"]), int(row["quarter_limit"]),
                 int(row["first_year"]), int(row["first_year_limit"]), row["note"] + row["subdivision"], row["quote"])


@functools.lru_cache(maxsize=None)
def stored_months():
    """{year: [(month, vehicles, value_usd)]} of the quota's cars by month as Census counts them."""
    found = {}
    with MONTHLY_FILE.open(newline="", encoding="utf-8") as handle:
        for r in csv.DictReader(handle):
            months = found.setdefault(int(r["year"]), {})
            cars, usd = months.get(int(r["month"]), (0, 0))
            months[int(r["month"])] = (cars + int(r["quantity1"]), usd + int(r["value_usd"]))
    return {year: [(m, cars, usd) for m, (cars, usd) in sorted(months.items())] for year, months in found.items()}


@dataclass(frozen=True)
class Typed:
    """The national fill as CBP reports it, typed by the broker: cars entered under the quota before this entry."""
    quarter_used: int
    year_used: int
    carried_in: int = None       # the unused quantity carried into a third or fourth quarter


@dataclass(frozen=True)
class Fill:
    """What was used of the quota before a shipment, and where the count came from."""
    year: int
    quarter: int
    quarter_used: int            # national: cars entered under the quota earlier this quarter
    year_used: int               # national: earlier this year
    carried_in: int              # unused quantity carried into this quarter
    source: str                  # TYPED or ESTIMATED
    basis: str                   # in words
    file_quarter: int = 0        # in a file: cars within of the file's earlier rows, same quarter
    file_year: int = 0           # same year

    @property
    def quarter_total(self):
        return self.quarter_used + self.file_quarter

    @property
    def year_total(self):
        return self.year_used + self.file_year

    @property
    def label(self):
        return "%d Q%d" % (self.year, self.quarter)


@dataclass(frozen=True)
class Split:
    """One shipment's cars within and beyond the quota."""
    date: datetime.date
    vehicles: int
    fill: Fill
    quarter_limit: int
    annual_limit: int
    heading: str
    note: str

    @property
    def quarter_left(self):
        return self.quarter_limit + self.fill.carried_in - self.fill.quarter_total

    @property
    def year_left(self):
        return self.annual_limit - self.fill.year_total

    @property
    def room(self):
        return max(0, min(self.quarter_left, self.year_left))

    @property
    def within(self):
        return min(self.vehicles, self.room)

    @property
    def beyond(self):
        return self.vehicles - self.within

    @property
    def within_share(self):
        return self.within / self.vehicles

    @property
    def beyond_share(self):
        return self.beyond / self.vehicles

    def summary(self):
        """One line for the library and the brief: the quarter, the fill used and the split."""
        carried = " + %s carried in" % format(self.fill.carried_in, ",") if self.fill.carried_in else ""
        own = ""
        if self.fill.file_quarter or self.fill.file_year:
            own = " (with %s of this file's earlier cars this quarter, %s this year)" % (
                format(self.fill.file_quarter, ","), format(self.fill.file_year, ","))
        return ("%s: %s used of the quarter's %s%s, %s of the year's %s%s; %s of %s vehicles within, %s beyond" % (
            self.fill.label, format(self.fill.quarter_total, ","), format(self.quarter_limit, ","), carried,
            format(self.fill.year_total, ","), format(self.annual_limit, ","), own, format(self.within, ","),
            format(self.vehicles, ","), format(self.beyond, ",")))

    def why(self, part, points):
        """The rule of the within (part 'within') or beyond line."""
        count = self.within if part == "within" else self.beyond
        sentence = (("within note %s's quota: %s of the %s vehicles pay %g points" if part == "within" else
                     "beyond note %s's quota: %s of the %s vehicles pay the list's %g points") % (
            self.note, format(count, ","), format(self.vehicles, ","), points))
        return ("%s, %g x %s / %s = %g points of the value; entered %s, %s; room left MIN(%s + %s - %s, %s - %s) = "
                "%s; fill %s" % (
                    sentence, points, format(count, ","), format(self.vehicles, ","),
                    round(points * count / self.vehicles, 6), self.date.isoformat(), self.fill.label,
                    format(self.quarter_limit, ","), format(self.fill.carried_in, ","),
                    format(self.fill.quarter_total, ","), format(self.annual_limit, ","),
                    format(self.fill.year_total, ","), format(self.room, ","), self.fill.basis))


def quarter_of(date):
    return quota_fill.quarter(date.month)


def covers(code, origin):
    """Whether goods of this origin and HTS code are under the quota's subheadings."""
    found = terms()
    return origin == found.partner and bool(code) and digits(code)[:8] in found.subheadings


def estimate(date, months=None):
    """Fill estimated from Census's monthly counts filled into the quota up to the month before `date`'s. Census's
    months of the entry's year if stored, else of the latest stored year, standing in for it."""
    found = terms()
    stored = stored_months() if months is None else months
    year = date.year if date.year in stored else max(stored)
    before = [m for m in stored[year] if m[0] < date.month]
    filled = quota_fill.fill(before, found.quarter_limit, found.annual_limit) if before else []
    quarter = quarter_of(date)
    within_q = {q: sum(r["within"] for r in filled if r["quarter"] == q) for q in (1, 2, 3, 4)}
    carried = found.quarter_limit - within_q[quota_fill.CARRIED_FROM[quarter]] \
        if quarter in quota_fill.CARRIED_FROM else 0
    if date.month == 1:
        span = "no month of the year comes before January, so nothing is used"
    else:
        span = "Census's %d months %s to %s filled in order" % (year, MONTHS[0], MONTHS[date.month - 2])
        if date.month == 2:
            span = "Census's %d month January filled" % year
    stand_in = (", standing in for %d, whose months are not stored" % date.year) if year != date.year else ""
    basis = ("estimated, not CBP's count: %s%s (data/census/quota_monthly_hts10.csv, the months of the mart "
             "quota_fill_monthly); type CBP's fill to replace it" % (span, stand_in))
    return Fill(date.year, quarter, within_q[quarter], sum(within_q.values()), carried, ESTIMATED, basis)


def typed_fill(date, typed):
    found = terms()
    quarter = quarter_of(date)
    if typed.year_used < typed.quarter_used:
        raise QuotaError("Quota used this year (%s) cannot be less than used this quarter (%s)." % (
            format(typed.year_used, ","), format(typed.quarter_used, ",")))
    if quarter == 1 and typed.year_used != typed.quarter_used:
        raise QuotaError("An entry in the first quarter has the year's fill equal to the quarter's; %s and %s were "
                         "typed." % (format(typed.quarter_used, ","), format(typed.year_used, ",")))
    if quarter in quota_fill.CARRIED_FROM:
        if typed.carried_in is None:
            raise QuotaError("Quota carried in: an entry in quarter %d needs the unused quantity CBP carried in from "
                             "quarter %d (0 if none)." % (quarter, quota_fill.CARRIED_FROM[quarter]))
        if not 0 <= typed.carried_in <= found.quarter_limit:
            raise QuotaError("Quota carried in must be from 0 to %s." % format(found.quarter_limit, ","))
    elif typed.carried_in:
        raise QuotaError("Quota carried in: nothing is carried into quarter %d; only the first quarter's unused "
                         "quantity goes to the third and the second's to the fourth." % quarter)
    return Fill(date.year, quarter, typed.quarter_used, typed.year_used, typed.carried_in or 0, TYPED,
                "typed as CBP reports it")


def for_entry(entry, code, months=None):
    """Split of a shipment under the quota, or None when the quota does not reach it. QuotaError when it does and
    something it needs is missing: a quota line of the UK with 9903.94.01 or 9903.94.31 chosen needs the date of
    entry and the number of vehicles."""
    found = terms()
    chosen = set(entry.product_lists)
    if not chosen & {found.heading, LIST_HEADING}:
        return None
    if not covers(code, entry.origin):
        if found.heading in chosen:
            raise QuotaError("Heading %s covers only the United Kingdom's cars of the subheadings note %s names (%s);"
                             " give one of those HTS codes, or choose %s." % (
                                 found.heading, found.note, ", ".join(sorted("%s.%s.%s" % (s[:4], s[4:6], s[6:])
                                                                             for s in found.subheadings)),
                                 LIST_HEADING))
        return None
    if entry.entry_date is None:
        raise QuotaError("Date of entry: the UK's cars of HTS %s pay %s's 7.5 points within note %s's quota and %s's "
                         "25 beyond it, by the quota used before they enter; give the date of entry." % (
                             code, found.heading, found.note, LIST_HEADING))
    if entry.entry_date < found.annual_from:
        raise QuotaError("Date of entry: the quota is applied from %s, when the limits of %s a year and %s a quarter "
                         "start; %d had a first-year limit of %s, which is not applied here." % (
                             found.annual_from.isoformat(), format(found.annual_limit, ","),
                             format(found.quarter_limit, ","), found.first_year, format(found.first_year_limit, ",")))
    vehicles = entry.quantity
    if vehicles is None or vehicles != int(vehicles):
        raise QuotaError("Quantity: give the number of vehicles, a whole number; the quota counts cars.")
    fill = typed_fill(entry.entry_date, entry.quota_typed) if entry.quota_typed is not None \
        else estimate(entry.entry_date, months)
    file_quarter, file_year = entry.quota_file
    fill = replace(fill, file_quarter=file_quarter, file_year=file_year)
    return Split(entry.entry_date, int(vehicles), fill, found.quarter_limit, found.annual_limit, found.heading,
                 found.note)


def in_entry_order(items, split_of):
    """[(item, file_quarter, file_year)] of the items a quota reaches, in order of entry date then line, each with
    the cars within the quota of the file's earlier items of the same quarter and of the same year. split_of(item)
    -> its Split as assessed alone, or None."""
    reached = [(item, split_of(item)) for item in items]
    reached = sorted(((i, s) for i, s in reached if s is not None), key=lambda p: (p[1].date, p[0].line))
    out, by_quarter, by_year = [], {}, {}
    for item, split in reached:
        year, quarter = split.date.year, quarter_of(split.date)
        before_q, before_y = by_quarter.get((year, quarter), 0), by_year.get(year, 0)
        out.append((item, before_q, before_y))
        within = replace(split, fill=replace(split.fill, file_quarter=before_q, file_year=before_y)).within
        by_quarter[(year, quarter)] = before_q + within
        by_year[year] = before_y + within
    return out
