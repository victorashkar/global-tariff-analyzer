"""Many shipments at once. A bad row is reported with its line and reason; the rest still count."""
from dataclasses import dataclass

from . import rates, stacking, valuation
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
    return assessed, rejected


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
