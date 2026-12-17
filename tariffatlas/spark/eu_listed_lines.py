"""The EU's notified lists matched to its members' imports from the US line by line: a PySpark job.

    python -m tariffatlas.spark.eu_listed_lines [--base DIR] [--partners DEU,FRA]
        reads DIR/eurostat/imports_from_us_cn8.csv and DIR/wto/notice_lines.csv; writes
        DIR/eurostat/listed_codes.csv and DIR/eurostat/listed_groups.csv

The EU's notices against US goods list 8-digit lines of the Combined Nomenclature (CN). US exports are known by
6-digit HS code, so the dbt mart partner_measures_on_us used to count a whole code as listed when one of its lines
was: an upper bound. Eurostat's Comext gives each member's imports from the US by CN line
(DIR/eurostat/imports_from_us_cn8.csv, sources/eurostat.py), which shows how much of each code the listed lines
hold. For every notice of a member whose places have CN lines, and every such place:

- A line is listed when the notice prints its 8-digit code.
- A code is listed at 6 digits when one of its lines is printed, whether or not that line had trade.
- codes (listed_codes.csv), for each code listed at 6 digits that the place imported under:
      lines, listed_lines        the code's CN lines with trade, and those of them the notice prints
      imports_eur, listed_eur    their euros
      rated_eur                  the euros of duty the notice's rates put on the listed lines (rate x euros / 100);
                                 unrated_lines counts the listed lines with no rate (G/L/1574 names none)
      listed_share               listed_eur / imports_eur: the part of the code the list really reaches
- groups (listed_groups.csv), for each WITS product group and 'All Products' over every code the place imported
  under (the listed codes and the others):
      imports_eur                every line's euros
      upper_eur, upper_share     the euros of the codes listed at 6 digits, whole: the 6-digit match
      listed_eur, listed_share   the euros of the listed lines alone: the exact share

      upper share  = euros of every code with a listed line / euros of all codes
      exact share  = euros of the listed lines              / euros of all codes

The mart partner_measures_on_us sets each code's listed_share on its US exports in dollars (UN Comtrade) the same
way, and tests/test_eu_listed_lines.py holds the two together within a cent.
"""
import csv
import sys
from pathlib import Path

from ..sources import wto
from . import arguments

LINE_SCHEMA = "partner string, year int, cn8 string, hs6 string, value_eur double"
NOTICE_SCHEMA = ("symbol string, member string, annex string, code string, line string, hs6 string, "
                 "extra_rate double")
CODE_FIELDS = ("symbol", "member", "partner", "year", "product_group", "hs6", "lines", "listed_lines",
               "unrated_lines", "imports_eur", "listed_eur", "rated_eur", "listed_share")
GROUP_FIELDS = ("symbol", "member", "partner", "year", "product_group", "codes", "codes_listed", "imports_eur",
                "upper_eur", "listed_eur", "upper_share", "listed_share")
ALL = "All Products"


def places(spark):
    """member, partner: the places each member's notices tax (wto.MEMBERS)."""
    return spark.createDataFrame([(m, iso3) for m, found in wto.MEMBERS.items() for iso3 in found],
                                 "member string, partner string")


