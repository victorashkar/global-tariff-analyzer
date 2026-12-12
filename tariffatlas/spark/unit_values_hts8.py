"""Ad valorem equivalents (AVE) by 8-digit subheading, from Census's 10-digit quantities, as a PySpark job.

    python -m tariffatlas.spark.unit_values_hts8 [--base DIR]    after unit_values; DIR defaults to data/

unit_values.py divides a rate per unit by the unit value of the whole 6-digit code, from Comtrade: every
subheading below the code gets the same unit value, so bulk and bottled spirits, or crude oil and a refined fuel,
share one price. This job gives each listed subheading (non_ad_valorem.csv) its own unit value instead:

1. Census's imports of 2025 by country and 10-digit number, with both quantities and their units
   (data/census/imports_hts10_units.csv, from the December U.S. Imports of Merchandise file), are matched to the
   subheading by its first 8 digits;
2. each part of the rate is measured by the Census unit that counts it (tariffatlas/unit_rates.py, CENSUS_UNITS:
   kg from KG, items from NO, dozens from DOZ or NO / 12, liters from L, barrels from BBL or L, proof liters from
   PFL, pairs from PRS or DPR x 12, square meters from M2, gross from GRS or NO / 144, lines per gross from GRL,
   thousands from THS or NO / 1,000, kg of a metal content from CKG, kg of total sugars from KTS, clean kg of wool
   from CYK); a 10-digit line counts when every part has a quantity above zero;
3. over the lines that count, unit value = value / quantity and

       AVE = (amount per unit x quantity [+ second amount x its quantity]) / value x 100 + the ad valorem part,

   which for a rate of one amount is amount per unit / unit value x 100 + the percentage, as in unit_values.py.

A rate in another form (per kg on drained weight, on the container, on two metal contents, per ton, on the case of a
watch), a subheading the partner sold none of in 2025, or one whose lines Census counts in another unit gets no AVE
and keeps the reason; for a rate per barrel counted in kg, per proof liter counted only in liters, or per kg of a
content counted only in net kg, the reason says that the stored files state no density, alcohol strength or content.
The trade weights stay Comtrade's (the same split as ordinary_rates.py), so the new averages differ from the 6-digit
ones only by the AVEs. ordinary_rates.csv gets four more columns, from the group totals:

    simple with AVE by subheading    = (simple x ad valorem lines + sum of AVEs) / (ad valorem lines + AVE lines)
    weighted with AVE by subheading  = (weighted x ad valorem trade + sum(trade x AVE)) / (ad valorem trade + AVE trade)

and three after them: the share of the group's imports each pair of averages covers and scenario_basis, which of
the two a country scenario starts from (with_ave_hts8, SCENARIO_TOLERANCE).

tariffatlas/sql/unit_values_hts8.sql computes the same AVEs in SQLite; the tests hold the two within 0.01 points.
"""
import csv
import sys

from .. import unit_rates
from . import arguments, comtrade_folder

FIELDS = ("partner", "year", "product_group", "subheading", "rate", "trade_usd", "census_year", "census_lines",
          "census_value_usd", "census_units", "value_usd", "unit", "quantity", "unit_value_usd", "specific_usd",
          "second_unit", "second_quantity", "second_specific_usd", "ad_valorem_part", "ave", "ave_hs6", "reason")
NO_CENSUS = "Census records no imports of this subheading from this partner in 2025"
NO_QUANTITY = "Census gives no quantity in the rate's unit for the lines of this subheading"
CENSUS_FILE = ("census", "imports_hts10_units.csv")
CENSUS_SCHEMA = ("partner string, year int, hts10 string, unit1 string, quantity1 double, unit2 string, "
                 "quantity2 double, value_usd double")


def parts_frame(spark, rates):
    """DataFrame of each distinct rate text's parts (census_rate_parts): rate, unit1, usd1, unit2, usd2,
    ad_valorem_part, rate_reason."""
    rows = []
    for text in sorted(set(rates)):
        p = unit_rates.census_rate_parts(text)
        (u1, d1), (u2, d2) = (p["parts"] + [(None, None), (None, None)])[:2]
        rows.append((text, u1, d1, u2, d2, p["ad_valorem"], p["reason"]))
    return spark.createDataFrame(rows, "rate string, unit1 string, usd1 double, unit2 string, usd2 double, "
                                       "ad_valorem_part double, rate_reason string")


