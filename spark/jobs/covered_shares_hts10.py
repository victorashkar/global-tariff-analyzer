"""Databricks task `covered_shares_hts10` (resources/trade_by_code_job.yml): tariffatlas/spark/covered_shares_hts10.py on the job cluster."""
import sys

from task import run_task

run_task("covered_shares_hts10", sys.argv[1:])
