"""Print the figures in the README's Results section, computed from the stored data.

    python scripts/results.py

Nothing is fetched; the same data gives the same output.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tariffatlas import market_tests, model_check, recorded, trade_shift   # noqa: E402
from tariffatlas.paths import DATA                                         # noqa: E402
from tariffatlas.store import default_store                                # noqa: E402

BILLION = 1e9


def recorded_section(store):
    shift = recorded.shift(store, 2024, 2025)
    rows = {r["iso3"]: r for r in shift["rows"]}
    print("1. Recorded US imports, 2024 to 2025 (IMF)")
    print("   All partners: $%.1f bn -> $%.1f bn (%+.2f%%)" % (
        shift["world_before"] / BILLION, shift["world_after"] / BILLION,
        shift["world_change"] / shift["world_before"] * 100))
    for iso3 in ("CHN", "TWN", "VNM", "MEX", "CAN"):
        r = rows[iso3]
        print("   %-8s $%6.1f bn -> $%6.1f bn (%+6.2f%%), share %5.2f%% -> %5.2f%%" % (
            r["name"][:8], r["before"] / BILLION, r["after"] / BILLION, r["change_pct"],
            r["share_before"], r["share_after"]))
    print()


def model_section(store):
    model = trade_shift.every_origin(store)
    check = model_check.compare(model, recorded.shift(store, 2024, 2025), 5e9)
    lost = sum(p["record_says_lost"] for p in check["pairs"])
    print("2. Every-origin model against the record (origins with at least $5 bn of US imports in 2024)")
    print("   Model, all imports under today's duties: %+.2f%%; record, 2024 to 2025: %+.2f%%" % (
        check["model_pct"], check["record_pct"]))
    print("   Origins compared: %d" % check["n"])
    print("   Spearman rank correlation, predicted vs recorded %% change: %+.3f (p = %.2f)" % (
        check["spearman"], check["p"]))
    print("   Gained or lost ground as the model said: %d of %d" % (check["hits"], check["n"]))
    print("   Origins that really lost share: %d of %d (guessing 'all lose' gets this many right)" % (
        lost, check["n"]))
    worst = sorted(check["pairs"], key=lambda p: p["predicted_pct"] - p["recorded_pct"])[:5]
    print("   Largest misses (predicted vs recorded):",
          ", ".join("%s %+.1f%% vs %+.1f%%" % (p["iso3"], p["predicted_pct"], p["recorded_pct"]) for p in worst))
    print()


def event_section():
    market = json.loads((DATA / "markets" / "event_study.json").read_text(encoding="utf-8"))
    rows = market_tests.tabulate(market)
    below = market_tests.count_below(rows)
    print("3. Event study of 12 US industries on real returns")
    print("   Averages tested: %d; largest |t|: %.2f" % (len(rows), max(abs(r["t"]) for r in rows)))
    print("   Below 5%%: t test %d, sign %d, rank %d; after Holm %d, after Benjamini-Hochberg %d" % (
        below["p"], below["sign"], below["rank"], below["holm"], below["bh"]))


def main():
    store = default_store()
    recorded_section(store)
    model_section(store)
    event_section()


if __name__ == "__main__":
    main()
