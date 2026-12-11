"""Covered share of every partner's US imports by WITS product group, as a PySpark job in local mode.

    python -m tariffatlas.spark.covered_shares          writes data/comtrade/covered_shares.csv, and the
                                                        ordinary rates of tariffatlas/spark/ordinary_rates.py

Reads the per-partner Comtrade files (data/comtrade/partners/*.csv: US imports by 6-digit HS code), the
8-digit subheadings of the schedule and the goods lists of US notes 50 and 52, and writes for each partner
and product group: its imports, the part on a list the code alone decides, the part on a list with a
condition, and the share the partner's country-wide heading still reaches (the covered share).

The rule is the one of tariffatlas/sql/exempt_trade.sql, which the tests hold this job to, to the dollar:

- The lists name 8-digit subheadings; trade is known by 6-digit code. A code's trade is split evenly over
  its subheadings, so a code with 2 of its 6 subheadings listed has 2/6 of its trade listed.
- A subheading is listed when an entry lifting the partner's heading is one of its prefixes: '', or its
  first 2, 4, 6 or 8 digits. The prefixes are written out and joined on equality, so the join is an
  ordinary hash join and not a scan of 10,877 entries per subheading.
- A subheading on an unconditional list counts as listed even if a conditional list holds it too.
- Codes with trade but no line in chapters 1 to 97 count as covered.

    covered share                    = 1 - listed / imports
    covered share if conditions met  = covered share - conditional / imports

Spark runs inside this process with `local[*]` (no cluster, no account). It needs Java 17 or 21.
"""
import csv
import os
import sys
from pathlib import Path

from ..paths import DATA

TRADE = DATA / "comtrade" / "partners"
OUT = DATA / "comtrade" / "covered_shares.csv"
FIELDS = ("partner", "year", "heading", "product_group", "imports_usd", "listed_usd", "conditional_usd",
          "covered_share", "covered_share_if_conditions_met")


def session(app="covered_shares"):
    """A local SparkSession: no web UI, few shuffle partitions (the tables are small), Python workers on this
    interpreter, and the driver on the loopback address so that no network name has to resolve."""
    os.environ.setdefault("PYSPARK_PYTHON", sys.executable)
    from pyspark.sql import SparkSession
    spark = (SparkSession.builder.master("local[*]").appName(app)
             .config("spark.ui.enabled", "false")
             .config("spark.ui.showConsoleProgress", "false")
             .config("spark.sql.shuffle.partitions", "8")
             .config("spark.driver.host", "127.0.0.1")
             .config("spark.driver.bindAddress", "127.0.0.1")
             .getOrCreate())
    spark.sparkContext.setLogLevel("ERROR")
    return spark


def covered_shares(trade, headings, lists, subheadings, groups):
    """DataFrame with FIELDS, one row per partner and product group with trade.

    trade        partner, year, hs6, value_usd    (only each partner's latest year is used)
    headings     partner, heading                 (the country-wide heading whose reach is measured)
    lists        heading, hts_prefix, condition_text   (entries down to 8 digits, by the heading they lift)
    subheadings  sub8
    groups       first_chapter, last_chapter, product_group
    """
    from pyspark.sql import functions as F

    latest = trade.groupBy("partner").agg(F.max("year").alias("year"))
    traded = trade.join(latest, ["partner", "year"]).join(headings, "partner")

    # The subheadings of the codes traded, each with every prefix a list entry could have.
    codes = traded.select("heading", "hs6").distinct()
    subs = subheadings.withColumn("hs6", F.substring("sub8", 1, 6)).join(codes, "hs6")
    prefixes = subs.withColumn("hts_prefix", F.explode(F.array(
        F.lit(""), F.substring("sub8", 1, 2), F.substring("sub8", 1, 4), F.substring("sub8", 1, 6), F.col("sub8"))))
    entries = lists.select("heading", "hts_prefix",
                           (F.col("condition_text") == "").cast("int").alias("unconditional"),
                           (F.col("condition_text") != "").cast("int").alias("conditional"))
    marked = (prefixes.join(entries, ["heading", "hts_prefix"], "left")
              .groupBy("heading", "hs6", "sub8")
              .agg(F.coalesce(F.max("unconditional"), F.lit(0)).alias("listed"),
                   F.coalesce(F.max("conditional"), F.lit(0)).alias("conditional")))
    per_code = marked.groupBy("heading", "hs6").agg(
        F.avg("listed").alias("listed_share"),
        F.avg(F.when(F.col("listed") == 1, 0).otherwise(F.col("conditional"))).alias("conditional_share"))

    shares = (traded.join(per_code, ["heading", "hs6"], "left")
              .fillna(0.0, ["listed_share", "conditional_share"])
              .withColumn("chapter", F.substring("hs6", 1, 2)))
    grouped = shares.join(F.broadcast(groups),
                          (shares.chapter >= groups.first_chapter) & (shares.chapter <= groups.last_chapter))
    totals = grouped.groupBy("partner", "year", "heading", "product_group", "first_chapter").agg(
        F.sum("value_usd").alias("imports_usd"),
        F.sum(F.col("value_usd") * F.col("listed_share")).alias("listed_usd"),
        F.sum(F.col("value_usd") * F.col("conditional_share")).alias("conditional_usd"))
    covered = 1 - F.col("listed_usd") / F.col("imports_usd")
    return (totals.where(F.col("imports_usd") > 0)
            .withColumn("covered_share", covered)
            .withColumn("covered_share_if_conditions_met",
                        F.greatest(F.lit(0.0), covered - F.col("conditional_usd") / F.col("imports_usd")))
            .orderBy("partner", "first_chapter")
            .select(*FIELDS))


