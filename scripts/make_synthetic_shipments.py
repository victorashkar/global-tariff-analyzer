"""SYNTHETIC shipments for trying the shipments page. Random numbers, not anybody's imports.

    python scripts/make_synthetic_shipments.py     writes data/synthetic/shipments.csv

Each shipment names a real HTS code (chapters 1 to 97), and the ordinary rate is looked up from
the stored schedule when the file is assessed: two free lines, four ad valorem, one specific and
one compound, five of them 10-digit lines that take their 8-digit parent's rate. The pairing of
goods with origins, prices and quantities is random. The antidumping deposit rates and the
first-sale prices are invented, not from any order or any company, and the metals heading
9903.82.02 is only put on the auto parts line.
"""
import csv
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tariffatlas.paths import SYNTHETIC_SHIPMENTS      # noqa: E402
from tariffatlas.store import default_store             # noqa: E402

COLUMNS = ["reference", "origin", "price", "terms", "freight", "insurance", "hts", "quantity", "transport",
           "product_lists", "fee_exempt", "antidumping", "first_sale", "entry_type"]
ORIGINS = ["CHN", "VNM", "MEX", "DEU", "JPN", "IND", "BRA", "TWN"]
# Smartphones; wooden dining tables; other motor vehicle parts; ceiling fans; tennis shoes with leather uppers
# valued over $2.50 a pair; men's cotton sweaters; candied citrus peel; fresh Agaricus mushrooms.
CODES = ["8517.13.00.00", "9403.60.80.40", "8708.99.81.80", "8414.51.30.00", "6403.99.90.41", "6110.20.20.10",
         "2006.00.60.00", "0709.51.01.50"]
METALS = "8708.99.81.80"
DEPOSITS = ["25.5", "62.1", "145.0"]
INFORMAL_LIMIT = 2500


def make(seed=7, count=60):
    """Rows as text, the way a user's file would hold them."""
    rng = np.random.default_rng(seed)
    book = default_store().book
    rows = []
    for number in range(1, count + 1):
        origin = str(rng.choice(ORIGINS))
        code = str(rng.choice(CODES))
        line = book.line(code) if book.line(code).general else book.parent(code)
        rate = line.general
        parcel = rng.random() < 0.1
        price = round(float(rng.uniform(300, 2400) if parcel else rng.lognormal(10.2, 1.1)), 2)
        terms = str(rng.choice(["FOB", "FOB", "CIF", "EXW"]))
        transport = str(rng.choice(["land", "air"] if origin == "MEX" else ["ocean", "ocean", "air"]))
        metal = rng.random() < 0.1
        deposit = rng.random() < 0.5 and origin == "CHN"
        middleman = terms == "FOB" and rng.random() < 0.3
        small = terms in ("FOB", "EXW") and price <= INFORMAL_LIMIT
        rows.append({
            "reference": "SYN-%03d" % number, "origin": origin, "price": "%.2f" % price, "terms": terms,
            "freight": "%.2f" % (price * rng.uniform(0.02, 0.09)), "insurance": "%.2f" % (price * 0.004),
            "hts": code, "quantity": "%d" % max(1, price / rng.uniform(2, 12)) if "¢" in rate else "",
            "transport": transport, "product_lists": "9903.82.02" if metal and code == METALS else "",
            "fee_exempt": "yes" if origin == "MEX" and rate == "Free" else "",
            "antidumping": str(rng.choice(DEPOSITS)) if deposit else "",
            "first_sale": "%.2f" % (price * rng.uniform(0.80, 0.92)) if middleman else "",
            "entry_type": "informal automated" if small else ""})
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
