"""Covered share of every partner's US imports by WITS product group, as a PySpark job in local mode.

    python -m tariffatlas.spark.covered_shares [--base DIR]    writes DIR/comtrade/covered_shares.csv (DIR: data/)
    python -m tariffatlas.spark                                 this job, then the others of JOBS; the last,
                                                                covered_shares_hts10, rewrites Canada's and
                                                                Mexico's rows from Census's 10-digit lines
                                                                in every chapter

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

Each row is marked by its basis: 'even split' here; covered_shares_hts10.py rewrites the rows of the partners whose
10-digit lines Census gives by month (Canada and Mexico, in every chapter) with basis '10-digit lines' where some
codes of the group were measured line by line, lines_usd being their dollars.

Spark runs inside this process with `local[*]` (no cluster, no account). It needs Java 17 or 21.
"""
import csv
import os
import sys
from pathlib import Path

from ..paths import DATA
from . import arguments, comtrade_folder, partner_files

TRADE = DATA / "comtrade" / "partners"
OUT = DATA / "comtrade" / "covered_shares.csv"
FIELDS = ("partner", "year", "heading", "product_group", "imports_usd", "listed_usd", "conditional_usd",
          "covered_share", "covered_share_if_conditions_met", "basis", "lines_usd")
# The basis of a code's shares, and of a group row: every code split evenly over its subheadings, or (for a group)
# some of its codes measured by Census's 10-digit lines (covered_shares_hts10.py), lines_usd of its dollars.
EVEN = "even split"
LINES = "10-digit lines"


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


def marked_entries(lists):
    """The list entries by heading, each marked unconditional (1, 0) or conditional (0, 1)."""
    from pyspark.sql import functions as F
    return lists.select("heading", "hts_prefix",
                        (F.col("condition_text") == "").cast("int").alias("unconditional"),
                        (F.col("condition_text") != "").cast("int").alias("conditional"))


def mark(units, lists, sub8, keys, line=None):
    """`units` (with the columns `keys` and the 8-digit subheading in column `sub8`) with `listed` and `conditional`
    (1 or 0) under the heading of each row: an entry lifting it is '' or the first 2, 4, 6 or 8 digits of the
    subheading, or, given the column `line` of a 10-digit number, that number. The prefixes are written out and
    joined on equality (an ordinary hash join)."""
    from pyspark.sql import functions as F
    candidates = [F.lit(""), F.substring(sub8, 1, 2), F.substring(sub8, 1, 4), F.substring(sub8, 1, 6), F.col(sub8)]
    if line is not None:
        candidates.append(F.col(line))
    prefixes = units.withColumn("hts_prefix", F.explode(F.array(*candidates)))
    return (prefixes.join(marked_entries(lists), ["heading", "hts_prefix"], "left")
            .groupBy(*keys)
            .agg(F.coalesce(F.max("unconditional"), F.lit(0)).alias("listed"),
                 F.coalesce(F.max("conditional"), F.lit(0)).alias("conditional")))


def even_shares(codes, lists, subheadings):
    """heading, hs6, subheadings, listed_subheadings, listed_share, conditional_share: each code's trade split
    evenly over its 8-digit subheadings (`codes` is heading, hs6). A code with no subheading has no row."""
    from pyspark.sql import functions as F
    subs = subheadings.withColumn("hs6", F.substring("sub8", 1, 6)).join(codes, "hs6")
    marked = mark(subs, lists, "sub8", ["heading", "hs6", "sub8"])
    return marked.groupBy("heading", "hs6").agg(
        F.count("sub8").alias("subheadings"),
        F.sum("listed").alias("listed_subheadings"),
        F.avg("listed").alias("listed_share"),
        F.avg(F.when(F.col("listed") == 1, 0).otherwise(F.col("conditional"))).alias("conditional_share"))


