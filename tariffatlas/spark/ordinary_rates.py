"""The ordinary US rate on every partner's US imports by WITS product group, as a PySpark job in local mode.

    python -m tariffatlas.spark.ordinary_rates [--base DIR]    writes DIR/comtrade/ordinary_rates.csv and
                                                                non_ad_valorem.csv (DIR: data/)

For each partner with trade by code (data/comtrade/partners/*.csv, latest year) and each product group:

- the simple average of the ordinary (column 1 general, MFN) rate over the 8-digit subheadings it sells,
- the trade-weighted average over the same subheadings,
- the dollars at an ad valorem rate, at another kind of rate, and on codes with no line in chapters 1 to 97.

The rule is the one of tariffatlas/sql/ordinary_rates.sql, which the tests hold this job to, to a hundredth of a
point per group:

- A 6-digit code's trade is split evenly over its 8-digit subheadings (as for the covered shares).
- 'Free' is 0% and 'N%' is N%. A specific or compound rate (2.4¢/kg, 30.9¢/kg + 14.9%) cannot become a
  percentage without the quantity and the price, which Comtrade's stored rows do not give, so it is not guessed:
  its trade is counted apart and each such subheading is listed in non_ad_valorem.csv with its rate and trade.
  The next job, unit_values.py, turns those it can into ad valorem equivalents from Comtrade's quantities and fills
  in the four AVE columns (left blank here); the last, unit_values_hts8.py, fills in four more from the unit value
  of each 8-digit subheading in Census's 10-digit quantities.

    simple average    = (sum of the ad valorem rates) / (number of ad valorem subheadings)
    weighted average  = sum(trade x rate) / sum(trade), over the same subheadings

Every Comtrade value is CIF (freight and insurance to the US port included); US duty is charged on the customs
value, roughly FOB. The averages above are kept on Comtrade's CIF trade, but an AVE changes with the basis:
unit_values.py divides by unit values at FOB, each code scaled by its own FOB / CIF from Census's import charges
(comtrade/freight_by_code.csv, written by freight_by_code.py; the partner's ratio over all goods where Census has no
line). This job writes on every row the group's ratio, fob_to_cif: the group's codes at FOB over the same at CIF,

    fob_to_cif = sum(trade x the code's fob_to_cif) / sum(trade)    over the group's codes with a ratio

which is the partner's FOB / CIF over all goods (comtrade/totals.csv, the dbt model int_valuation_basis) when
freight_by_code.csv is missing; blank for a partner with neither, whose AVEs then stay at CIF.
"""
import csv
import sys

from ..paths import DATA
from . import arguments, comtrade_folder

RATES_OUT = DATA / "comtrade" / "ordinary_rates.csv"
OTHER_OUT = DATA / "comtrade" / "non_ad_valorem.csv"
FIELDS = ("partner", "year", "product_group", "imports_usd", "ad_valorem_usd", "other_usd", "unmatched_usd",
          "ad_valorem_lines", "other_lines", "simple_average", "weighted_average", "fob_to_cif",
          "ave_usd", "ave_lines", "simple_average_with_ave", "weighted_average_with_ave",
          "ave_hts8_usd", "ave_hts8_lines", "simple_average_with_ave_hts8", "weighted_average_with_ave_hts8",
          "covered_share_with_ave", "covered_share_with_ave_hts8", "scenario_basis")
SCHEMA = ("partner string, year int, product_group string, imports_usd double, ad_valorem_usd double, "
          "other_usd double, unmatched_usd double, ad_valorem_lines int, other_lines int, simple_average double, "
          "weighted_average double, fob_to_cif double, ave_usd double, ave_lines int, simple_average_with_ave double, "
          "weighted_average_with_ave double, ave_hts8_usd double, ave_hts8_lines int, "
          "simple_average_with_ave_hts8 double, weighted_average_with_ave_hts8 double, "
          "covered_share_with_ave double, covered_share_with_ave_hts8 double, scenario_basis string")
OTHER_FIELDS = ("partner", "year", "product_group", "subheading", "rate", "trade_usd")
AD_VALOREM = r"^[0-9]+(\.[0-9]+)?%$"


