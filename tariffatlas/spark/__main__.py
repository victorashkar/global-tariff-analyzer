"""python -m tariffatlas.spark [--base DIR]: covered_shares, freight_by_code, ordinary_rates, unit_values, unit_values_hts8, list_sets, covered_shares_hts10, eu_listed_lines, bound_rates, usmca_claims_hts10 and bound_unit_aves in one Spark session."""
import sys

from . import run_all

run_all(sys.argv[1:])
