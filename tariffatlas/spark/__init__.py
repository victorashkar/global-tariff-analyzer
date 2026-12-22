"""Jobs that run on Apache Spark: covered_shares, freight_by_code, ordinary_rates, unit_values, unit_values_hts8,
list_sets, covered_shares_hts10, eu_listed_lines, bound_rates, usmca_claims_hts10 and bound_unit_aves.

Each reads and writes the CSVs under one base folder, the same layout as data/ (comtrade/partners/*.csv in,
comtrade/*.csv out; freight_by_code also reads census/charges_hts10.csv; unit_values_hts8 also reads census/imports_hts10_units.csv; covered_shares_hts10 also reads
census/usmca_monthly_hts10_all/*.csv and rewrites the Canadian and Mexican rows of comtrade/covered_shares.csv; eu_listed_lines reads
eurostat/imports_from_us_cn8.csv and wto/notice_lines.csv and writes eurostat/listed_codes.csv and listed_groups.csv; bound_rates reads
wto/bound_lines.csv, wto/bound_places.csv, wto/bound_editions.csv, the US exports of wto/, hs/hs6_codes.csv and the seed
warehouse/seeds/hs_correlations.csv and writes wto/bound_groups.csv; usmca_claims_hts10 reads
census/usmca_monthly_hts10_all/*.csv and writes census/usmca_claims_hts10_all.csv; bound_unit_aves reads the bound lines,
wto/us_exports_bound_weights.csv and wto/bound_exchange_rates.csv and writes wto/bound_unit_aves.csv; list_sets reads the files the dbt
build writes to list_sets/ with comtrade/us_imports_hs6.csv and writes list_sets/parts.csv). Locally the base is data/; the
Databricks bundle (databricks.yml) passes a Unity Catalog volume with --base. The tariff schedule itself is always
read from the repository's data/hts.

    python -m tariffatlas.spark [--base DIR] [--partners GBR,FRA]   the eleven jobs in one Spark session
    python -m tariffatlas.spark.<job> [--base DIR] [--partners ...]  one job, as a Databricks task runs it

--partners limits the jobs to those partner files (the Databricks job passes its `partners` parameter, the
same list as the Airflow DAG's TRADE_PARTNERS); empty or absent reads every file. --chapters (covered_shares_hts10
only; the Databricks job's `line_chapters` parameter) names the chapters read by 10-digit line, 01 to 97 when absent.
"""
import argparse
import os
from pathlib import Path

from ..paths import DATA

JOBS = ("covered_shares", "freight_by_code", "ordinary_rates", "unit_values", "unit_values_hts8", "list_sets",
        "covered_shares_hts10", "eu_listed_lines", "bound_rates", "usmca_claims_hts10", "bound_unit_aves")
# Set this instead of --base to move every job's files at once.
BASE_VARIABLE = "TARIFFATLAS_JOB_BASE"


def arguments(argv=()):
    """(base folder, partners) from --base (else $TARIFFATLAS_JOB_BASE, else data/) and --partners (a comma list
    of ISO codes; None, meaning every partner file, when it is absent or empty)."""
    parser = argparse.ArgumentParser(description="Read and write the job's CSVs under a base folder.")
    parser.add_argument("--base", default=os.environ.get(BASE_VARIABLE) or str(DATA),
                        help="folder laid out like data/ (default: data/ or $%s)" % BASE_VARIABLE)
    parser.add_argument("--partners", default="", help="comma list of partners to read (default: every file)")
    parser.add_argument("--chapters", default="", help="covered_shares_hts10 only: the chapters to read by 10-digit "
                                                       "line, a comma list such as 01-97 (default: 01 to 97)")
    args = parser.parse_args(list(argv))
    chosen = sorted({p.strip().upper() for p in args.partners.split(",") if p.strip()})
    return Path(args.base), chosen or None


def chapters_argument(argv=()):
    """The chapters of --chapters as sorted two-digit text (census.chapter_list), or None when it is absent or empty;
    only covered_shares_hts10 reads it (the Databricks job passes its `line_chapters` parameter)."""
    from ..sources import census
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--chapters", default="")
    known, _ = parser.parse_known_args(list(argv))
    return census.chapter_list(known.chapters) if known.chapters.strip() else None


def base_path(argv=()):
    """The base folder from --base, else $TARIFFATLAS_JOB_BASE, else data/."""
    return arguments(argv)[0]


def partner_files(folder, partners=None):
    """The partner CSVs of `folder`, sorted; only those of `partners` when it is given."""
    files = sorted(Path(folder).glob("*.csv"))
    return [p for p in files if partners is None or p.stem in set(partners)]


def comtrade_folder(base):
    return Path(base) / "comtrade"


def run_all(argv=(), log=print):
    """The eleven jobs in order in one Spark session, as the Airflow DAG's last task and scripts run them."""
    from importlib import import_module

    from ..store import Store
    from .covered_shares import session
    (base, partners), store, spark = arguments(argv), Store(), session("tariffatlas")
    try:
        for name in JOBS:
            log(import_module("." + name, __name__).run(spark, store, base, partners))
    finally:
        spark.stop()
