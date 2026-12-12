"""Databricks task `unit_values_hts8` (resources/trade_by_code_job.yml): tariffatlas/spark/unit_values_hts8.py on the
job cluster."""
import sys

from task import run_task

run_task("unit_values_hts8", sys.argv[1:])
