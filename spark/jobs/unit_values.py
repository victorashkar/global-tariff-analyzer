"""Databricks task `unit_values` (resources/trade_by_code_job.yml): tariffatlas/spark/unit_values.py on the job cluster."""
import sys

from task import run_task

run_task("unit_values", sys.argv[1:])
