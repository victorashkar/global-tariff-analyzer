"""Databricks task `freight_by_code` (resources/trade_by_code_job.yml): tariffatlas/spark/freight_by_code.py on the job
cluster."""
import sys

from task import run_task

run_task("freight_by_code", sys.argv[1:])
