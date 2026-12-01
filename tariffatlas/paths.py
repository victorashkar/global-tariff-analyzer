"""Where things live in the repository."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
CACHE = ROOT / ".cache"
SYNTHETIC_SHIPMENTS = DATA / "synthetic" / "shipments.csv"
