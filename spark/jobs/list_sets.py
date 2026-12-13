"""Databricks task `list_sets` (resources/trade_by_code_job.yml): tariffatlas/spark/list_sets.py on the job cluster."""
import sys

from task import run_task

run_task("list_sets", sys.argv[1:])
