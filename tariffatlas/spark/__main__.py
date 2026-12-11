"""python -m tariffatlas.spark [--base DIR]: covered_shares, ordinary_rates and unit_values in one Spark session."""
import sys

from . import run_all

run_all(sys.argv[1:])
