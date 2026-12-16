"""Each partner's own FOB / CIF for each 6-digit code, from Census's import charges by 10-digit line, as a PySpark
job in local mode.

    python -m tariffatlas.spark.freight_by_code [--base DIR]    after covered_shares; writes
                                                                 DIR/comtrade/freight_by_code.csv (DIR: data/)

UN Comtrade's values by code are CIF: the price of the goods plus freight and insurance to the US port. US duty is
charged on the customs value (19 USC 1401a), which leaves both out, so a rate per unit is a larger share of the
customs value than of the CIF value, and an AVE taken from a CIF unit value comes out too low. One ratio per partner
(its FOB / CIF over all goods from Comtrade's totals, the dbt model int_valuation_basis) fixes the average but not
the mix: freight is paid by weight and volume, not by price, so water or gravel carry far more freight per dollar
than chips or watches from the same country. Census publishes the charges (CIF minus customs value) of every
10-digit line from every country (census/charges_hts10.csv, scripts/refresh.py census_charges). For each partner
and code in the partner files (latest year):

    basis 'census'   fob_to_cif = customs value / CIF value of Census's lines of the code from the partner in the
                     same year (summed over the code's 10-digit lines)
    basis 'partner'  where Census has no such line, or its lines carry no customs value: the partner's FOB / CIF
                     over all goods (comtrade/totals.csv), with the reason
    basis ''         neither: fob_to_cif is blank and the code stays at CIF, with the reason

    value_fob_usd = value_usd x fob_to_cif

Fiji's mineral water (2201.10, 2023): $55,254 of customs value on $60,258 at CIF, so 0.9170, where the partner's
ratio is 0.7227. ordinary_rates.py and unit_values.py read the file this job writes, and so does the coverage report
of tariffatlas/trade_refresh.py; the dbt mart freight_by_code computes the same rows from the same files, and the
tests hold the two to each other.
"""
import csv
import sys

from . import arguments, comtrade_folder

FIELDS = ("partner", "year", "hs6", "value_usd", "census_customs_usd", "census_charges_usd", "census_cif_usd",
          "fob_to_cif", "partner_fob_to_cif", "basis", "reason", "value_fob_usd")
CHARGES_SCHEMA = ("partner string, year int, hts10 string, customs_usd long, charges_usd long, cif_usd long")
NO_LINE = "Census has no line of this code from this partner in %d"
NO_CUSTOMS = "Census's lines of this code from this partner carry no customs value"
NO_YEAR = "Census charges are not stored for %d"
NO_TOTAL = "; no Comtrade total at FOB either, so the code stays at CIF"


def charges_by_code(charges):
    """DataFrame partner, year, hs6, customs_usd, charges_usd, cif_usd, census_ratio from Census's 10-digit lines
    (partner, year, hts10, customs_usd, charges_usd, cif_usd): the lines of each code added up, and their customs
    value over their CIF value (NULL when either is 0), the rule of the dbt model int_census_charges_hs6."""
    from pyspark.sql import functions as F
    sums = (charges.withColumn("hs6", F.substring("hts10", 1, 6)).groupBy("partner", "year", "hs6")
            .agg(F.sum("customs_usd").alias("customs_usd"), F.sum("charges_usd").alias("charges_usd"),
                 F.sum("cif_usd").alias("cif_usd")))
    return sums.withColumn("census_ratio", F.when((F.col("customs_usd") > 0) & (F.col("cif_usd") > 0),
                                                  F.col("customs_usd").cast("double") / F.col("cif_usd")))


