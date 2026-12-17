"""Databricks task `bound_rates` (resources/trade_by_code_job.yml): tariffatlas/spark/bound_rates.py on the job cluster."""
import sys

from task import run_task

run_task("bound_rates", sys.argv[1:])