def subheading_trade(trade, lines, groups):
    """DataFrame of one row per partner and traded subheading (or traded code with no line): partner, year,
    product_group, first_chapter, sub8, rate_text, ad_valorem (percent, NULL when not ad valorem), value_usd.

    trade   partner, year, hs6, value_usd    (only each partner's latest year, and only codes with trade)
    lines   code, general                     (the line printing each 8-digit subheading's rate)
    groups  first_chapter, last_chapter, product_group
    """
    from pyspark.sql import Window
    from pyspark.sql import functions as F

    latest = trade.groupBy("partner").agg(F.max("year").alias("year"))
    traded = trade.join(latest, ["partner", "year"]).where(F.col("value_usd") > 0)
    text = F.trim(F.col("general"))
    rates = (lines.select(F.substring("code", 1, 8).alias("sub8"), F.substring("code", 1, 6).alias("hs6"),
                          text.alias("rate_text"))
             .withColumn("subheadings", F.count(F.lit(1)).over(Window.partitionBy("hs6")))
             .withColumn("ad_valorem",
                         F.when(F.col("rate_text") == "Free", F.lit(0.0))
                         .when(F.col("rate_text").rlike(AD_VALOREM),
                               F.regexp_extract("rate_text", r"^([0-9.]+)%$", 1).cast("double"))))
    split = (traded.join(rates, "hs6", "left")
             .withColumn("value_usd", F.when(F.col("sub8").isNull(), F.col("value_usd"))
                         .otherwise(F.col("value_usd") / F.col("subheadings")))
             .withColumn("chapter", F.substring("hs6", 1, 2)))
    return (split.join(F.broadcast(groups), (split.chapter >= groups.first_chapter)
                       & (split.chapter <= groups.last_chapter))
            .select("partner", "year", "product_group", "first_chapter", "sub8", "rate_text", "ad_valorem",
                    "value_usd", "hs6"))


def basis_frame(spark, path):
    """DataFrame partner, year, fob_to_cif from comtrade/totals.csv (Comtrade's totals over all goods at CIF and at
    FOB): FOB / CIF, the rule of the dbt model int_valuation_basis. An empty frame when the file is missing."""
    from pyspark.sql import functions as F
    schema = "partner string, partner_code int, year int, cif_usd double, fob_usd double"
    if not path.exists():
        return spark.createDataFrame([], "partner string, year int, fob_to_cif double")
    totals = spark.read.csv(str(path), header=True, schema=schema)
    return (totals.where((F.col("cif_usd") > 0) & (F.col("fob_usd") > 0))
            .select("partner", "year", (F.col("fob_usd") / F.col("cif_usd")).alias("fob_to_cif")))


def ordinary_rates(trade, lines, groups, basis=None, freight=None):
    """(averages, non_ad_valorem) DataFrames: one row of FIELDS per partner and product group with trade, and one
    row of OTHER_FIELDS per subheading whose rate is not ad valorem, largest trade first within each group.
    freight (partner, year, hs6, fob_to_cif; freight_by_code.read_frame) gives fob_to_cif as the group's codes at
    FOB over the same at CIF; without it, basis (partner, year, fob_to_cif; basis_frame) fills in the partner's
    ratio; with neither it is blank."""
    from pyspark.sql import functions as F

    rows = subheading_trade(trade, lines, groups)
    if freight is not None:
        rows = rows.join(freight.select("partner", "year", "hs6", F.col("fob_to_cif").alias("code_ratio")),
                         ["partner", "year", "hs6"], "left")
    else:
        rows = rows.withColumn("code_ratio", F.lit(None).cast("double"))
    rows = rows.cache()
    has_ratio = F.col("code_ratio").isNotNull()
    ad = F.col("ad_valorem").isNotNull()
    other = F.col("sub8").isNotNull() & F.col("ad_valorem").isNull()
    averages = (rows.groupBy("partner", "year", "product_group", "first_chapter").agg(
        F.sum("value_usd").alias("imports_usd"),
        F.sum(F.when(ad, F.col("value_usd")).otherwise(0.0)).alias("ad_valorem_usd"),
        F.sum(F.when(other, F.col("value_usd")).otherwise(0.0)).alias("other_usd"),
        F.sum(F.when(F.col("sub8").isNull(), F.col("value_usd")).otherwise(0.0)).alias("unmatched_usd"),
        F.sum(ad.cast("int")).alias("ad_valorem_lines"),
        F.sum(other.cast("int")).alias("other_lines"),
        F.avg("ad_valorem").alias("simple_average"),
        (F.sum(F.col("value_usd") * F.col("ad_valorem")) / F.sum(F.when(ad, F.col("value_usd"))))
        .alias("weighted_average"),
        (F.sum(F.col("value_usd") * F.col("code_ratio")) / F.sum(F.when(has_ratio, F.col("value_usd"))))
        .alias("group_fob_to_cif"),
        *[F.lit(None).cast(kind).alias(name) for name, kind in (
            ("ave_usd", "double"), ("ave_lines", "int"), ("simple_average_with_ave", "double"),
            ("weighted_average_with_ave", "double"), ("ave_hts8_usd", "double"), ("ave_hts8_lines", "int"),
            ("simple_average_with_ave_hts8", "double"), ("weighted_average_with_ave_hts8", "double"),
            ("covered_share_with_ave", "double"), ("covered_share_with_ave_hts8", "double"),
            ("scenario_basis", "string"))])
        .orderBy("partner", "first_chapter"))
    if freight is not None:
        averages = averages.withColumn("fob_to_cif", F.col("group_fob_to_cif"))
    elif basis is None:
        averages = averages.withColumn("fob_to_cif", F.lit(None).cast("double"))
    else:
        averages = averages.join(F.broadcast(basis), ["partner", "year"], "left")
    averages = averages.orderBy("partner", "first_chapter").select(*FIELDS)
    listed = (rows.where(other)
              .select("partner", "year", "product_group", "first_chapter", F.col("sub8").alias("subheading"),
                      F.col("rate_text").alias("rate"), F.col("value_usd").alias("trade_usd"))
              .orderBy("partner", "first_chapter", F.desc("trade_usd"), "subheading")
              .select(*OTHER_FIELDS))
    return averages, listed