def _literal_map(pairs):
    from pyspark.sql import functions as F
    return F.create_map(*[F.lit(x) for pair in pairs for x in pair])


def unit_values_hts8(spark, listed, census, hs6=None):
    """DataFrame of FIELDS, one row per listed subheading, in the order of non_ad_valorem.csv.

    listed  partner, year, product_group, subheading (dotted, 2208.40.20), rate, trade_usd   (non_ad_valorem.csv)
    census  partner, year, hts10, unit1, quantity1, unit2, quantity2, value_usd        (imports_hts10_units.csv)
    hs6     partner, subheading, ave: the 6-digit AVE of unit_values.csv, for comparison (None leaves it blank)
    """
    from pyspark.sql import functions as F

    parts = parts_frame(spark, [r.rate for r in listed.select("rate").distinct().collect()])
    factor = _literal_map(((unit + "|" + code), f) for unit, codes in unit_rates.CENSUS_UNITS.items()
                          for code, f in codes.items())
    name = _literal_map(unit_rates.CENSUS_UNIT_NAMES.items())
    fact = _literal_map((unit + "|" + code, text) for (unit, code), text in unit_rates.MISSING_FACT.items())

    def quantity(unit):
        """The line's quantity in the rate's `unit` column: quantity 1 if its unit measures it, else quantity 2."""
        one, two = factor[F.concat(F.col(unit), F.lit("|"), F.col("c_unit1"))], \
            factor[F.concat(F.col(unit), F.lit("|"), F.col("c_unit2"))]
        return (F.when(F.col(unit).isNull(), F.lit(None))
                .when(one.isNotNull(), F.col("quantity1") * one).when(two.isNotNull(), F.col("quantity2") * two))

    lines = (census.select("partner", F.col("year").alias("c_year"), F.substring("hts10", 1, 8).alias("sub8"),
                           F.col("unit1").alias("c_unit1"), F.col("unit2").alias("c_unit2"), "quantity1",
                           "quantity2", F.col("value_usd").alias("c_value")))
    joined = (listed.withColumn("order", F.monotonically_increasing_id())
              .withColumn("sub8", F.regexp_replace("subheading", r"\.", ""))
              .join(parts, "rate", "left")
              .join(lines, ["partner", "sub8"], "left")
              .withColumn("q1", quantity("unit1")).withColumn("q2", quantity("unit2")))
    counts = F.col("q1") > 0
    counts = counts & (F.col("unit2").isNull() | (F.col("q2") > 0))
    keys = ["order", "partner", "year", "product_group", "subheading", "rate", "trade_usd", "unit1", "usd1",
            "unit2", "usd2", "ad_valorem_part", "rate_reason"]
    units = F.array_sort(F.array_distinct(F.flatten(F.collect_list(F.array(
        F.coalesce(F.col("c_unit1"), F.lit("")), F.coalesce(F.col("c_unit2"), F.lit("")))))))
    grouped = joined.groupBy(*keys).agg(
        F.first("c_year", ignorenulls=True).alias("census_year"),
        F.count("c_value").alias("census_lines"),
        F.sum("c_value").alias("census_value_usd"),
        F.filter(units, lambda u: u != "").alias("unit_list"),
        F.sum(F.when(counts, F.col("c_value"))).alias("value_usd"),
        F.sum(F.when(counts, F.col("q1"))).alias("quantity"),
        F.sum(F.when(counts, F.col("q2"))).alias("second_quantity"),
        F.max(F.col("q1").isNotNull()).alias("measured1"),
        F.max(F.col("q2").isNotNull()).alias("measured2"))

    def why(unit):
        """unit_rates.census_reason in Spark: the units Census reports, and the missing fact if one is known."""
        facts = F.filter(F.transform("unit_list", lambda u: fact[F.concat(F.col(unit), F.lit("|"), u)]),
                         lambda x: x.isNotNull())
        text = F.format_string("the rate is per %s but Census reports this subheading in %s", name[F.col(unit)],
                               F.when(F.size("unit_list") > 0, F.array_join("unit_list", ", "))
                               .otherwise(F.lit("no unit")))
        return F.when(F.size(facts) > 0, F.concat(text, F.lit("; "), F.element_at(facts, 1))).otherwise(text)

    reason = (F.when(F.col("rate_reason") != "", F.col("rate_reason"))
              .when(F.col("census_lines") == 0, F.lit(NO_CENSUS))
              .when(~F.col("measured1"), why("unit1"))
              .when(F.col("unit2").isNotNull() & ~F.col("measured2"), why("unit2"))
              .when(F.coalesce(F.col("value_usd"), F.lit(0.0)) <= 0, F.lit(NO_QUANTITY))
              .otherwise(F.lit("")))
    done = F.col("reason") == ""
    out = (grouped.withColumn("reason", reason)
           .withColumn("census_units", F.array_join("unit_list", " "))
           .withColumn("unit_value_usd", F.when(done, F.col("value_usd") / F.col("quantity")))
           .withColumn("ave", F.when(done, (F.col("usd1") * F.col("quantity")
                                            + F.coalesce(F.col("usd2") * F.col("second_quantity"), F.lit(0.0)))
                                     / F.col("value_usd") * 100 + F.col("ad_valorem_part")))
           .withColumnRenamed("unit1", "unit").withColumnRenamed("usd1", "specific_usd")
           .withColumnRenamed("unit2", "second_unit").withColumnRenamed("usd2", "second_specific_usd"))
    for column in ("value_usd", "quantity", "second_quantity"):
        out = out.withColumn(column, F.when(done, F.col(column)))
    if hs6 is None:
        out = out.withColumn("ave_hs6", F.lit(None).cast("double"))
    else:
        out = out.join(hs6.select("partner", "subheading", F.col("ave").alias("ave_hs6")),
                       ["partner", "subheading"], "left")
    return out.orderBy("order").select(*FIELDS)


