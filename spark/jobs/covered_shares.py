"""Databricks task `covered_shares` (resources/trade_by_code_job.yml): tariffatlas/spark/covered_shares.py on the job cluster."""
import sys

from task import run_task

run_task("covered_shares", sys.argv[1:])