def freight_by_code(trade, charges, basis):
    """DataFrame of FIELDS, one row per partner and code with trade in its latest year, by partner and code.

    trade    partner, year, hs6, value_usd    (the partner files)
    charges  partner, year, hts10, customs_usd, charges_usd, cif_usd   (census/charges_hts10.csv)
    basis    partner, year, fob_to_cif         (ordinary_rates.basis_frame: Comtrade's totals)
    """
    from pyspark.sql import functions as F

    latest = trade.groupBy("partner").agg(F.max("year").alias("year"))
    traded = trade.join(latest, ["partner", "year"]).where(F.col("value_usd") > 0)
    codes = charges_by_code(charges)
    years = charges.select("year").distinct().withColumn("census_year", F.lit(True))
    rows = (traded.join(codes, ["partner", "year", "hs6"], "left")
            .join(F.broadcast(basis.withColumnRenamed("fob_to_cif", "partner_fob_to_cif")), ["partner", "year"],
                  "left")
            .join(F.broadcast(years), "year", "left"))
    census = F.col("census_ratio").isNotNull()
    partner = F.col("partner_fob_to_cif").isNotNull()
    why = (F.when(census, F.lit(""))
           .when(F.col("census_year").isNull(), F.format_string(NO_YEAR, F.col("year")))
           .when(F.col("customs_usd").isNotNull(), F.lit(NO_CUSTOMS))
           .otherwise(F.format_string(NO_LINE, F.col("year"))))
    ratio = F.coalesce(F.col("census_ratio"), F.col("partner_fob_to_cif"))
    return (rows.withColumn("fob_to_cif", ratio)
            .withColumn("basis", F.when(census, "census").when(partner, "partner").otherwise(""))
            .withColumn("reason", F.concat(why, F.when(~census & ~partner, F.lit(NO_TOTAL)).otherwise(F.lit(""))))
            .withColumn("value_fob_usd", F.col("value_usd") * F.col("fob_to_cif"))
            .select("partner", "year", "hs6", "value_usd", F.col("customs_usd").alias("census_customs_usd"),
                    F.col("charges_usd").alias("census_charges_usd"), F.col("cif_usd").alias("census_cif_usd"),
                    "fob_to_cif", "partner_fob_to_cif", "basis", "reason", "value_fob_usd")
            .orderBy("partner", "hs6"))


def read_charges(spark, base):
    """census/charges_hts10.csv under `base` as a DataFrame; an empty one when the file is missing (every code then
    takes its partner's ratio, with the reason)."""
    path = base / "census" / "charges_hts10.csv"
    if not path.exists():
        return spark.createDataFrame([], CHARGES_SCHEMA)
    return spark.read.csv(str(path), header=True, schema=CHARGES_SCHEMA)


def read_frame(spark, path):
    """freight_by_code.csv (written by this job) as a DataFrame partner, year, hs6, fob_to_cif, basis for the jobs
    that scale to FOB; None when the file is missing (they then take the partner's ratio)."""
    if not path.exists():
        return None
    return (spark.read.csv(str(path), header=True, schema=", ".join(
        "%s %s" % (name, "int" if name == "year" else "double" if name.endswith(("usd", "cif")) else "string")
        for name in FIELDS)).select("partner", "year", "hs6", "fob_to_cif", "basis"))


def _number(value, pattern):
    return "" if value is None else pattern % value


def write(rows, path):
    """Write collected Rows of FIELDS as one CSV; a ratio is written to 12 decimals, dollars to the cent."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        out = csv.writer(handle, lineterminator="\n")
        out.writerow(FIELDS)
        for r in rows:
            out.writerow([r.partner, r.year, r.hs6, "%.2f" % r.value_usd, _number(r.census_customs_usd, "%d"),
                          _number(r.census_charges_usd, "%d"), _number(r.census_cif_usd, "%d"),
                          _number(r.fob_to_cif, "%.12f"), _number(r.partner_fob_to_cif, "%.12f"), r.basis, r.reason,
                          _number(r.value_fob_usd, "%.2f")])


def run(spark, store, base, partners=None):
    """The job over the files under `base` (the trade of `partners` only, when given): writes
    comtrade/freight_by_code.csv."""
    from .covered_shares import read_trade
    from .ordinary_rates import basis_frame
    folder = comtrade_folder(base)
    trade = read_trade(spark, folder / "partners", partners).select("partner", "year", "hs6", "value_usd")
    rows = freight_by_code(trade, read_charges(spark, base), basis_frame(spark, folder / "totals.csv")).collect()
    write(rows, folder / "freight_by_code.csv")
    census = sum(1 for r in rows if r.basis == "census")
    return "%d codes, %d with their own ratio from Census's charges and %d on the partner's, written to %s" % (
        len(rows), census, len(rows) - census, folder / "freight_by_code.csv")


def main(argv=()):
    from ..store import Store
    from .covered_shares import session
    (base, partners), store, spark = arguments(argv), Store(), session("freight_by_code")
    try:
        print(run(spark, store, base, partners))
    finally:
        spark.stop()


if __name__ == "__main__":
    main(sys.argv[1:])
