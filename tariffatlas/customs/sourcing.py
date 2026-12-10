"""The same goods at the same price from other origins: only the duty layers change.

This answers "what would the border charge", not "who is cheaper": prices, freight and
eligibility for a trade agreement differ by origin and are held fixed here. Antidumping and
countervailing deposits belong to an order on one origin's producers, and a first sale to one
producer's middleman, so other origins drop both.
"""
from dataclasses import replace

from . import rates
from .entry import assess
from .stacking import StackingError

TOLERANCE = 0.005


def from_origin(entry, origin, book=None, **changes):
    """The same shipment made in `origin`; deposits and the first sale stay only on the entry's own origin.

    A rate looked up by code is looked up again, since column 2 origins pay another rate."""
    if origin != entry.origin:
        changes.update(antidumping=0.0, countervailing=0.0,
                       sale=replace(changes.get("sale", entry.sale), first_sale=None))
        if entry.schedule is not None and book is not None:
            rate, schedule = rates.lookup(book, entry.schedule.code, origin)
            changes.update(schedule=schedule, **({"rate": rate} if entry.rate_from == "schedule" else {}))
    return replace(entry, origin=origin, **changes)


def compare(store, entry, origins):
    """[(origin, Assessment or None, reason)] with the lowest amount owed first.

    Choices tied to one origin, such as a product-list heading that names it, are tried on
    the others and reported when they cannot apply there.
    """
    rows = []
    for origin in dict.fromkeys(o for o in origins if o != "USA"):
        try:
            rows.append((origin, assess(store, from_origin(entry, origin, getattr(store, "book", None))), ""))
        except (StackingError, rates.RateError) as exc:
            rows.append((origin, None, str(exc)))
    return sorted(rows, key=lambda row: (row[1] is None, row[1].owed if row[1] else 0, row[0]))


def break_even_price(store, entry, origin, target):
    """Price from `origin` at which the landed cost equals `target`, or None when even a price
    near the freight inside it costs more. Found by bisection: landed cost rises with price,
    and the fee's floor and cap rule out one formula. Whole-dollar values leave steps of cents.
    """
    def landed(price):
        return assess(store, from_origin(entry, origin, getattr(store, "book", None),
                                         sale=replace(entry.sale, price=price))).landed_cost

    inside = entry.sale.freight + entry.sale.insurance if entry.sale.terms in ("CFR", "CIF") else 0.0
    low, high = inside + 1.0, max(target, inside + 1.0)
    if landed(low) > target:
        return None
    while high - low > TOLERANCE:
        middle = (low + high) / 2
        low, high = (middle, high) if landed(middle) <= target else (low, middle)
    return round(low, 2)
