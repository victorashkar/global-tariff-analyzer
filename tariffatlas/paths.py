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
# The dbt seed of the product-specific rules of KORUS (Annex 6-A) and CAFTA-DR (Annex 4.1), one row per way to qualify,
# read from data/fta_origin/texts.jsonl (sources/fta_rules.py); the origin page loads it.
FTA_ORIGIN_RULES = ROOT / "warehouse" / "seeds" / "fta_origin_rules.csv"
