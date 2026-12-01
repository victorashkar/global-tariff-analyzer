"""SYNTHETIC shipments for trying the shipments page. Random numbers, not anybody's imports.

    python scripts/make_synthetic_shipments.py     writes data/synthetic/shipments.csv

Ordinary rates are drawn from rate texts of the kinds the schedule uses. They are not
the rates of real products, and no description of goods is given for that reason.
"""
import csv
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tariffatlas.paths import SYNTHETIC_SHIPMENTS      # noqa: E402

COLUMNS = ["reference", "origin", "price", "terms", "freight", "insurance", "rate", "quantity", "transport",
           "product_lists", "fee_exempt"]
ORIGINS = ["CHN", "VNM", "MEX", "DEU", "JPN", "IND", "BRA", "TWN"]
RATES = ["Free", "Free", "2.5%", "4.4%", "8.5%", "16%", "6¢/kg", "2.4¢/kg + 5%"]


def make(seed=7, count=60):
    """Rows as text, the way a user's file would hold them."""
    rng = np.random.default_rng(seed)
    rows = []
    for number in range(1, count + 1):
        origin = str(rng.choice(ORIGINS))
        rate = str(rng.choice(RATES))
        price = round(float(rng.lognormal(10.2, 1.1)), 2)
        terms = str(rng.choice(["FOB", "FOB", "CIF", "EXW"]))
        transport = str(rng.choice(["land", "air"] if origin == "MEX" else ["ocean", "ocean", "air"]))
        metal = rng.random() < 0.1
        rows.append({
            "reference": "SYN-%03d" % number, "origin": origin, "price": "%.2f" % price, "terms": terms,
            "freight": "%.2f" % (price * rng.uniform(0.02, 0.09)), "insurance": "%.2f" % (price * 0.004),
            "rate": rate, "quantity": "%d" % max(1, price / rng.uniform(2, 12)) if "¢" in rate else "",
            "transport": transport, "product_lists": "9903.82.02" if metal else "",
            "fee_exempt": "yes" if origin == "MEX" and rate == "Free" else ""})
    return rows


def write(path=SYNTHETIC_SHIPMENTS):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(make())


if __name__ == "__main__":
    write()
    print("SYNTHETIC shipments written to %s" % SYNTHETIC_SHIPMENTS)