SCENARIO_TOLERANCE = unit_rates.SCENARIO_TOLERANCE


def with_ave_hts8(averages, values):
    """The rows of ordinary_rates.csv (DataFrame of ordinary_rates.FIELDS) with the four columns of AVEs by
    subheading filled in (the trade and lines with such an AVE, and both averages over ad valorem and AVE lines),
    then the share of the group's imports each pair of averages covers and the one a scenario starts from:

        covered_share_with_ave       = (ad valorem trade + trade with an AVE by code) / imports x 100
        covered_share_with_ave_hts8  = (ad valorem trade + trade with an AVE by subheading) / imports x 100
        scenario_basis               = 'subheading' when the averages by subheading exist and cover at least
                                       covered_share_with_ave - SCENARIO_TOLERANCE; else 'code' when those by code
                                       exist; '' when neither does"""
    from pyspark.sql import functions as F

    from . import ordinary_rates
    done = values.where(F.col("ave").isNotNull()).groupBy("partner", "year", "product_group").agg(
        F.sum("trade_usd").alias("ave_hts8_usd"), F.count(F.lit(1)).alias("ave_hts8_lines"),
        F.sum("ave").alias("ave_sum"), F.sum(F.col("trade_usd") * F.col("ave")).alias("ave_trade"))
    base = averages.drop("ave_hts8_usd", "ave_hts8_lines", "simple_average_with_ave_hts8",
                         "weighted_average_with_ave_hts8", "covered_share_with_ave", "covered_share_with_ave_hts8",
                         "scenario_basis")
    joined = (base.withColumn("order", F.monotonically_increasing_id())
              .join(done, ["partner", "year", "product_group"], "left")
              .fillna(0, ["ave_hts8_lines"]).fillna(0.0, ["ave_hts8_usd", "ave_sum", "ave_trade"]))
    lines = F.col("ad_valorem_lines") + F.col("ave_hts8_lines")
    trade = F.col("ad_valorem_usd") + F.col("ave_hts8_usd")
    simple = F.coalesce(F.col("simple_average"), F.lit(0.0)) * F.col("ad_valorem_lines") + F.col("ave_sum")
    weighted = F.coalesce(F.col("weighted_average"), F.lit(0.0)) * F.col("ad_valorem_usd") + F.col("ave_trade")
    imports = F.col("imports_usd")
    by_code = (F.col("ad_valorem_usd") + F.coalesce(F.col("ave_usd"), F.lit(0.0))) / imports * 100
    by_subheading = (F.col("ad_valorem_usd") + F.col("ave_hts8_usd")) / imports * 100
    subheading = (F.col("weighted_average_with_ave_hts8").isNotNull()
                  & (F.col("covered_share_with_ave_hts8")
                     >= F.col("covered_share_with_ave") - F.lit(SCENARIO_TOLERANCE)))
    return (joined.withColumn("simple_average_with_ave_hts8", F.when(lines > 0, simple / lines))
            .withColumn("weighted_average_with_ave_hts8", F.when(trade > 0, weighted / trade))
            .withColumn("covered_share_with_ave", F.when(imports > 0, by_code))
            .withColumn("covered_share_with_ave_hts8", F.when(imports > 0, by_subheading))
            .withColumn("scenario_basis", F.when(subheading, F.lit("subheading"))
                        .when(F.col("weighted_average_with_ave").isNotNull(), F.lit("code")).otherwise(F.lit("")))
            .orderBy("order").select(*ordinary_rates.FIELDS))


