"""Ad valorem equivalents of the bound duties set per 100 kg (Switzerland's), line by line, from US unit values.

    python -m tariffatlas.spark.bound_unit_aves [--base DIR] [--partners CHE]
        reads DIR/wto/bound_lines.csv, DIR/wto/bound_places.csv, DIR/wto/bound_editions.csv,
        DIR/wto/us_exports_bound_weights.csv, DIR/wto/bound_exchange_rates.csv, DIR/hs/hs6_codes.csv and the dbt seed
        warehouse/seeds/hs_correlations.csv; writes DIR/wto/bound_unit_aves.csv

The rules are those of tariffatlas/bound_unit_aves.py (its docstring has them with TN/MA/20's paragraphs): each code
US exports go to Switzerland under (HS2022) is put on the Schedule's lines as the job bound_rates puts it (printed
directly, or through the WCO's correlation from one printed code; a code several printed codes merged into has no
single line and is left out), and every line bound per 100 kg gets

    unit_value_per_100kg  100 x dollars / net kg: the code's own reported weight on at least $7,500 (basis
                          'reported'), else its 4-digit heading's over the codes with a reported weight ('heading',
                          TN/MA/20 paragraph 13(b)), else the code's own estimated weight ('estimated')
    ave                   100 x francs per 100 kg / (unit_value_per_100kg x francs per dollar)

So 8.00 Fr./100 kg brut on goods at $400 per 100 kg, at 0.8 francs a dollar, is 100 x 8 / (400 x 0.8) = 2.5%. A line
with no weight at all keeps its row with no AVE and the reason 'no weight'. The dbt model int_bound_unit_aves takes the
same steps; the test int_bound_unit_aves_match_the_spark_job holds it to this file within a cent (the unit value) and
0.01 points (the AVE).
"""
import sys
from pathlib import Path

from . import arguments
from .. import bound_unit_aves as rules
from .bound_rates import EDITION_SCHEMA, LINE_SCHEMA, PLACE_SCHEMA, chains, trade_lines

WEIGHT_SCHEMA = "partner string, year int, hs6 string, value_usd double, net_wgt_kg double, net_wgt_estimated string"
RATE_SCHEMA = "place string, currency string, year int, national_per_usd double, source string"
CODE_SCHEMA = "edition string, hs6 string"


def unit_aves(lines, places, weights, rates, editions, chained):
    """A DataFrame with the columns of rules.FIELDS, one row per line bound per 100 kg that US exports fall on.

    lines     the Schedules' tariff lines (bound_rates.LINE_SCHEMA)
    places    schedule, place: only the places of rules.UNIT_SCHEDULES are read
    weights   partner, year, hs6, value_usd, net_wgt_kg, net_wgt_estimated ('true' or 'false')
    rates     place, currency, year, national_per_usd
    editions, chained   as for bound_rates.trade_lines
    """
    from pyspark.sql import functions as F
    places = places.where(F.col("schedule").isin(*rules.UNIT_SCHEDULES))
    lines = lines.where(F.col("schedule").isin(*rules.UNIT_SCHEDULES))
    weights = weights.where(F.col("value_usd") > 0)
    exports = weights.select("partner", "year", "hs6", "value_usd")
    placed = (trade_lines(lines, places, exports, editions, chained)
              .where(F.col("matched").isin("direct", "correlation") & F.col("line").isNotNull())
              .select("place", "hs6", "line", "matched"))
    duty = F.coalesce(*[F.when((F.col("schedule") == code) & F.col("bound_text").rlike(spec["text"]),
                               F.regexp_extract("bound_text", spec["text"], 1).cast("double"))
                        for code, spec in rules.UNIT_SCHEDULES.items()], F.lit(None).cast("double"))
    currency = F.coalesce(*[F.when(F.col("place") == spec["place"], F.lit(spec["currency"]))
                            for spec in rules.UNIT_SCHEDULES.values()], F.lit(None).cast("string"))
    per_100kg = (lines.dropDuplicates(["schedule", "line"]).join(F.broadcast(places), "schedule")
                 .withColumn("duty_per_100kg", duty)
                 .where(F.col("duty_per_100kg").isNotNull())
                 .select("place", "schedule", "line", "bound_text", "duty_per_100kg"))
    is_reported = ((F.coalesce(F.col("net_wgt_kg"), F.lit(0.0)) > 0) & (F.col("net_wgt_estimated") != "true")
                   & (F.col("value_usd") >= rules.THRESHOLD_USD))
    headings = (weights.where(is_reported)
                .groupBy("partner", F.substring("hs6", 1, 4).alias("hs4"))
                .agg(F.sum("value_usd").alias("heading_usd"), F.sum("net_wgt_kg").alias("heading_kg")))
    coded = (weights.withColumn("hs4", F.substring("hs6", 1, 4))
             .join(headings, ["partner", "hs4"], "left")
             .withColumn("basis", F.when(is_reported, "reported")
                         .when(F.col("heading_kg").isNotNull(), "heading")
                         .when(F.coalesce(F.col("net_wgt_kg"), F.lit(0.0)) > 0, "estimated"))
             .withColumn("unit_value_per_100kg",
                         F.when(F.col("basis") == "heading", 100 * F.col("heading_usd") / F.col("heading_kg"))
                         .when(F.col("basis").isNotNull(), 100 * F.col("value_usd") / F.col("net_wgt_kg")))
             .select(F.col("partner").alias("place"), "year", "hs6", "value_usd", "net_wgt_kg",
                     (F.col("net_wgt_estimated") == "true").alias("net_wgt_estimated"), "basis",
                     "unit_value_per_100kg"))
    out = (placed.join(per_100kg, ["place", "line"])
           .join(coded, ["place", "hs6"])
           .join(rates.select("place", "year", "currency", "national_per_usd"), ["place", "year"], "left")
           .withColumn("currency", F.coalesce("currency", currency))
           .withColumn("ave", 100 * F.col("duty_per_100kg") / (F.col("unit_value_per_100kg") *
                                                                F.col("national_per_usd")))
           .withColumn("reason", F.when(F.col("basis").isNull(), "no weight")
                       .when(F.col("national_per_usd").isNull(), "no exchange rate").otherwise(""))
           .withColumn("basis", F.coalesce("basis", F.lit(""))))
    return out.select(*rules.FIELDS).orderBy("place", "hs6", "line")


