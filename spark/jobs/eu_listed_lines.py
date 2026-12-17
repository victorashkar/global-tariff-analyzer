"""Databricks task `eu_listed_lines` (resources/trade_by_code_job.yml): tariffatlas/spark/eu_listed_lines.py on the job cluster."""
import sys

from task import run_task

run_task("eu_listed_lines", sys.argv[1:])
