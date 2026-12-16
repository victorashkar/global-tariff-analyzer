"""Many shipments at once. A bad row is reported with its line and reason; the rest still count."""
from dataclasses import dataclass, replace

from . import quota, rates, stacking, valuation
from .entry import Assessment, EntryError, assess
from .reading import ReadingError, read_entry, read_rows

USER_ERRORS = (EntryError, rates.RateError, stacking.StackingError, valuation.ValuationError)


@dataclass(frozen=True)
class Assessed:
    line: int
    reference: str
    result: Assessment


@dataclass(frozen=True)
class Rejected:
    line: int
    reference: str
    problems: list


def assess_text(store, fields):
    """Assessment of one set of text fields; ReadingError carries every message."""
    entry = read_entry(fields, getattr(store, "book", None))
    try:
        return assess(store, entry)
    except USER_ERRORS as exc:
        raise ReadingError([str(exc)])


def assess_file(store, raw):
    """(assessed, rejected) for a CSV of shipments."""
    assessed, rejected = [], []
    for line, row in read_rows(raw):
        reference = (row.get("reference") or "").strip() or "line %d" % line
        try:
            if row.get("extra"):
                raise ReadingError(["The row has more cells than the header."])
            if row.get("unnamed"):
                raise ReadingError(["The row has a value in a column with no name."])
            assessed.append(Assessed(line, reference, assess_text(store, row)))
        except ReadingError as exc:
            rejected.append(Rejected(line, reference, exc.problems))
    return share_arrivals(in_quota_order(store, assessed), rejected)


def in_quota_order(store, assessed):
    """The rows with the UK's car quota filled in order of entry date (quota.in_entry_order): a row the quota
    reaches is worked out again with the file's earlier cars within the quota of its quarter and year added to its
    fill, so that the row that crosses the line splits into a within part and a beyond part."""
    again = {}
    for item, before_q, before_y in quota.in_entry_order(assessed, lambda a: a.result.quota):
        if before_q or before_y:
            entry = replace(item.result.entry, quota_file=(before_q, before_y))
            again[item.line] = replace(item, result=assess(store, entry))
    return [again.get(item.line, item) for item in assessed]


def share_arrivals(assessed, rejected):
    """One arrival owes its APHIS and CBP fees once. Rows naming the same arrival keep the fees on the first of
    them and show them as already charged on the others; a row that names the arrival with another conveyance,
    crossing, prepayment, choice of fees or exemption is rejected, since the fee would depend on which row is right."""
    first, kept = {}, []
    for item in assessed:
        entry = item.result.entry
        if not entry.arrival or entry.conveyance == "carrier":
            kept.append(item)
            continue
        terms = (entry.conveyance, entry.prepaid, entry.crossing, entry.carrier_fees, entry.exempt)
        if entry.arrival not in first:
            first[entry.arrival] = (item.line, terms)
            kept.append(item)
            continue
        line, expected = first[entry.arrival]
        if terms != expected:
            rejected.append(Rejected(item.line, item.reference, [
                "Arrival %s is a %s on line %d (prepaid: %s, crossing %d, fees passed on: %s, exempt: %s); this row "
                "describes it differently." % (entry.arrival, expected[0], line, "yes" if expected[1] else "no",
                                               expected[2], expected[3], expected[4] or "no")]))
            continue
        steps = [replace(s, amount=0.0, rule="charged once for arrival %s, on line %d" % (entry.arrival, line))
                 if s.per == "arrival" else s for s in item.result.steps]
        kept.append(replace(item, result=replace(item.result, steps=steps)))
    return kept, sorted(rejected, key=lambda r: r.line)


def by_origin(assessed):
    """Totals per origin, the largest duty first."""
    totals = {}
    for item in assessed:
        row = totals.setdefault(item.result.entry.origin, {"shipments": 0, "value": 0, "ordinary": 0.0,
                                                           "chapter_99": 0.0, "deposits": 0.0,
                                                           "fees": 0.0})
        row["shipments"] += 1
        row["value"] += item.result.entered_value
        row["ordinary"] += item.result.part("duty")
        row["chapter_99"] += item.result.part("chapter 99")
        row["deposits"] += item.result.part("deposit")
        row["fees"] += item.result.part("fee")
    rows = [dict(row, origin=origin, duty=row["ordinary"] + row["chapter_99"] + row["deposits"])
            for origin, row in totals.items()]
    return sorted((dict(row, rate=row["duty"] / row["value"]) for row in rows), key=lambda r: -r["duty"])