def read_inputs(spark, base, partners=None):
    """(listed, census, hs6, averages) DataFrames from the files under `base` (data/ locally, a volume on
    Databricks); the Census lines and the 6-digit AVEs of `partners` only, when given."""
    from pyspark.sql import functions as F

    from . import ordinary_rates
    folder = comtrade_folder(base)
    listed = spark.read.csv(str(folder / "non_ad_valorem.csv"), header=True,
                            schema="partner string, year int, product_group string, subheading string, rate string, "
                                   "trade_usd double")
    census = spark.read.csv(str(base.joinpath(*CENSUS_FILE)), header=True, schema=CENSUS_SCHEMA)
    hs6 = spark.read.csv(str(folder / "unit_values.csv"), header=True, inferSchema=False).select(
        "partner", "subheading", F.col("ave").cast("double").alias("ave"))
    if partners:
        census, hs6 = census.where(F.col("partner").isin(partners)), hs6.where(F.col("partner").isin(partners))
    averages = spark.read.csv(str(folder / "ordinary_rates.csv"), header=True, schema=ordinary_rates.SCHEMA)
    return listed, census, hs6, averages


def _number(value, pattern):
    return "" if value is None else pattern % value


def write(rows, path):
    """Write collected Rows of FIELDS as one CSV; the columns of a conversion are blank on a line without an AVE."""
    number = _number
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        out = csv.writer(handle, lineterminator="\n")
        out.writerow(FIELDS)
        for r in rows:
            done = r.ave is not None
            out.writerow([r.partner, r.year, r.product_group, r.subheading, r.rate, "%.2f" % r.trade_usd,
                          number(r.census_year, "%d"), r.census_lines, number(r.census_value_usd, "%.0f"),
                          r.census_units or "", number(r.value_usd, "%.0f"), r.unit or "",
                          number(r.quantity, "%.3f"), number(r.unit_value_usd, "%.6f"),
                          number(r.specific_usd, "%.6g"), r.second_unit or "", number(r.second_quantity, "%.3f"),
                          number(r.second_specific_usd, "%.6g"),
                          number(r.ad_valorem_part, "%g") if done else "", number(r.ave, "%.6f"),
                          number(r.ave_hs6, "%.6f"), r.reason])


def run(spark, store, base, partners=None):
    """The job over the files under `base` (the partners of `partners` only, when given): writes
    unit_values_hts8.csv and the four columns of AVEs by subheading of ordinary_rates.csv."""
    from . import ordinary_rates
    listed, census, hs6, averages = read_inputs(spark, base, partners)
    values = unit_values_hts8(spark, listed, census, hs6).cache()
    rows, rates = values.collect(), with_ave_hts8(averages, values).collect()
    folder = comtrade_folder(base)
    write(rows, folder / "unit_values_hts8.csv")
    ordinary_rates.write(rates, None, folder / "ordinary_rates.csv", None)
    converted = sum(1 for r in rows if r.ave is not None)
    return "%d listed subheadings, %d with an AVE from Census's 10-digit quantities, written to %s; averages by " \
           "subheading added to %s" % (len(rows), converted, folder / "unit_values_hts8.csv",
                                       folder / "ordinary_rates.csv")


def main(argv=()):
    from ..store import Store
    from .covered_shares import session
    (base, partners), store, spark = arguments(argv), Store(), session("unit_values_hts8")
    try:
        print(run(spark, store, base, partners))
    finally:
        spark.stop()


if __name__ == "__main__":
    main(sys.argv[1:])
