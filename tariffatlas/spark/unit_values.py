"""Ad valorem equivalents (AVE) of the ordinary rates written per unit, as a PySpark job in local mode.

    python -m tariffatlas.spark.unit_values [--base DIR]    after ordinary_rates; DIR defaults to data/

ordinary_rates.py lists in non_ad_valorem.csv every subheading a partner sells whose ordinary rate is not a plain
percentage. For each one this job:

1. reads the rate's parts (tariffatlas/unit_rates.py): an amount per kg, item, dozen or liter, plus the ad valorem
   part of a compound rate (30.9¢/kg + 14.9% is $0.309 a kg and 14.9%);
2. takes the quantity of its 6-digit code in the rate's unit from Comtrade: the net weight for kg, the quantity
   for items, dozens and liters only when Comtrade's unit code is that unit (items for dozens, divided by 12);
3. scales that unit value from CIF to FOB: Comtrade's values include freight and insurance to the US port, but US
   duty is charged on the customs value (19 USC 1401a, the price paid, without international freight), so a rate
   per unit is a larger share of the FOB price. The ratio is the code's own FOB / CIF from Census's import charges
   by 10-digit line (comtrade/freight_by_code.csv, written by freight_by_code.py; freight_basis 'census'), or the
   partner's FOB / CIF over all goods (comtrade/totals.csv, the dbt model int_valuation_basis; freight_basis
   'partner') where Census has no line of the code from the partner, or where freight_by_code.csv is missing:

       unit value at CIF = the code's trade / that quantity
       unit value        = unit value at CIF x fob_to_cif
       AVE               = amount per unit / unit value x 100 + the ad valorem part

   ave_cif keeps the AVE at CIF beside it. Fiji's mineral water (2201.10) carries $5,004 of charges on $55,254 of
   customs value, fob_to_cif 0.9170, so its AVE is 9.1% larger than at CIF; on the partner's ratio (0.7227) it was
   38.4% larger. A code with no ratio at all stays at CIF (fob_to_cif blank).

A line whose rate has another form, or whose code Comtrade counts in another unit, gets no AVE: it stays apart with
the reason in unit_values.csv. Trade is by 6-digit code, so all the subheadings of one code share its unit value;
when there are several (a code of 8 subheadings holds goods of different prices) the line is flagged `spread`.

The AVEs then join the ad valorem rates of the same group in ordinary_rates.csv, beside the ad-valorem-only
averages, from the group totals:

    simple with AVE    = (simple x ad valorem lines + sum of AVEs) / (ad valorem lines + AVE lines)
    weighted with AVE  = (weighted x ad valorem trade + sum(trade x AVE)) / (ad valorem trade + AVE trade)

tariffatlas/sql/unit_values.sql computes the same AVEs in SQLite; the tests hold the two within 0.01 points.
"""
import csv
import sys

from .. import unit_rates
from ..sources.comtrade import QUANTITY_UNITS
from . import arguments, comtrade_folder

FIELDS = ("partner", "year", "product_group", "subheading", "rate", "trade_usd", "hs6_trade_usd", "unit",
          "hs6_quantity", "unit_value_cif_usd", "fob_to_cif", "freight_basis", "unit_value_usd", "specific_usd", "ad_valorem_part",
          "ave_cif", "ave", "subheadings", "spread", "reason")
NO_TRADE = "Comtrade has no row for this code"


def parts_frame(spark, rates):
    """DataFrame of rate_parts for each distinct rate text: rate, unit, specific_usd, ad_valorem_part, rate_reason."""
    rows = []
    for text in sorted(set(rates)):
        p = unit_rates.rate_parts(text)
        rows.append((text, p["unit"], p["specific_usd"], p["ad_valorem"], p["reason"]))
    return spark.createDataFrame(rows, "rate string, unit string, specific_usd double, ad_valorem_part double, "
                                       "rate_reason string")


