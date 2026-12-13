"""python -m tariffatlas.spark [--base DIR]: covered_shares, ordinary_rates, unit_values, unit_values_hts8 and list_sets in one Spark session."""
import sys

from . import run_all

run_all(sys.argv[1:])
