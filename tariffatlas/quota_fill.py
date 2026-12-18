"""Filling a tariff-rate quota month by month in order of entry, with a quarterly and a yearly limit.

US note 33(i) to chapter 99 gives the United Kingdom's passenger vehicles of twelve subheadings of 8703 a rate of
7.5 points (heading 9903.94.31) on at most 100,000 vehicles a year, and no more than 25,000 of them in any of the
quarters January to March, April to June, July to September and October to December, "except to the extent of any
unused quantity carried forward from a prior quarter": Customs carries the unused quantity of the first quarter to
the third and that of the second to the fourth. "Articles entered in excess of this quantity are subject to all
applicable tariffs", the 25 points of the passenger-vehicle list (9903.94.01).

A quota of this kind is filled in order of entry: the first cars of a quarter take its room, and once it is used up
every later car of the quarter pays the list's rate, whatever the rest of the year does. So a quarter with more than
25,000 cars pays 25 on the excess even if the year stays under 100,000, which a yearly share (100,000 over the
year's cars, applied to every car alike) cannot see.

`fill` works it out on months, as Census counts them. Within a month the order of the cars is not known, so the
month's cars within the quota are valued at the month's own value per car. The dbt mart quota_fill_monthly does the
same in SQL; tests/test_quota_fill.py holds the two together and works an example by hand.

The limits run from January 1, 2026, so the year filled is 2026. `year_months` takes each month Census has published
from 2026's own counts (marked actual) and each month not yet published from the same month of 2025 (marked
stand-in), as the mart does; `quarters` sums the fill by quarter with the month the quarter's limit was reached.
"""
import calendar
import datetime


QUARTER_LIMIT = 25000
ANNUAL_LIMIT = 100000
# The quarter whose unused quantity a quarter receives (note 33(i)): the first carries to the third, the second
# to the fourth.
CARRIED_FROM = {3: 1, 4: 2}


def quarter(month):
    return (month - 1) // 3 + 1


def fill(months, quarter_limit=QUARTER_LIMIT, annual_limit=ANNUAL_LIMIT):
    """[row per month] of one year's entries filled into the quota in order of entry.

    months is [(month, vehicles, value_usd)], one per calendar month of the year (any order; a month absent has no
    cars). Each row: month, quarter, vehicles, value_usd, room (what the quarter may take: its limit and what is
    carried into it, no more than what is left of the year's), quarter_within (the quarter's cars within the quota),
    before (the quarter's cars of earlier months), within and beyond (this month's cars within and beyond),
    within_usd and beyond_usd (the month's dollars split at its own value per car). A month with fewer than no cars
    (Census revising an earlier month) takes nothing from the quota and gives nothing back: within 0, all beyond."""
    by_month = {m: (v, usd) for m, v, usd in months}
    vehicles = {q: sum(max(0, by_month.get(m, (0, 0))[0]) for m in range(3 * q - 2, 3 * q + 1)) for q in (1, 2, 3, 4)}
    room, within_q, used = {}, {}, 0
    for q in (1, 2, 3, 4):
        carried = quarter_limit - within_q[CARRIED_FROM[q]] if q in CARRIED_FROM else 0
        room[q] = min(quarter_limit + carried, annual_limit - used)
        within_q[q] = min(vehicles[q], room[q])
        used += within_q[q]
    rows, before = [], {q: 0 for q in (1, 2, 3, 4)}
    for m in sorted(by_month):
        q = quarter(m)
        count, usd = by_month[m]
        within = max(0, min(max(0, count), within_q[q] - before[q]))
        per_car = usd / count if count else 0.0
        rows.append({"month": m, "quarter": q, "vehicles": count, "value_usd": usd, "room": room[q],
                     "quarter_within": within_q[q], "before": before[q], "within": within, "beyond": count - within,
                     "within_usd": within * per_car, "beyond_usd": usd - within * per_car})
        before[q] += max(0, count)
    return rows


def totals(rows):
    """{vehicles, within, beyond, value_usd, within_usd, beyond_usd} over the rows of `fill`."""
    return {key: sum(r[key] for r in rows) for key in ("vehicles", "within", "beyond", "value_usd", "within_usd",
                                                       "beyond_usd")}


def yearly_share(vehicles, annual_limit=ANNUAL_LIMIT):
    """The share within the quota if the year's limit were spread over the year's cars alike (the method the fill
    replaces): annual_limit / vehicles, at most 1."""
    return min(1.0, annual_limit / vehicles) if vehicles else 0.0


ACTUAL, STAND_IN = "actual", "stand-in"


def year_months(actual, published, stand_in):
    """[(month, vehicles, value_usd, basis)] of the quota's year: `actual` [(month, vehicles, value_usd)] of the year
    itself, `published` the months Census has published of it (a published month with no cars is 0 cars, still
    actual), `stand_in` [(month, vehicles, value_usd)] of the year before, taken only for a month not published."""
    own = {m: (v, usd) for m, v, usd in actual}
    out = [(m,) + own.get(m, (0, 0)) + (ACTUAL,) for m in sorted(published)]
    out += [(m, v, usd, STAND_IN) for m, v, usd in stand_in if m not in published]
    return sorted(out)


def fill_marked(months, quarter_limit=QUARTER_LIMIT, annual_limit=ANNUAL_LIMIT):
    """`fill` of year_months' rows, each row with its basis."""
    basis = {m: b for m, _, _, b in months}
    return [dict(r, basis=basis[r["month"]]) for r in fill([(m, v, usd) for m, v, usd, _ in months],
                                                           quarter_limit, annual_limit)]


def actual_through(year, published):
    """The last day of the latest month published: the date the actual figures run to."""
    last = max(published)
    return datetime.date(year, last, calendar.monthrange(year, last)[1])


def quarters(rows):
    """[{quarter, basis, vehicles, room, within, beyond, used, reached}] of rows of `fill` (with basis, from
    fill_marked): basis 'actual' when every month of the quarter is, 'stand-in' when none is, else 'part actual';
    used the cars within over the room, in percent; reached the first month with cars beyond, else None."""
    out = []
    for q in sorted({r["quarter"] for r in rows}):
        months = [r for r in rows if r["quarter"] == q]
        kinds = {r.get("basis", ACTUAL) for r in months}
        room = months[0]["room"]
        within = months[0]["quarter_within"]
        out.append({"quarter": q, "basis": kinds.pop() if len(kinds) == 1 else "part actual",
                    "vehicles": sum(r["vehicles"] for r in months), "room": room, "within": within,
                    "beyond": sum(r["beyond"] for r in months), "used": within / room * 100 if room else None,
                    "reached": next((r["month"] for r in sorted(months, key=lambda r: r["month"]) if r["beyond"] > 0),
                                    None)})
    return out