def unit_values(spark, listed, trade, lines, basis=None, freight=None):
    """DataFrame of FIELDS, one row per listed subheading, in the order of non_ad_valorem.csv.

    listed  partner, year, product_group, subheading (dotted, 0409.00.00), rate, trade_usd   (non_ad_valorem.csv)
    trade   partner, year, hs6, value_usd, net_wgt_kg, qty, qty_unit_code                   (the partner files)
    lines   code, general        (the line printing each 8-digit subheading's rate, to count a code's subheadings)
    basis   partner, year, fob_to_cif   (ordinary_rates.basis_frame); None or a partner missing keeps CIF
    freight partner, year, hs6, fob_to_cif, basis   (freight_by_code.read_frame): each code's own ratio, which
            replaces basis where given
    """
    from pyspark.sql import functions as F

    rates = [r.rate for r in listed.select("rate").distinct().collect()]
    parts = parts_frame(spark, rates)
    per = spark.createDataFrame([(u, code, float(n)) for u, codes in unit_rates.UNITS.items()
                                 for code, n in codes.items()], "unit string, qty_unit_code int, per double")
    names = F.create_map(*[F.lit(x) for code, name in sorted(QUANTITY_UNITS.items()) for x in (code, name)])
    unit_name = F.create_map(*[F.lit(x) for u, name in unit_rates.UNIT_NAMES.items() for x in (u, name)])
    counts = (lines.select(F.substring("code", 1, 6).alias("hs6")).groupBy("hs6")
              .agg(F.count(F.lit(1)).alias("subheadings")))

    rows = (listed.withColumn("order", F.monotonically_increasing_id())
            .withColumn("hs6", F.substring(F.regexp_replace("subheading", r"\.", ""), 1, 6))
            .join(parts, "rate", "left")
            .join(trade.select("partner", "year", "hs6", F.col("value_usd").alias("hs6_trade_usd"), "net_wgt_kg",
                               "qty", "qty_unit_code"), ["partner", "year", "hs6"], "left")
            .join(F.broadcast(per), ["unit", "qty_unit_code"], "left")
            .join(counts, "hs6", "left"))
    if freight is not None:
        rows = rows.join(freight.select("partner", "year", "hs6", "fob_to_cif",
                                        F.col("basis").alias("freight_basis")), ["partner", "year", "hs6"], "left")
    elif basis is None:
        rows = rows.withColumn("fob_to_cif", F.lit(None).cast("double")).withColumn("freight_basis", F.lit(""))
    else:
        rows = (rows.join(F.broadcast(basis), ["partner", "year"], "left")
                .withColumn("freight_basis", F.when(F.col("fob_to_cif").isNotNull(), F.lit("partner"))
                            .otherwise(F.lit(""))))
    is_kg = F.col("unit") == "kg"
    quantity = (F.when(is_kg & (F.col("net_wgt_kg") > 0), F.col("net_wgt_kg"))
                .when(~is_kg & F.col("per").isNotNull() & (F.col("qty") > 0), F.col("qty") / F.col("per")))
    code = F.coalesce(F.col("qty_unit_code"), F.lit(-1))
    reason = (F.when(F.col("rate_reason") != "", F.col("rate_reason"))
              .when(F.col("hs6_trade_usd").isNull(), F.lit(NO_TRADE))
              .when(is_kg & quantity.isNull(), F.lit("Comtrade gives no net weight for this code"))
              .when(~is_kg & F.col("per").isNull() & (code == -1), F.format_string(
                  "the rate is per %s but Comtrade gives no quantity unit for this code", unit_name[F.col("unit")]))
              .when(~is_kg & F.col("per").isNull(), F.format_string(
                  "the rate is per %s but Comtrade reports this code in %s (unit code %d)",
                  unit_name[F.col("unit")], F.coalesce(names[code], F.concat(F.lit("code "), code.cast("string"))),
                  code))
              .when(quantity.isNull(), F.lit("Comtrade gives no quantity for this code"))
              .otherwise(F.lit("")))
    out = (rows.withColumn("hs6_quantity", quantity).withColumn("reason", reason)
           .withColumn("hs6_quantity", F.when(F.col("reason") == "", F.col("hs6_quantity")))
           .withColumn("unit_value_cif_usd", F.col("hs6_trade_usd") / F.col("hs6_quantity"))
           .withColumn("unit_value_usd", F.col("unit_value_cif_usd") * F.coalesce(F.col("fob_to_cif"), F.lit(1.0)))
           .withColumn("ave_cif", F.col("specific_usd") / F.col("unit_value_cif_usd") * 100
                       + F.col("ad_valorem_part"))
           .withColumn("ave", F.col("specific_usd") / F.col("unit_value_usd") * 100 + F.col("ad_valorem_part"))
           .withColumn("spread", F.col("ave").isNotNull() & (F.col("subheadings") > 1)))
    return out.orderBy("order").select(*FIELDS)


