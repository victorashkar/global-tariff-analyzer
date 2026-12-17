"""Bound rates by the 16 WITS product groups, simple and trade-weighted, from the bound rate of every tariff line.

    python -m tariffatlas.spark.bound_rates [--base DIR] [--partners DEU,JPN]
        reads DIR/wto/bound_lines.csv, DIR/wto/bound_places.csv, DIR/wto/us_exports_hs6.csv and
        DIR/wto/us_exports_bound_hs6.csv; writes DIR/wto/bound_groups.csv

The lines are those of the WTO's Consolidated Tariff Schedules (sources/cts.py, tariffatlas/bound_refresh.py), each
with its final bound duty read as ad valorem (a rate), non ad valorem (a duty per unit, compound or mixed) or
unbound. Each Schedule applies to the places of bound_places.csv (the EU's to its 27 members). The weights are what
the place buys from the US: US exports to it by 6-digit HS code (UN Comtrade, FOB), the trade a retaliation would
fall on.

For every place and WITS product group (by the chapter of the line), and for 'All Products':

    lines, ad_valorem_lines, non_ad_valorem_lines, unbound_lines     the Schedule's lines, by how they are bound
    bound_simple      the mean bound rate of the ad valorem lines: each line counts once
    exports_usd       US exports to the place under every code of the group
    matched_usd       the part under codes the Schedule prints (a code it does not print is unbound, or printed in
                      another edition of the HS than the trade; either way it has no line to weight)
    weighted_usd      the dollars on ad valorem lines: each code's dollars shared evenly among its lines
    unbound_usd, non_ad_valorem_usd   the dollars on the other lines, kept out of the trade-weighted average
    bound_weighted    sum(line dollars x line rate) / weighted_usd: each line counts by what the place buys under it

So in a group of four lines with rates 10, 20 and 30 and one unbound line, one line to a code, bought for $100,
$300, $600 and $1,000: bound_simple = (10 + 20 + 30) / 3 = 20; bound_weighted = (100 x 10 + 300 x 20 + 600 x 30) /
(100 + 300 + 600) = 25; the $1,000 on the unbound line is unbound_usd. The dbt mart bound_rates_by_group computes
the same from the same files and adds the WITS applied averages and the overhang; a dbt test holds the two to 0.01.
"""
import csv
import sys
from pathlib import Path

from . import arguments

LINE_SCHEMA = ("schedule string, part string, line string, hs6 string, description string, bound_text string, "
               "kind string, bound_rate double")
PLACE_SCHEMA = "schedule string, place string"
EXPORT_SCHEMA = "partner string, year int, hs6 string, value_usd double"
FIELDS = ("place", "schedule", "year", "product_group", "lines", "ad_valorem_lines", "non_ad_valorem_lines",
          "unbound_lines", "bound_simple", "exports_usd", "matched_usd", "weighted_usd", "unbound_usd",
          "non_ad_valorem_usd", "bound_weighted")
MONEY = ("exports_usd", "matched_usd", "weighted_usd", "unbound_usd", "non_ad_valorem_usd")
RATES = ("bound_simple", "bound_weighted")
ALL = "All Products"
EXPORT_FILES = ("us_exports_hs6.csv", "us_exports_bound_hs6.csv")


