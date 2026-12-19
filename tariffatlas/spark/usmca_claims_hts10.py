"""USMCA claims of Canada and Mexico by month and 10-digit line in every chapter: a PySpark job.

    python -m tariffatlas.spark.usmca_claims_hts10 [--base DIR] [--partners CAN,MEX]
        reads DIR/census/usmca_monthly_hts10_all/YYYY-MM.csv; writes DIR/census/usmca_claims_hts10_all.csv

Census's monthly files by 10-digit number in all 97 chapters (the latest 12 months, written by scripts/refresh.py
census_hts10_all) give each line's dollars by special program indicator and rate provision. This job sums them by
year, month, partner and line, the way the dbt incremental model usmca_claims_monthly_hts10_all does:

    imports_usd            every dollar of the line in the month
    claimed_usd            entered under USMCA (program S or S+) on a rate provision that is not dutiable
    claimed_dutiable_usd   entered under USMCA but dutiable (a car claimed under USMCA still owes its section 232
                           heading, rate provision 69)
    program_free_usd       free under any special program (rate provision kind 'program')
    dutiable_usd           dutiable, whatever the program

The kind of each rate provision is the one Census's reader wrote in the file's `kind` column
(census.RATE_PROVISIONS); the dbt model takes it from the seed rate_provisions, so the dbt test
usmca_claims_hts10_all_match_the_spark_job, which holds every line of this file to the model within a cent, also
checks that the two agree.

It reads no file another job writes and no job reads what it writes, so the Databricks task waits for none.
"""
import csv
import sys
from pathlib import Path

from ..sources import census
from . import arguments
from .covered_shares_hts10 import LINE_SCHEMA, read_lines

OUTPUT = "usmca_claims_hts10_all.csv"
FIELDS = ("year", "month", "partner", "hts10", "hs6", "imports_usd", "claimed_usd", "claimed_dutiable_usd",
          "program_free_usd", "dutiable_usd")
USMCA = ("S", "S+")


def claims_by_line(lines):
    """FIELDS for every year, month, partner and 10-digit line of `lines` (LINE_SCHEMA)."""
    from pyspark.sql import functions as F
    usmca = F.col("program").isin(*USMCA)
    dutiable = F.col("kind") == "dutiable"

    def dollars(condition):
        return F.sum(F.when(condition, F.col("value_usd")).otherwise(F.lit(0.0)))
    return (lines.groupBy("year", "month", "partner", "hts10")
            .agg(F.sum("value_usd").alias("imports_usd"),
                 dollars(usmca & ~dutiable).alias("claimed_usd"),
                 dollars(usmca & dutiable).alias("claimed_dutiable_usd"),
                 dollars(F.col("kind") == "program").alias("program_free_usd"),
                 dollars(dutiable).alias("dutiable_usd"))
            .withColumn("hs6", F.substring("hts10", 1, 6))
            .orderBy("year", "month", "partner", "hts10")
            .select(*FIELDS))


def write(rows, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        out = csv.writer(handle, lineterminator="\n")
        out.writerow(FIELDS)
        for r in rows:
            out.writerow([r.year, r.month, r.partner, r.hts10, r.hs6] +
                         ["%.2f" % getattr(r, f) for f in FIELDS[5:]])


def run(spark, store, base, partners=None):
    """The job over the files under `base` (the partners of `partners` only, when given): writes
    census/usmca_claims_hts10_all.csv. `store` is unused; every job takes it."""
    path = Path(base) / "census" / OUTPUT
    lines = read_lines(spark, base)
    if lines is None:
        return "no 10-digit lines under %s: %s not written" % (Path(base) / "census" / census.HTS10_ALL_FOLDER, path)
    if partners:
        lines = lines.where(lines.partner.isin(*partners))
    rows = claims_by_line(lines).collect()
    write(rows, path)
    months = sorted({(r.year, r.month) for r in rows})
    claimed = sum(r.claimed_usd for r in rows)
    imports = sum(r.imports_usd for r in rows)
    return "%d lines of %s by month (%s to %s, %d months), $%.0f claimed free under USMCA of $%.0f, written to %s" % (
        len(rows), ", ".join(sorted({r.partner for r in rows})) or "no partner",
        "%d-%02d" % months[0] if months else "-", "%d-%02d" % months[-1] if months else "-", len(months),
        claimed, imports, path)


def main(argv=()):
    from ..store import Store
    from .covered_shares import session
    (base, partners), store, spark = arguments(argv), Store(), session("usmca_claims_hts10")
    try:
        print(run(spark, store, base, partners))
    finally:
        spark.stop()


if __name__ == "__main__":
    main(sys.argv[1:])
