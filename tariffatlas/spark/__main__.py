"""python -m tariffatlas.spark [--base DIR]: covered_shares, freight_by_code, ordinary_rates, unit_values, unit_values_hts8, list_sets, covered_shares_hts10 and eu_listed_lines in one Spark session."""
import sys

from . import run_all

run_all(sys.argv[1:])
