"""Jobs that run on Apache Spark: covered_shares, ordinary_rates and unit_values, in that order.

Each reads and writes the CSVs under one base folder, the same layout as data/ (comtrade/partners/*.csv in,
comtrade/*.csv out). Locally the base is data/; the Databricks bundle (databricks.yml) passes a Unity Catalog
volume with --base. The tariff schedule itself is always read from the repository's data/hts.

    python -m tariffatlas.spark [--base DIR]                    the three jobs in one Spark session
    python -m tariffatlas.spark.<job> [--base DIR]              one job, as a Databricks task runs it
"""
import argparse
import os
from pathlib import Path

from ..paths import DATA

JOBS = ("covered_shares", "ordinary_rates", "unit_values")
# Set this instead of --base to move every job's files at once.
BASE_VARIABLE = "TARIFFATLAS_JOB_BASE"


def base_path(argv=()):
    """The base folder from --base, else $TARIFFATLAS_JOB_BASE, else data/."""
    parser = argparse.ArgumentParser(description="Read and write the job's CSVs under a base folder.")
    parser.add_argument("--base", default=os.environ.get(BASE_VARIABLE) or str(DATA),
                        help="folder laid out like data/ (default: data/ or $%s)" % BASE_VARIABLE)
    return Path(parser.parse_args(list(argv)).base)


def comtrade_folder(base):
    return Path(base) / "comtrade"


def run_all(argv=(), log=print):
    """The three jobs in order in one Spark session, as the Airflow DAG's last task and scripts run them."""
    from importlib import import_module

    from ..store import Store
    from .covered_shares import session
    base, store, spark = base_path(argv), Store(), session("tariffatlas")
    try:
        for name in JOBS:
            log(import_module("." + name, __name__).run(spark, store, base))
    finally:
        spark.stop()