def inputs(spark, base, partners=None, correlations=None):
    """(lines, places, weights, rates, editions, chained) from the files under `base`, or None when one is missing."""
    folder = Path(base) / "wto"
    from ..paths import HS_CORRELATIONS
    seed = Path(correlations or HS_CORRELATIONS)
    needed = [folder / "bound_lines.csv", folder / "bound_places.csv", folder / "bound_editions.csv",
              folder / rules.WEIGHTS, folder / rules.RATES, Path(base) / "hs" / "hs6_codes.csv", seed]
    if not all(p.exists() for p in needed):
        return None
    lines = spark.read.csv(str(folder / "bound_lines.csv"), header=True, schema=LINE_SCHEMA, escape='"',
                           multiLine=True)
    places = spark.read.csv(str(folder / "bound_places.csv"), header=True, schema=PLACE_SCHEMA)
    if partners:
        places = places.where(places.place.isin(*partners))
    weights = spark.read.csv(str(folder / rules.WEIGHTS), header=True, schema=WEIGHT_SCHEMA)
    rates = spark.read.csv(str(folder / rules.RATES), header=True, schema=RATE_SCHEMA, escape='"')
    editions = spark.read.csv(str(folder / "bound_editions.csv"), header=True, schema=EDITION_SCHEMA, escape='"')
    codes = spark.read.csv(str(Path(base) / "hs" / "hs6_codes.csv"), header=True, schema=CODE_SCHEMA)
    pairs = spark.read.csv(str(seed), header=True, escape='"').select("from_edition", "to_edition", "from_hs6",
                                                                       "to_hs6")
    return lines, places, weights, rates, editions, chains(pairs, codes).cache()


def run(spark, store, base, partners=None):
    """The job over the files under `base` (the places of `partners` only, when given). `store` is unused; every job
    takes it."""
    found = inputs(spark, base, partners)
    path = Path(base) / "wto" / rules.OUTPUT
    if found is None:
        return "no bound lines, weights or exchange rates under %s: %s not written" % (base, path)
    rows = [r.asDict() for r in unit_aves(*found).collect()]
    rules.write(rows, path)
    counts = rules.summary(rows)
    return "%d lines bound per 100 kg with US trade written to %s: %s" % (
        len(rows), path, ", ".join("%s %d" % (k, v) for k, v in sorted(counts.items())))


def main(argv=()):
    from ..store import Store
    from .covered_shares import session
    (base, partners), store, spark = arguments(argv), Store(), session("bound_unit_aves")
    spark.conf.set("spark.sql.autoBroadcastJoinThreshold", "-1")
    try:
        print(run(spark, store, base, partners))
    finally:
        spark.stop()


if __name__ == "__main__":
    main(sys.argv[1:])