def listed_lines(lines, notices, places, groups):
    """(codes, groups) DataFrames with CODE_FIELDS and GROUP_FIELDS.

    lines    the CN lines (LINE_SCHEMA), one place or many
    notices  the notices' product lines (NOTICE_SCHEMA)
    places   member, partner
    groups   first_chapter, last_chapter, product_group
    """
    from pyspark.sql import functions as F
    # Each printed line once per notice, with its rate (null where the notice names none; a code printed in two
    # annexes of one notice takes the higher rate, as wto_one_rate_per_code holds there is one).
    printed = (notices.groupBy("symbol", "member", F.col("code").alias("cn8"))
               .agg(F.max("extra_rate").alias("extra_rate")).withColumn("printed", F.lit(True)))
    codes6 = notices.select("symbol", "hs6").distinct().withColumn("on_list", F.lit(True))
    taxed = (lines.where(F.col("value_eur") > 0).join(F.broadcast(places), "partner")
             .join(F.broadcast(notices.select("symbol", "member").distinct()), "member"))
    marked = (taxed.join(printed, ["symbol", "member", "cn8"], "left")
              .withColumn("printed", F.coalesce(F.col("printed"), F.lit(False)))
              .join(codes6, ["symbol", "hs6"], "left")
              .withColumn("on_list", F.coalesce(F.col("on_list"), F.lit(False)))
              .withColumn("chapter", F.substring("hs6", 1, 2)))
    grouped = marked.join(F.broadcast(groups), (F.col("chapter") >= F.col("first_chapter"))
                          & (F.col("chapter") <= F.col("last_chapter")))
    by_code = grouped.groupBy("symbol", "member", "partner", "year", "product_group", "hs6").agg(
        F.first("on_list").alias("on_list"),
        F.count("cn8").alias("lines"),
        F.sum(F.col("printed").cast("int")).alias("listed_lines"),
        F.sum((F.col("printed") & F.col("extra_rate").isNull()).cast("int")).alias("unrated_lines"),
        F.sum("value_eur").alias("imports_eur"),
        F.sum(F.when(F.col("printed"), F.col("value_eur")).otherwise(0.0)).alias("listed_eur"),
        F.sum(F.when(F.col("printed"), F.col("value_eur") * F.coalesce(F.col("extra_rate"), F.lit(0.0)) / 100)
              .otherwise(0.0)).alias("rated_eur"))
    codes = (by_code.where("on_list").withColumn("listed_share", F.col("listed_eur") / F.col("imports_eur"))
             .select(*CODE_FIELDS).orderBy("symbol", "partner", "hs6"))

    def totals(frame):
        return frame.agg(
            F.count("hs6").alias("codes"),
            F.sum(F.col("on_list").cast("int")).alias("codes_listed"),
            F.sum("imports_eur").alias("imports_eur"),
            F.sum(F.when(F.col("on_list"), F.col("imports_eur")).otherwise(0.0)).alias("upper_eur"),
            F.sum("listed_eur").alias("listed_eur"))
    per_group = totals(by_code.groupBy("symbol", "member", "partner", "year", "product_group"))
    whole = totals(by_code.groupBy("symbol", "member", "partner", "year")).withColumn("product_group", F.lit(ALL))
    out = (per_group.unionByName(whole)
           .withColumn("upper_share", F.col("upper_eur") / F.col("imports_eur"))
           .withColumn("listed_share", F.col("listed_eur") / F.col("imports_eur"))
           .select(*GROUP_FIELDS).orderBy("symbol", "partner", "product_group"))
    return codes, out


def inputs(spark, store, base, partners=None):
    """(lines, notices, places, groups) from the files under `base` and the tariff book; None when either file is
    missing."""
    folder = Path(base)
    lines_file, notices_file = folder / "eurostat" / "imports_from_us_cn8.csv", folder / "wto" / "notice_lines.csv"
    if not lines_file.exists() or not notices_file.exists():
        return None
    lines = spark.read.csv(str(lines_file), header=True, schema=LINE_SCHEMA)
    if partners:
        lines = lines.where(lines.partner.isin(*partners))
    notices = spark.read.csv(str(notices_file), header=True, schema=NOTICE_SCHEMA)
    groups = spark.createDataFrame(store.book.wits_groups(),
                                   "first_chapter string, last_chapter string, product_group string")
    return lines, notices, places(spark), groups


def share(x):
    return "%.9f" % x if x is not None else ""


def write(rows, fields, path, money):
    """One small CSV in a fixed order; euros to the euro (Eurostat gives whole euros), shares to 9 places."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        out = csv.writer(handle, lineterminator="\n")
        out.writerow(fields)
        for r in rows:
            out.writerow(["%.2f" % r[f] if f in money else share(r[f]) if f.endswith("share") else r[f]
                          for f in fields])


def run(spark, store, base, partners=None):
    """The job over the files under `base` (the places of `partners` only, when given)."""
    found = inputs(spark, store, base, partners)
    folder = Path(base) / "eurostat"
    if found is None:
        return "no CN lines or notice lines under %s: nothing written" % base
    codes, groups = listed_lines(*found)
    code_rows, group_rows = codes.collect(), groups.collect()
    write(code_rows, CODE_FIELDS, folder / "listed_codes.csv", ("imports_eur", "listed_eur", "rated_eur"))
    write(group_rows, GROUP_FIELDS, folder / "listed_groups.csv", ("imports_eur", "upper_eur", "listed_eur"))
    whole = [r for r in group_rows if r.product_group == ALL]
    upper = sum(r.upper_eur for r in whole)
    exact = sum(r.listed_eur for r in whole)
    return "%d listed codes and %d group rows of %d places written to %s; listed EUR %.0f exact, %.0f by 6-digit " \
           "code" % (len(code_rows), len(group_rows), len({r.partner for r in group_rows}), folder, exact, upper)


def main(argv=()):
    from ..store import Store
    from .covered_shares import session
    (base, partners), store, spark = arguments(argv), Store(), session("eu_listed_lines")
    try:
        print(run(spark, store, base, partners))
    finally:
        spark.stop()


if __name__ == "__main__":
    main(sys.argv[1:])