def group_totals(shares, groups):
    """FIELDS by partner and product group from `shares`: partner, year, heading, hs6, value_usd, listed_share and
    conditional_share, one row per code."""
    from pyspark.sql import functions as F
    shares = shares.withColumn("chapter", F.substring("hs6", 1, 2))
    grouped = shares.join(F.broadcast(groups),
                          (shares.chapter >= groups.first_chapter) & (shares.chapter <= groups.last_chapter))
    totals = grouped.groupBy("partner", "year", "heading", "product_group", "first_chapter").agg(
        F.sum("value_usd").alias("imports_usd"),
        F.sum(F.col("value_usd") * F.col("listed_share")).alias("listed_usd"),
        F.sum(F.col("value_usd") * F.col("conditional_share")).alias("conditional_usd"),
        F.sum(F.when(F.col("basis") == LINES, F.col("value_usd")).otherwise(0.0)).alias("lines_usd"))
    covered = 1 - F.col("listed_usd") / F.col("imports_usd")
    return (totals.where(F.col("imports_usd") > 0)
            .withColumn("covered_share", covered)
            .withColumn("covered_share_if_conditions_met",
                        F.greatest(F.lit(0.0), covered - F.col("conditional_usd") / F.col("imports_usd")))
            .withColumn("basis", F.when(F.col("lines_usd") > 0, F.lit(LINES)).otherwise(F.lit(EVEN)))
            .orderBy("partner", "first_chapter")
            .select(*FIELDS))


def latest_trade(trade, headings):
    """Each partner's trade of its latest year, with the heading it is measured against."""
    from pyspark.sql import functions as F
    latest = trade.groupBy("partner").agg(F.max("year").alias("year"))
    return trade.join(latest, ["partner", "year"]).join(headings, "partner")


def covered_shares(trade, headings, lists, subheadings, groups):
    """DataFrame with FIELDS, one row per partner and product group with trade, every code split evenly (basis
    'even split'; covered_shares_hts10 rewrites the rows of the partners Census has 10-digit lines for).

    trade        partner, year, hs6, value_usd    (only each partner's latest year is used)
    headings     partner, heading                 (the country-wide heading whose reach is measured)
    lists        heading, hts_prefix, condition_text   (entries down to 8 digits, by the heading they lift)
    subheadings  sub8
    groups       first_chapter, last_chapter, product_group
    """
    from pyspark.sql import functions as F
    traded = latest_trade(trade, headings)
    per_code = even_shares(traded.select("heading", "hs6").distinct(), lists, subheadings)
    shares = (traded.join(per_code.select("heading", "hs6", "listed_share", "conditional_share"),
                          ["heading", "hs6"], "left")
              .fillna(0.0, ["listed_share", "conditional_share"])
              .withColumn("basis", F.lit(EVEN)))
    return group_totals(shares, groups)


TRADE_SCHEMA = ("partner string, year int, hs6 string, value_usd double, net_wgt_kg double, qty double, "
                "qty_unit_code int")


def read_trade(spark, folder=TRADE, partners=None):
    """Every partner file of `folder` (or those of `partners`) as one DataFrame of TRADE_SCHEMA
    (trade_refresh.FIELDS): the value, the net weight in kg and the quantity in Comtrade's unit; a blank weight or
    quantity is NULL."""
    files = [str(p) for p in partner_files(folder, partners)]
    return spark.read.csv(files, header=True, schema=TRADE_SCHEMA)


def inputs(spark, store, folder=TRADE, partners=None):
    """(trade, headings, lists, subheadings, groups) DataFrames from the stored files and the tariff book.

    Each partner is measured against its country-wide heading (analysis.default_heading); a partner with
    none is left out, since no duty reaches it."""
    from .. import analysis

    trade = read_trade(spark, folder, partners).select("partner", "year", "hs6", "value_usd")
    found = {p.stem: analysis.default_heading(store, p.stem) for p in partner_files(folder, partners)}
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
                          "%.9f" % r.covered_share_if_conditions_met, r.basis, "%.2f" % r.lines_usd])


def run(spark, store, base, partners=None):
    """The job over the partner files under `base` (or those of `partners`), writing
    base/comtrade/covered_shares.csv."""
    path = comtrade_folder(base) / "covered_shares.csv"
    rows = covered_shares(*inputs(spark, store, comtrade_folder(base) / "partners", partners)).collect()
    write(rows, path)
    return "%d rows for %d partners written to %s" % (len(rows), len({r.partner for r in rows}), path)


def main(argv=()):
    from ..store import Store
    (base, partners), store, spark = arguments(argv), Store(), session()
    try:
        print(run(spark, store, base, partners))
    finally:
        spark.stop()


if __name__ == "__main__":
    main(sys.argv[1:])
