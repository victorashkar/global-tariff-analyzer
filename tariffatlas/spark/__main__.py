"""python -m tariffatlas.spark [--base DIR]: covered_shares, ordinary_rates, unit_values and unit_values_hts8 in one Spark session."""
import sys

from . import run_all

run_all(sys.argv[1:])