TRADE_SCHEMA = ("partner string, year int, hs6 string, value_usd double, net_wgt_kg double, qty double, "
                "qty_unit_code int")


def read_trade(spark, folder=TRADE):
    """Every partner file of `folder` as one DataFrame of TRADE_SCHEMA (trade_refresh.FIELDS): the value, the
    net weight in kg and the quantity in Comtrade's unit; a blank weight or quantity is NULL."""
    files = sorted(str(p) for p in Path(folder).glob("*.csv"))
    return spark.read.csv(files, header=True, schema=TRADE_SCHEMA)


def inputs(spark, store, folder=TRADE):
    """(trade, headings, lists, subheadings, groups) DataFrames from the stored files and the tariff book.

    Each partner is measured against its country-wide heading (analysis.default_heading); a partner with
    none is left out, since no duty reaches it."""
    from .. import analysis

    trade = read_trade(spark, folder).select("partner", "year", "hs6", "value_usd")
    partners = [p.stem for p in Path(folder).glob("*.csv")]
    found = {iso3: analysis.default_heading(store, iso3) for iso3 in partners}
    headings = spark.createDataFrame([(iso3, h["htsno"]) for iso3, h in sorted(found.items()) if h],
                                     "partner string, heading string")
    lists = spark.createDataFrame(store.book.lifted_lists(), "heading string, hts_prefix string, condition_text string")
    subheadings = spark.createDataFrame([(code,) for code in store.book.subheadings()], "sub8 string")
    groups = spark.createDataFrame(store.book.wits_groups(),
                                   "first_chapter string, last_chapter string, product_group string")
    return trade, headings, lists, subheadings, groups


def write(rows, path=OUT):
    """Write collected Rows as one small CSV. The result is about 16 rows a partner, so it is collected to
    the driver and written in a fixed order instead of as Spark's folder of part files."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        out = csv.writer(handle, lineterminator="\n")
        out.writerow(FIELDS)
        for r in rows:
            out.writerow([r.partner, r.year, r.heading, r.product_group, "%.2f" % r.imports_usd,
                          "%.2f" % r.listed_usd, "%.2f" % r.conditional_usd, "%.9f" % r.covered_share,
                          "%.9f" % r.covered_share_if_conditions_met])


def main():
    """Both jobs in one Spark session: the covered shares, and the ordinary US rate by group
    (tariffatlas/spark/ordinary_rates.py) from the same trade."""
    from ..store import Store
    from . import ordinary_rates
    store, spark = Store(), session()
    try:
        found = inputs(spark, store)
        rows = covered_shares(*found).collect()
        averages, listed = ordinary_rates.ordinary_rates(*ordinary_rates.inputs(spark, store, found[0]))
        averages, listed = averages.collect(), listed.collect()
    finally:
        spark.stop()
    write(rows)
    print("%d rows for %d partners written to %s" % (len(rows), len({r.partner for r in rows}), OUT))
    ordinary_rates.write(averages, listed)
    print("%d rows of ordinary rates written to %s, and %d subheadings without an ad valorem rate to %s" % (
        len(averages), ordinary_rates.RATES_OUT, len(listed), ordinary_rates.OTHER_OUT))


if __name__ == "__main__":
    main()
