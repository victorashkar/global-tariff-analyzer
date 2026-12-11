"""Databricks task `ordinary_rates` (resources/trade_by_code_job.yml): tariffatlas/spark/ordinary_rates.py on the job cluster."""
import sys

from task import run_task

run_task("ordinary_rates", sys.argv[1:])
