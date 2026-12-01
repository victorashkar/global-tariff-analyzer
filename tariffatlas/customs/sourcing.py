"""The same goods at the same price from other origins: only the duty layers change.

This answers "what would the border charge", not "who is cheaper": prices, freight and
eligibility for a trade agreement differ by origin and are held fixed here.
"""
from dataclasses import replace

from .entry import assess
from .stacking import StackingError


def compare(store, entry, origins):
    """[(origin, Assessment or None, reason)] with the lowest amount owed first.

    Choices tied to one origin, such as a product-list heading that names it, are tried on
    the others and reported when they cannot apply there.
    """
    rows = []
    for origin in dict.fromkeys(o for o in origins if o != "USA"):
        try:
            rows.append((origin, assess(store, replace(entry, origin=origin)), ""))
        except StackingError as exc:
            rows.append((origin, None, str(exc)))
    return sorted(rows, key=lambda row: (row[1] is None, row[1].owed if row[1] else 0, row[0]))
