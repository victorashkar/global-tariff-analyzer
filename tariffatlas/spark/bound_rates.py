"""Bound rates by the 16 WITS product groups, simple and trade-weighted, from the bound rate of every tariff line.

    python -m tariffatlas.spark.bound_rates [--base DIR] [--partners DEU,JPN]
        reads DIR/wto/bound_lines.csv, DIR/wto/bound_places.csv, DIR/wto/bound_editions.csv, DIR/wto/us_exports_hs6.csv,
        DIR/wto/us_exports_bound_hs6.csv, DIR/hs/hs6_codes.csv and the dbt seed warehouse/seeds/hs_correlations.csv;
        writes DIR/wto/bound_groups.csv

The lines are those of the WTO's Consolidated Tariff Schedules (sources/cts.py, tariffatlas/bound_refresh.py), each
with its final bound duty read as ad valorem (a rate), non ad valorem (a duty per unit, compound or mixed) or
unbound. Each Schedule applies to the places of bound_places.csv (the EU's to its 27 members). The weights are what
the place buys from the US: US exports to it by 6-digit HS code (UN Comtrade, FOB), the trade a retaliation would
fall on.

For every place and WITS product group (by the chapter of the line), and for 'All Products':

    lines, ad_valorem_lines, non_ad_valorem_lines, unbound_lines     the Schedule's lines, by how they are bound
    bound_simple      the mean bound rate of the ad valorem lines: each line counts once
    exports_usd       US exports to the place under every code of the group
    matched_usd       the part put on a line of the Schedule: under a code it prints (direct_usd), or under a code it
                      does not print, through the correlation of its HS edition to HS2022 (correlated_usd); the rest
                      is unmatched_usd. The Schedules are printed in HS2002, HS2007 or HS2012 and US exports are
                      HS2022: `chains` walks every code of an older edition through the WCO's correlation tables to
                      the HS2022 codes it ends on. A code from one printed code (renumbered, or split) takes that
                      code's lines; a code several printed codes merged into is one line at the highest of their
                      bounds (merged_usd counts its dollars where the bounds differ)
    weighted_usd      the dollars on ad valorem lines: each code's dollars shared evenly among its lines
    unbound_usd, non_ad_valorem_usd   the dollars on the other lines, kept out of the trade-weighted average
    bound_weighted    sum(line dollars x line rate) / weighted_usd: each line counts by what the place buys under it
    bound_weighted_direct   the same over the directly matched dollars alone (the figure before the correlation)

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
EDITION_SCHEMA = "schedule string, hs_edition string, quote string, url string"
CODE_SCHEMA = "edition string, hs6 string"
CORRELATION_SCHEMA = "from_edition string, to_edition string, from_hs6 string, to_hs6 string"
FIELDS = ("place", "schedule", "year", "product_group", "lines", "ad_valorem_lines", "non_ad_valorem_lines",
          "unbound_lines", "bound_simple", "exports_usd", "matched_usd", "weighted_usd", "unbound_usd",
          "non_ad_valorem_usd", "bound_weighted", "direct_usd", "correlated_usd", "unmatched_usd", "merged_usd",
          "bound_weighted_direct")
MONEY = ("exports_usd", "matched_usd", "weighted_usd", "unbound_usd", "non_ad_valorem_usd", "direct_usd",
         "correlated_usd", "unmatched_usd", "merged_usd")
RATES = ("bound_simple", "bound_weighted", "bound_weighted_direct")
ALL = "All Products"
LATEST = "HS2022"
EXPORT_FILES = ("us_exports_hs6.csv", "us_exports_bound_hs6.csv")


def chains(correlations, codes):
    """A DataFrame (edition, hs6, hs2022): every code of an edition before HS2022 walked to the HS2022 codes it ends
    on. A step: an old code the table names goes to every new code printed for it; one it does not name keeps its
    number if the next edition has it. The dbt model stg_hs_chains and tariffatlas/sql/bound_chain_walk.sql walk alike.

    correlations  from_edition, to_edition, from_hs6, to_hs6 (the dbt seed hs_correlations)
    codes         edition, hs6: every code of each edition (data/hs/hs6_codes.csv)
    """
    from pyspark.sql import functions as F
    pairs = correlations.select("from_edition", "to_edition", "from_hs6", "to_hs6")
    tables = pairs.select("from_edition", "to_edition").distinct()
    named = pairs.select("from_edition", F.col("from_hs6").alias("hs6")).distinct()
    later = codes.select(F.col("edition").alias("to_edition"), "hs6")
    kept = (codes.join(F.broadcast(tables), codes.edition == tables.from_edition)
            .join(later, ["to_edition", "hs6"])
            .join(named, ["from_edition", "hs6"], "left_anti")
            .select("from_edition", "to_edition", F.col("hs6").alias("from_hs6"), F.col("hs6").alias("to_hs6")))
    steps = pairs.unionByName(kept).distinct()
    todo = (codes.where(F.col("edition") != LATEST)
            .select(F.col("edition").alias("start_edition"), F.col("hs6").alias("start_hs6"), "edition", "hs6"))
    done = None
    for _ in range(tables.count()):
        todo = (todo.join(steps, (todo.edition == steps.from_edition) & (todo.hs6 == steps.from_hs6))
                .select("start_edition", "start_hs6", F.col("to_edition").alias("edition"),
                        F.col("to_hs6").alias("hs6")).distinct())
        ended = todo.where(F.col("edition") == LATEST)
        done = ended if done is None else done.unionByName(ended)
        todo = todo.where(F.col("edition") != LATEST)
    return (done.select(F.col("start_edition").alias("edition"), F.col("start_hs6").alias("hs6"),
                        F.col("hs6").alias("hs2022")).distinct())


def trade_lines(lines, places, exports, editions=None, chained=None):
    """A DataFrame of what each place buys from the US by HS2022 code put on the bound lines it falls under, as
    the dbt model int_bound_trade_lines: place, hs6, matched ('direct', 'correlation' or 'none'), sources, line (none
    for a merged code or an unmatched one), kind, bound_rate, bound_low, differ, value_usd, line_usd. Without
    `editions` and `chained` nothing is correlated."""
    from pyspark.sql import functions as F
    placed = (lines.dropDuplicates(["schedule", "line"]).join(F.broadcast(places), "schedule")
              .select("place", "schedule", "line", "hs6", "kind", "bound_rate"))
    printed = placed.groupBy("place", "hs6").agg(F.count("line").alias("lines"))
    bought = (exports.where(F.col("value_usd") > 0).withColumnRenamed("partner", "place")
              .join(F.broadcast(places), "place")
              .join(printed.select("place", "hs6", F.lit(True).alias("is_printed")), ["place", "hs6"], "left")
              .withColumn("is_printed", F.coalesce("is_printed", F.lit(False))))
    direct = (bought.where("is_printed").join(printed, ["place", "hs6"]).join(placed.drop("schedule"),
                                                                              ["place", "hs6"])
              .select("place", "hs6", F.lit("direct").alias("matched"), F.lit(1).alias("sources"), "line", "kind",
                      "bound_rate", F.col("bound_rate").alias("bound_low"), F.lit(0).alias("differ"), "value_usd",
                      (F.col("value_usd") / F.col("lines")).alias("line_usd")))
    out = direct
    unprinted = bought.where(~F.col("is_printed"))
    if editions is not None and chained is not None:
        old = printed.select("place", F.col("hs6").alias("old_hs6"), "lines")
        walked = chained.select(F.col("edition").alias("hs_edition"), F.col("hs6").alias("old_hs6"),
                                F.col("hs2022").alias("hs6"))
        sources = (unprinted.join(F.broadcast(editions.select("schedule", "hs_edition")), "schedule")
                   .join(walked, ["hs_edition", "hs6"])
                   .select("place", "hs6", "value_usd", "old_hs6")
                   .join(old, ["place", "old_hs6"]))
        counts = sources.groupBy("place", "hs6").agg(F.count("old_hs6").alias("sources"))
        sourced = sources.join(counts, ["place", "hs6"])
        old_lines = placed.select("place", F.col("hs6").alias("old_hs6"), "line", "kind", "bound_rate")
        single = (sourced.where(F.col("sources") == 1).join(old_lines, ["place", "old_hs6"])
                  .select("place", "hs6", F.lit("correlation").alias("matched"), "sources", "line", "kind",
                          "bound_rate",
                          F.col("bound_rate").alias("bound_low"), F.lit(0).alias("differ"), "value_usd",
                          (F.col("value_usd") / F.col("lines")).alias("line_usd")))
        per_unit = F.max((F.col("kind") != "ad valorem").cast("int"))
        merged = (sourced.where(F.col("sources") > 1).join(old_lines, ["place", "old_hs6"])
                  .groupBy("place", "hs6", "sources", "value_usd")
                  .agg(F.max((F.col("kind") == "unbound").cast("int")).alias("any_unbound"),
                       F.max((F.col("kind") == "non ad valorem").cast("int")).alias("any_per_unit"),
                       per_unit.alias("not_rated"), F.max("bound_rate").alias("high"), F.min("bound_rate").alias("low"))
                  .select("place", "hs6", F.lit("correlation").alias("matched"), "sources",
                          F.lit(None).cast("string").alias("line"),
                          F.when(F.col("any_unbound") == 1, "unbound")
                          .when(F.col("any_per_unit") == 1, "non ad valorem").otherwise("ad valorem").alias("kind"),
                          F.when(F.col("not_rated") == 0, F.col("high")).alias("bound_rate"),
                          F.when(F.col("not_rated") == 0, F.col("low")).alias("bound_low"),
                          F.when((F.col("not_rated") == 0) & (F.col("high") > F.col("low")), 1).otherwise(0)
                          .alias("differ"), "value_usd", F.col("value_usd").alias("line_usd")))
        out = out.unionByName(single).unionByName(merged)
        unprinted = unprinted.join(counts.select("place", "hs6"), ["place", "hs6"], "left_anti")
    none = unprinted.select("place", "hs6", F.lit("none").alias("matched"), F.lit(0).alias("sources"),
                           F.lit(None).cast("string").alias("line"), F.lit(None).cast("string").alias("kind"), F.lit(None).cast("double").alias("bound_rate"),
                           F.lit(None).cast("double").alias("bound_low"), F.lit(0).alias("differ"), "value_usd",
                           F.col("value_usd").alias("line_usd"))
    return out.unionByName(none)


def bound_groups(lines, places, exports, groups, editions=None, chained=None):
    """A DataFrame with FIELDS, one row per place and product group (and 'All Products').

    lines     the Schedules' tariff lines (LINE_SCHEMA)
    places    schedule, place
    exports   partner, year, hs6, value_usd: what each place buys from the US by code (HS2022)
    groups    first_chapter, last_chapter, product_group
    editions  schedule, hs_edition (data/wto/bound_editions.csv) and chained the walk of `chains`: with both, the codes
              a Schedule does not print find its lines through the correlation; without, they stay unmatched
    """
    from pyspark.sql import functions as F
    by_group = F.broadcast(groups)
    in_group = (F.col("chapter") >= F.col("first_chapter")) & (F.col("chapter") <= F.col("last_chapter"))
    placed = (lines.dropDuplicates(["schedule", "line"]).join(F.broadcast(places), "schedule")
              .withColumn("chapter", F.substring("line", 1, 2)).join(by_group, in_group))
    is_av = F.col("kind") == "ad valorem"

    def line_totals(frame):
        return frame.agg(
            F.count("line").alias("lines"),
            F.sum(is_av.cast("int")).alias("ad_valorem_lines"),
            F.sum((F.col("kind") == "non ad valorem").cast("int")).alias("non_ad_valorem_lines"),
            F.sum((F.col("kind") == "unbound").cast("int")).alias("unbound_lines"),
            F.avg(F.when(is_av, F.col("bound_rate"))).alias("bound_simple"))

    def dollar_totals(frame):
        matched = F.col("matched")
        usd = F.col("line_usd")
        return frame.agg(
            F.sum(F.when(matched != "none", usd).otherwise(0.0)).alias("matched_usd"),
            F.sum(F.when(matched == "direct", usd).otherwise(0.0)).alias("direct_usd"),
            F.sum(F.when(matched == "correlation", usd).otherwise(0.0)).alias("correlated_usd"),
            F.sum(F.when(matched == "none", usd).otherwise(0.0)).alias("unmatched_usd"),
            F.sum(F.when(F.col("differ") == 1, usd).otherwise(0.0)).alias("merged_usd"),
            F.sum(F.when(is_av, usd).otherwise(0.0)).alias("weighted_usd"),
            F.sum(F.when(F.col("kind") == "unbound", usd).otherwise(0.0)).alias("unbound_usd"),
            F.sum(F.when(F.col("kind") == "non ad valorem", usd).otherwise(0.0)).alias("non_ad_valorem_usd"),
            F.sum(F.when(is_av, usd * F.col("bound_rate")).otherwise(0.0)).alias("rated_usd"),
            F.sum(F.when(is_av & (matched == "direct"), usd).otherwise(0.0)).alias("weighted_direct_usd"),
            F.sum(F.when(is_av & (matched == "direct"), usd * F.col("bound_rate")).otherwise(0.0))
            .alias("rated_direct_usd"))

    keys = ["place", "schedule"]
    by_lines = (line_totals(placed.groupBy(*keys, "product_group"))
                .unionByName(line_totals(placed.groupBy(*keys)).withColumn("product_group", F.lit(ALL))))
    traded = (trade_lines(lines, places, exports, editions, chained)
              .withColumn("chapter", F.substring("hs6", 1, 2)).join(by_group, in_group))
    by_dollars = (dollar_totals(traded.groupBy("place", "product_group"))
                  .unionByName(dollar_totals(traded.groupBy("place")).withColumn("product_group", F.lit(ALL))))
    bought = exports.where(F.col("value_usd") > 0).withColumnRenamed("partner", "place").join(F.broadcast(places),
                                                                                             "place")
    trade = bought.withColumn("chapter", F.substring("hs6", 1, 2)).join(by_group, in_group)
    by_trade = (trade.groupBy(*keys, "product_group").agg(F.sum("value_usd").alias("exports_usd"))
                .unionByName(trade.groupBy(*keys).agg(F.sum("value_usd").alias("exports_usd"))
                             .withColumn("product_group", F.lit(ALL))))
    years = bought.groupBy("place").agg(F.max("year").alias("year"))
    zero = ("matched_usd", "direct_usd", "correlated_usd", "unmatched_usd", "merged_usd", "weighted_usd",
            "unbound_usd", "non_ad_valorem_usd", "rated_usd", "weighted_direct_usd", "rated_direct_usd")
    out = (by_lines.join(by_trade, keys + ["product_group"], "left")
           .join(by_dollars, ["place", "product_group"], "left")
           .join(years, "place", "left")
           .fillna(0.0, subset=["exports_usd", *zero])
           .withColumn("bound_weighted", F.when(F.col("weighted_usd") > 0,
                                                F.col("rated_usd") / F.col("weighted_usd")))
           .withColumn("bound_weighted_direct", F.when(F.col("weighted_direct_usd") > 0,
                                                       F.col("rated_direct_usd") / F.col("weighted_direct_usd"))))
    return out.select(*FIELDS).orderBy("place", "product_group")


def inputs(spark, store, base, partners=None, correlations=None):
    """(lines, places, exports, groups, editions, chained) from the files under `base` and the seed of the WCO's
    correlation tables (paths.HS_CORRELATIONS, or `correlations`); None when the lines or places are missing. Without
    wto/bound_editions.csv or hs/hs6_codes.csv the last two are None and nothing is correlated."""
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
    from ..paths import HS_CORRELATIONS
    seed = Path(correlations or HS_CORRELATIONS)
    codes_file = Path(base) / "hs" / "hs6_codes.csv"
    if not (folder / "bound_editions.csv").exists() or not codes_file.exists() or not seed.exists():
        return lines, places, exports, groups, None, None
    editions = spark.read.csv(str(folder / "bound_editions.csv"), header=True, schema=EDITION_SCHEMA, escape='"')
    codes = spark.read.csv(str(codes_file), header=True, schema=CODE_SCHEMA)
    pairs = spark.read.csv(str(seed), header=True, escape='"').select("from_edition", "to_edition", "from_hs6",
                                                                       "to_hs6")
    return lines, places, exports, groups, editions, chains(pairs, codes).cache()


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
    exports = sum(r.exports_usd for r in whole)
    return ("%d group rows of %d places written to %s; %d lines, %d unbound, %d not ad valorem; of US exports "
            "%.2f%% matched directly, %.2f%% through the correlation, %.2f%% unmatched") % (
        len(rows), len(whole), path, sum(r.lines for r in whole), sum(r.unbound_lines for r in whole),
        sum(r.non_ad_valorem_lines for r in whole), 100 * sum(r.direct_usd for r in whole) / exports,
        100 * sum(r.correlated_usd for r in whole) / exports, 100 * sum(r.unmatched_usd for r in whole) / exports)


def main(argv=()):
    from ..store import Store
    from .covered_shares import session
    (base, partners), store, spark = arguments(argv), Store(), session("bound_rates")
    # Only the joins hinted with F.broadcast (places, editions, groups, the WCO tables: a few hundred rows) are
    # broadcast. Left to Spark, the walk's repeated joins over twelve Schedules' lines were estimated small enough to
    # broadcast and did not fit in the driver's default memory.
    spark.conf.set("spark.sql.autoBroadcastJoinThreshold", "-1")
    try:
        print(run(spark, store, base, partners))
    finally:
        spark.stop()


if __name__ == "__main__":
    main(sys.argv[1:])
