"""What each Databricks task of resources/trade_by_code_job.yml runs: one job's run() of tariffatlas/spark/ on the
cluster's Spark session, with --base and --partners from the task's parameters (and --chapters for
covered_shares_hts10, through its options()).

The cluster already has a Spark session, so this takes it (getOrCreate) and leaves it running; the local entry
points (python -m tariffatlas.spark) start and stop their own in local mode instead. Nothing in the tariffatlas
package knows which of the two called it.
"""
import os
import sys
from importlib import import_module
from pathlib import Path


def repository():
    """The bundle's copy of the repository: two folders above this file (spark/jobs/)."""
    try:
        here = Path(__file__).resolve().parent
    except NameError:  # some runners execute the file without __file__; they start in its folder
        here = Path(os.getcwd())
    return here.parent.parent


def run_task(job, argv):
    sys.path.insert(0, str(repository()))
    from pyspark.sql import SparkSession

    from tariffatlas.spark import arguments
    from tariffatlas.store import Store
    module = import_module("tariffatlas.spark." + job)
    base, partners = arguments(argv)
    options = module.options(argv) if hasattr(module, "options") else {}
    print(module.run(SparkSession.builder.getOrCreate(), Store(), base, partners, **options))
