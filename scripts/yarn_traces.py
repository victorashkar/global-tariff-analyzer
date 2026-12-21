"""Write the dbt seed warehouse/seeds/yarn_supplier_traces.csv: every yarn the worked cases of the origin page trace
to their supplier's fibers (web/origin_pages.YARN_EXAMPLES) and every fabric they trace to its supplier's yarns
(FABRIC_EXAMPLES, and the gloves of FABRIC_SET_EXAMPLES), with the rule of the yarn's or fabric's own code the app read
from the stored rules by SQL. The dbt test yarn_supplier_traces_hold_to_stored_rules holds each row to a row of the seed
fta_origin_rules; tests/test_yarn_suppliers.py checks this file is what the app finds today.

    python scripts/yarn_traces.py
"""
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tariffatlas.customs import yarn_suppliers      # noqa: E402
from tariffatlas.store import default_store         # noqa: E402

SEEDS = ROOT / "warehouse" / "seeds"
SEED = SEEDS / "yarn_supplier_traces.csv"


def cases():
    from tariffatlas.web import origin_pages
    return [("korea_us_cotton", origin_pages.KOREA_YARN_EXAMPLE),
            ("korea_indian_cotton", origin_pages.KOREA_YARN_INDIA_EXAMPLE),
            ("korea_stripes", origin_pages.KOREA_STRIPES_EXAMPLE),
            ("honduras_stripes", origin_pages.HONDURAS_STRIPES_EXAMPLE),
            ("korea_shirting_us_cotton", origin_pages.KOREA_FABRIC_EXAMPLE),
            ("korea_shirting_indian_cotton", origin_pages.KOREA_FABRIC_INDIA_EXAMPLE),
            ("guatemala_set_us_cotton", origin_pages.GUATEMALA_SET_TRACED_EXAMPLE),
            ("guatemala_set_indian_cotton", origin_pages.GUATEMALA_SET_INDIA_EXAMPLE)]


def rows(store=None):
    store = store or default_store()
    with open(SEEDS / "fta_origin_rules.csv", newline="", encoding="utf-8") as handle:
        stored = list(csv.DictReader(handle))
    return yarn_suppliers.seed_rows(store.book, cases(), stored)


def main():
    found = rows()
    with SEED.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, yarn_suppliers.SEED_FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(found)
    print("%d yarn and fabric traces written to %s" % (len(found), SEED.relative_to(ROOT)))


if __name__ == "__main__":
    main()