def with_ave(averages, values):
    """The rows of ordinary_rates.csv (DataFrame of ordinary_rates.FIELDS) with the AVE columns filled in from the
    unit values: the trade and number of lines with an AVE, and both averages over ad valorem and AVE lines."""
    from pyspark.sql import functions as F

    from . import ordinary_rates
    done = values.where(F.col("ave").isNotNull()).groupBy("partner", "year", "product_group").agg(
        F.sum("trade_usd").alias("ave_usd"), F.count(F.lit(1)).alias("ave_lines"),
        F.sum("ave").alias("ave_sum"), F.sum(F.col("trade_usd") * F.col("ave")).alias("ave_trade"))
    base = averages.drop("ave_usd", "ave_lines", "simple_average_with_ave", "weighted_average_with_ave")
    joined = (base.withColumn("order", F.monotonically_increasing_id())
              .join(done, ["partner", "year", "product_group"], "left")
              .fillna(0, ["ave_lines"]).fillna(0.0, ["ave_usd", "ave_sum", "ave_trade"]))
    lines = F.col("ad_valorem_lines") + F.col("ave_lines")
    trade = F.col("ad_valorem_usd") + F.col("ave_usd")
    simple = F.coalesce(F.col("simple_average"), F.lit(0.0)) * F.col("ad_valorem_lines") + F.col("ave_sum")
    weighted = F.coalesce(F.col("weighted_average"), F.lit(0.0)) * F.col("ad_valorem_usd") + F.col("ave_trade")
    return (joined.withColumn("simple_average_with_ave", F.when(lines > 0, simple / lines))
            .withColumn("weighted_average_with_ave", F.when(trade > 0, weighted / trade))
            .orderBy("order").select(*ordinary_rates.FIELDS))


def read_inputs(spark, base, partners=None):
    """(listed, trade, averages) DataFrames from the files under `base` (data/ locally, a volume on Databricks)."""
    from . import covered_shares, ordinary_rates
    folder = comtrade_folder(base)
    listed = spark.read.csv(str(folder / "non_ad_valorem.csv"), header=True,
                            schema="partner string, year int, product_group string, subheading string, rate string, "
                                   "trade_usd double")
    averages = spark.read.csv(str(folder / "ordinary_rates.csv"), header=True, schema=ordinary_rates.SCHEMA)
    return listed, covered_shares.read_trade(spark, folder / "partners", partners), averages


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
                          number(r.hs6_trade_usd, "%.2f"), r.unit or "", number(r.hs6_quantity, "%.3f"),
                          number(r.unit_value_cif_usd, "%.6f"), number(r.fob_to_cif, "%.6f") if done else "",
                          (r.freight_basis or "") if done else "",
                          number(r.unit_value_usd, "%.6f"), number(r.specific_usd, "%.6g"),
                          number(r.ad_valorem_part, "%g") if done else "", number(r.ave_cif, "%.6f"),
                          number(r.ave, "%.6f"),
                          number(r.subheadings, "%d"), ("yes" if r.spread else "no") if done else "", r.reason])


def run(spark, store, base, partners=None):
    """The job over the files under `base` (the trade of `partners` only, when given): writes unit_values.csv and
    the AVE columns of ordinary_rates.csv."""
    from . import ordinary_rates
    listed, trade, averages = read_inputs(spark, base, partners)
    lines = spark.createDataFrame(store.book.rate_lines(), "code string, general string")
    from . import freight_by_code
    basis = ordinary_rates.basis_frame(spark, comtrade_folder(base) / "totals.csv")
    freight = freight_by_code.read_frame(spark, comtrade_folder(base) / "freight_by_code.csv")
    values = unit_values(spark, listed, trade, lines, basis, freight).cache()
    rows, rates = values.collect(), with_ave(averages, values).collect()
    folder = comtrade_folder(base)
    write(rows, folder / "unit_values.csv")
    ordinary_rates.write(rates, None, folder / "ordinary_rates.csv", None)
    converted = sum(1 for r in rows if r.ave is not None)
    return "%d listed subheadings, %d with an AVE, written to %s; AVE averages added to %s" % (
        len(rows), converted, folder / "unit_values.csv", folder / "ordinary_rates.csv")


def main(argv=()):
    from ..store import Store
    from .covered_shares import session
    (base, partners), store, spark = arguments(argv), Store(), session("unit_values")
    try:
        print(run(spark, store, base, partners))
    finally:
        spark.stop()


if __name__ == "__main__":
    main(sys.argv[1:])
