"""Where things live in the repository."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
CACHE = ROOT / ".cache"
SYNTHETIC_SHIPMENTS = DATA / "synthetic" / "shipments.csv"
# The dbt seed of the stacking rules proclamations set (each quoting its stored Federal Register document); the app
# reads it too, for the cap a shipment's worksheet applies.
STACKING_RULES = ROOT / "warehouse" / "seeds" / "stacking_rules.csv"