def bound_groups(lines, places, exports, groups):
    """A DataFrame with FIELDS, one row per place and product group (and 'All Products').

    lines    the Schedules' tariff lines (LINE_SCHEMA)
    places   schedule, place
    exports  partner, year, hs6, value_usd: what each place buys from the US by code
    groups   first_chapter, last_chapter, product_group
    """
    from pyspark.sql import functions as F
    lines = lines.dropDuplicates(["schedule", "line"])
    per_code = lines.groupBy("schedule", "hs6").agg(F.count("line").alias("code_lines"))
    bought = (exports.where(F.col("value_usd") > 0)
              .withColumnRenamed("partner", "place")
              .join(F.broadcast(places), "place"))
    placed = (lines.join(F.broadcast(places), "schedule")
              .join(per_code, ["schedule", "hs6"])
              .join(bought.select("place", "hs6", "year", "value_usd"), ["place", "hs6"], "left")
              .withColumn("line_usd", F.coalesce(F.col("value_usd") / F.col("code_lines"), F.lit(0.0)))
              .withColumn("chapter", F.substring("line", 1, 2)))
    by_group = F.broadcast(groups)
    in_group = (F.col("chapter") >= F.col("first_chapter")) & (F.col("chapter") <= F.col("last_chapter"))
    grouped = placed.join(by_group, in_group)
    is_av = F.col("kind") == "ad valorem"

    def line_totals(frame):
        return frame.agg(
            F.count("line").alias("lines"),
            F.sum(is_av.cast("int")).alias("ad_valorem_lines"),
            F.sum((F.col("kind") == "non ad valorem").cast("int")).alias("non_ad_valorem_lines"),
            F.sum((F.col("kind") == "unbound").cast("int")).alias("unbound_lines"),
            F.avg(F.when(is_av, F.col("bound_rate"))).alias("bound_simple"),
            F.sum("line_usd").alias("matched_usd"),
            F.sum(F.when(is_av, F.col("line_usd")).otherwise(0.0)).alias("weighted_usd"),
            F.sum(F.when(F.col("kind") == "unbound", F.col("line_usd")).otherwise(0.0)).alias("unbound_usd"),
            F.sum(F.when(F.col("kind") == "non ad valorem", F.col("line_usd")).otherwise(0.0))
            .alias("non_ad_valorem_usd"),
            F.sum(F.when(is_av, F.col("line_usd") * F.col("bound_rate")).otherwise(0.0)).alias("rated_usd"))

    keys = ["place", "schedule"]
    by_lines = (line_totals(grouped.groupBy(*keys, "product_group"))
                .unionByName(line_totals(grouped.groupBy(*keys)).withColumn("product_group", F.lit(ALL))))
    trade = (bought.withColumn("chapter", F.substring("hs6", 1, 2)).join(by_group, in_group))
    by_trade = (trade.groupBy(*keys, "year", "product_group").agg(F.sum("value_usd").alias("exports_usd"))
                .unionByName(trade.groupBy(*keys, "year").agg(F.sum("value_usd").alias("exports_usd"))
                             .withColumn("product_group", F.lit(ALL))))
    years = bought.groupBy("place").agg(F.max("year").alias("trade_year"))
    out = (by_lines.join(by_trade.drop("year"), keys + ["product_group"], "left")
           .join(years, "place", "left")
           .withColumn("year", F.col("trade_year"))
           .withColumn("exports_usd", F.coalesce(F.col("exports_usd"), F.lit(0.0)))
           .withColumn("bound_weighted", F.when(F.col("weighted_usd") > 0,
                                                F.col("rated_usd") / F.col("weighted_usd"))))
    return out.select(*FIELDS).orderBy("place", "product_group")


def inputs(spark, store, base, partners=None):
    """(lines, places, exports, groups) from the files under `base`; None when the lines or places are missing."""
    folder = Path(base) / "wto"
    if not (folder / "bound_lines.csv").exists() or not (folder / "bound_places.csv").exists():
        return None
    # The descriptions hold commas and doubled quotes ("..."), and Spark's reader escapes with a backslash unless told
    # otherwise: read them the way csv.writer wrote them, or a quote shifts a line's kind into another column.
    lines = spark.read.csv(str(folder / "bound_lines.csv"), header=True, schema=LINE_SCHEMA, escape='"',
                           multiLine=True)
    places = spark.read.csv(str(folder / "bound_places.csv"), header=True, schema=PLACE_SCHEMA)
    if partners:
        places = places.where(places.place.isin(*partners))
    files = [str(folder / name) for name in EXPORT_FILES if (folder / name).exists()]
    exports = spark.read.csv(files, header=True, schema=EXPORT_SCHEMA)
    groups = spark.createDataFrame(store.book.wits_groups(),
                                   "first_chapter string, last_chapter string, product_group string")
    return lines, places, exports, groups


def write(rows, path):
    """One small CSV in a fixed order: dollars to the cent, rates to 6 places, blank where there is none."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        out = csv.writer(handle, lineterminator="\n")
        out.writerow(FIELDS)
        for r in rows:
            out.writerow(["%.2f" % r[f] if f in MONEY else ("" if r[f] is None else "%.6f" % r[f]) if f in RATES
                          else ("" if r[f] is None else r[f]) for f in FIELDS])


def run(spark, store, base, partners=None):
    """The job over the files under `base` (the places of `partners` only, when given)."""
    found = inputs(spark, store, base, partners)
    if found is None:
        return "no bound lines under %s: nothing written" % base
    rows = bound_groups(*found).collect()
    path = Path(base) / "wto" / "bound_groups.csv"
    write(rows, path)
    whole = [r for r in rows if r.product_group == ALL]
    return "%d group rows of %d places written to %s; %d lines, %d unbound, %d not ad valorem" % (
        len(rows), len(whole), path, sum(r.lines for r in whole), sum(r.unbound_lines for r in whole),
        sum(r.non_ad_valorem_lines for r in whole))


def main(argv=()):
    from ..store import Store
    from .covered_shares import session
    (base, partners), store, spark = arguments(argv), Store(), session("bound_rates")
    try:
        print(run(spark, store, base, partners))
    finally:
        spark.stop()


if __name__ == "__main__":
    main(sys.argv[1:])