def inputs(spark, store, trade, base=DATA):
    """(trade, lines, groups, basis, freight) DataFrames; trade is the one covered_shares.inputs read from the
    partner files, basis the FOB-to-CIF ratios of base/comtrade/totals.csv, freight each code's ratio from
    base/comtrade/freight_by_code.csv (None when freight_by_code.py has not written it)."""
    from . import freight_by_code
    lines = spark.createDataFrame(store.book.rate_lines(), "code string, general string")
    groups = spark.createDataFrame(store.book.wits_groups(),
                                   "first_chapter string, last_chapter string, product_group string")
    folder = comtrade_folder(base)
    return (trade, lines, groups, basis_frame(spark, folder / "totals.csv"),
            freight_by_code.read_frame(spark, folder / "freight_by_code.csv"))


def _number(value, pattern):
    return "" if value is None else pattern % value


def write(averages, listed, rates_path=RATES_OUT, other_path=OTHER_OUT):
    """Write collected Rows as two small CSVs in a fixed order. Averages are in percent; a group with no ad
    valorem subheading has them blank, and so are the AVE columns until unit_values.py and unit_values_hts8.py fill
    them in (the covered shares and scenario_basis come last, from unit_values_hts8.py).
    listed None writes the averages only."""
    rates_path.parent.mkdir(parents=True, exist_ok=True)
    with rates_path.open("w", newline="", encoding="utf-8") as handle:
        out = csv.writer(handle, lineterminator="\n")
        out.writerow(FIELDS)
        for r in averages:
            out.writerow([r.partner, r.year, r.product_group, "%.2f" % r.imports_usd, "%.2f" % r.ad_valorem_usd,
                          "%.2f" % r.other_usd, "%.2f" % r.unmatched_usd, r.ad_valorem_lines, r.other_lines,
                          _number(r.simple_average, "%.6f"), _number(r.weighted_average, "%.6f"),
                          _number(r.fob_to_cif, "%.6f"), _number(r.ave_usd, "%.2f"), _number(r.ave_lines, "%d"),
                          _number(r.simple_average_with_ave, "%.6f"), _number(r.weighted_average_with_ave, "%.6f"),
                          _number(r.ave_hts8_usd, "%.2f"), _number(r.ave_hts8_lines, "%d"),
                          _number(r.simple_average_with_ave_hts8, "%.6f"),
                          _number(r.weighted_average_with_ave_hts8, "%.6f"),
                          _number(r.covered_share_with_ave, "%.6f"), _number(r.covered_share_with_ave_hts8, "%.6f"),
                          r.scenario_basis or ""])
    if listed is None:
        return
    with other_path.open("w", newline="", encoding="utf-8") as handle:
        out = csv.writer(handle, lineterminator="\n")
        out.writerow(OTHER_FIELDS)
        for r in listed:
            code = r.subheading
            out.writerow([r.partner, r.year, r.product_group, "%s.%s.%s" % (code[:4], code[4:6], code[6:]),
                          r.rate, "%.2f" % r.trade_usd])


def run(spark, store, base, partners=None):
    """The job over the partner files under `base` (or those of `partners`), writing ordinary_rates.csv and
    non_ad_valorem.csv there."""
    from .covered_shares import read_trade
    folder = comtrade_folder(base)
    trade = read_trade(spark, folder / "partners", partners).select("partner", "year", "hs6", "value_usd")
    averages, listed = ordinary_rates(*inputs(spark, store, trade, base))
    averages, listed = averages.collect(), listed.collect()
    write(averages, listed, folder / "ordinary_rates.csv", folder / "non_ad_valorem.csv")
    return "%d rows of ordinary rates written to %s, and %d subheadings without an ad valorem rate to %s" % (
        len(averages), folder / "ordinary_rates.csv", len(listed), folder / "non_ad_valorem.csv")


def main(argv=()):
    from ..store import Store
    from .covered_shares import session
    (base, partners), store, spark = arguments(argv), Store(), session("ordinary_rates")
    try:
        print(run(spark, store, base, partners))
    finally:
        spark.stop()


if __name__ == "__main__":
    main(sys.argv[1:])
