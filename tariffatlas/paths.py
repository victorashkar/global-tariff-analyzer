"""Where things live in the repository."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
CACHE = ROOT / ".cache"
SYNTHETIC_SHIPMENTS = DATA / "synthetic" / "shipments.csv"
# The dbt seed of the stacking rules proclamations set (each quoting its stored Federal Register document); the app
# reads it too, for the cap a shipment's worksheet applies.
STACKING_RULES = ROOT / "warehouse" / "seeds" / "stacking_rules.csv"
# The dbt seed that follows the US lines of USMCA Annex 4-B Section C no longer in the schedule to today's lines,
# step by step through the USITC change records; the origin rules read it too.
SECTION_C_CONCORDANCE = ROOT / "warehouse" / "seeds" / "section_c_concordance.csv"
SECTION_C_SUPPLEMENT = ROOT / "warehouse" / "seeds" / "section_c_supplement.csv"
# The dbt seeds of the Appendix to USMCA Annex 4-B: Table A.1's core parts and the thresholds of the four tests a
# passenger vehicle or light truck must meet, each quoting data/usmca/appendix_automotive.txt; the origin page reads them.
AUTOMOTIVE_CORE_PARTS = ROOT / "warehouse" / "seeds" / "automotive_core_parts.csv"
AUTOMOTIVE_THRESHOLDS = ROOT / "warehouse" / "seeds" / "automotive_thresholds.csv"
# The dbt seed of the chapter notes of USMCA Annex 4-B for chapters 61 to 63 (sewing thread, pocket bags, fabrics that
# must be formed in the region), each quoting data/usmca/chapter4_annexes.txt; the origin page applies them.
USMCA_CHAPTER_NOTES = ROOT / "warehouse" / "seeds" / "usmca_chapter_notes.csv"
# The dbt seed of the product-specific rules of KORUS (Annex 6-A) and CAFTA-DR (Annex 4.1), one row per way to qualify,
# read from data/fta_origin/texts.jsonl (sources/fta_rules.py); the origin page loads it.
FTA_ORIGIN_RULES = ROOT / "warehouse" / "seeds" / "fta_origin_rules.csv"
KORUS_SHORT_SUPPLY = ROOT / "warehouse" / "seeds" / "korus_short_supply.csv"
KORUS_TEXTILE_PROVISIONS = ROOT / "warehouse" / "seeds" / "korus_textile_provisions.csv"
# The dbt seeds of the KORUS rule changes USTR's annex does not print yet (one row per amended way, and the quotes
# behind each, found by a dbt test in data/fta_origin/amendments.jsonl); the origin page applies an amended way from
# its date (customs/rule_amendments.py).
FTA_RULE_AMENDMENTS = ROOT / "warehouse" / "seeds" / "fta_rule_amendments.csv"
FTA_RULE_AMENDMENT_QUOTES = ROOT / "warehouse" / "seeds" / "fta_rule_amendment_quotes.csv"
# The dbt seed of the WCO's correlation tables between HS editions (2002 to 2022), one row per pair of old and new
# 6-digit codes read from data/hs/wco_table_ii.jsonl (sources/hs_correlation.py); the bound rates walk a Schedule's
# codes through it to the trade's edition (bound_conversion.py, spark/bound_rates.py).
HS_CORRELATIONS = ROOT / "warehouse" / "seeds" / "hs_correlations.csv"
