"""Databricks task `bound_unit_aves` (resources/trade_by_code_job.yml): tariffatlas/spark/bound_unit_aves.py on the job cluster."""
import sys

from task import run_task

run_task("bound_unit_aves", sys.argv[1:])
