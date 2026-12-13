"""Any number of product lists at once: every set of live lists that name a good in common, split into its exclusive
parts, per partner and WITS product group, as a PySpark job.

    python -m tariffatlas.spark.list_sets [--base DIR] [--partners CHN]   writes DIR/list_sets/parts.csv (DIR: data/)

It reads what the dbt build writes to <base>/list_sets/ (macro export_list_set_inputs) and the trade by code:

    units.csv          the split of int_list_units: which list heading names which unit (a 10-digit line, an 8-digit
                       subheading or a 6-digit code) of which 6-digit code, and the unit's weight in its code
    pair_rules.csv     int_list_pair_rules: what a good on two live lists pays (stacking_rules first, then the
                       headings' exceptions and the notes), with each heading's rate and the countries it names
    partner_rates.csv  stg_partner_list_rates: a partner's own heading on a list (Japan's car parts at 15% in all)
    <base>/comtrade/us_imports_hs6.csv   US imports by partner, year and 6-digit code (each partner's latest year),
                       the file the dbt source code_trade reads

and writes one row per set, partner, product group and exclusive part, the columns of the dbt mart list_set_overlap
but its date. The steps:

1. The sets. Each unit's live lists are collected (one Spark row per unit); every set of two or more of them whose
   pairs are all rows of the pair rules is a set, so a unit on four lists gives one set of four, four of three and
   six of two.
2. Each list of a set gets a bit in number order (1, 2, 4, 8, ...), and each unit the sum of the bits of the lists of
   the set that name it: its mask, the exclusive part it is in. A code's share in a part is the weights of its units
   with that mask; the dollars of a part are the partner's value_usd of each code times that share, summed by group.
   This is a join of units to sets and two aggregations, the same for 2 lists as for 5.
3. What a good in each part pays: the pair rules folded over the part's lists (tariffatlas/list_sets.py, fold), on
   the driver, since a set of n lists has at most 2^n - 1 parts; the partner's own rate on each list comes from a
   join of the sets to the partners every list reaches.

The dbt mart computes the same parts in SQL; the tests hold the two to the cent on every part. Spark runs in this
process with local[*] (no cluster, no account) and needs Java 17 or 21; on Databricks it is the fifth task of the
job in resources/trade_by_code_job.yml.
"""
import csv
import sys
from itertools import combinations
from pathlib import Path

from .. import list_sets
from ..countries import EU_MEMBERS
from . import arguments

FIELDS = ("list_set", "lists", "partner", "year", "product_group", "mask", "part", "part_lists", "imports_usd",
          "union_usd", "part_usd", "part_share", "codes", "on_part", "charged_headings", "one_of", "cap_heading",
          "part_points")
INPUTS = "list_sets"
OUT = "parts.csv"


def folder(base):
    return Path(base) / INPUTS


def read_csv(path):
    with Path(path).open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def sets_of(unit_lists, rules):
    """{list_set: headings} of every set of two or more lists one unit is named by, each of whose pairs is a key of
    rules. unit_lists: the sorted headings naming each unit."""
    out = {}
    for headings in unit_lists:
        for n in range(2, len(headings) + 1):
            for chosen in combinations(headings, n):
                if all(pair in rules for pair in combinations(chosen, 2)):
                    out[" ".join(chosen)] = chosen
    return out


def reaches(countries, partner):
    """Whether a heading's countries reach a partner, as the dbt macro reaches: none named reaches every partner,
    'EU' each member nation."""
    named = countries.split()
    return not named or partner in named or ("EU" in named and partner in EU_MEMBERS)


def list_set_parts(spark, units, rules, partner_rates, trade, groups):
    """[dict of FIELDS], sorted by set, partner, group's first chapter and part.

    units          DataFrame heading, hs6, unit, weight
    rules          [dict] of pair_rules.csv
    partner_rates  [dict] of partner_rates.csv
    trade          DataFrame partner, year, hs6, value_usd
    groups         [(first chapter, last chapter, product group)]
    """
    from pyspark.sql import functions as F

    rule_of = {(r["heading_a"], r["heading_b"]): r["on_both"] for r in rules}
    live = {}
    for r in rules:
        for side in "ab":
            live[r["heading_" + side]] = (r["rate_kind_" + side], float(r["points_" + side]), r["countries_" + side])

    units = units.where(F.col("heading").isin(sorted(live))).select("heading", "hs6", "unit", "weight").distinct()
    # 1. The sets: each unit's lists, collected once per distinct combination.
    unit_lists = [tuple(r.headings) for r in units.groupBy("unit")
                  .agg(F.array_sort(F.collect_set("heading")).alias("headings"))
                  .where(F.size("headings") >= 2).select("headings").distinct().collect()]
    sets = sets_of(unit_lists, rule_of)
    if not sets:
        return []
    members = spark.createDataFrame(
        [(name, len(headings), h, 1 << i) for name, headings in sorted(sets.items()) for i, h in enumerate(headings)],
        "list_set string, lists int, heading string, bit int")

    # 2. Each unit's mask over each set, and each code's share in each part.
    unit_masks = (units.join(F.broadcast(members), "heading")
                  .groupBy("list_set", "hs6", "unit").agg(F.max("weight").alias("weight"), F.sum("bit").alias("mask")))
    code_parts = unit_masks.groupBy("list_set", "hs6", "mask").agg(F.sum("weight").alias("share"))
    code_union = unit_masks.groupBy("list_set", "hs6").agg(F.sum("weight").alias("share"))

    # 3. What a good in each part pays: the pair rules folded on the driver.
    part_rules = {}
    for r in code_parts.select("list_set", "mask").distinct().collect():
        part = list_sets.members(r.mask, sets[r.list_set])
        part_rules[r.list_set, r.mask] = dict(list_sets.fold(part, rule_of), part=part)

    # The partners every list of a set reaches, and the rate each is charged on each list.
    latest = trade.groupBy("partner").agg(F.max("year").alias("year"))
    trade = trade.join(latest, ["partner", "year"])
    own = {(r["heading"], r["partner"]): (r["rate_kind"], float(r["points"])) for r in partner_rates}
    partners = sorted((r.partner, r.year) for r in latest.collect())
    rates = {}
    for name, headings in sets.items():
        for partner, year in partners:
            if all(reaches(live[h][2], partner) for h in headings):
                rates[name, partner] = (year, {h: own.get((h, partner), live[h][:2]) for h in headings})
    if not rates:
        return []
    set_partners = spark.createDataFrame([(name, partner, year) for (name, partner), (year, _) in sorted(rates.items())],
                                         "list_set string, partner string, year int")

    chapter_groups = spark.createDataFrame(list(groups), "first_chapter string, last_chapter string, product_group string")
    grouped = (trade.withColumn("chapter", F.substring("hs6", 1, 2))
               .join(F.broadcast(chapter_groups),
                     (F.col("chapter") >= F.col("first_chapter")) & (F.col("chapter") <= F.col("last_chapter"))))
    imports = {(r.partner, r.product_group): r.imports_usd for r in grouped.groupBy("partner", "product_group")
               .agg(F.sum("value_usd").alias("imports_usd")).collect()}
    reached = grouped.join(F.broadcast(set_partners), ["partner", "year"])
    union = {(r.list_set, r.partner, r.product_group): r.union_usd for r in reached
             .join(code_union, ["list_set", "hs6"])
             .groupBy("list_set", "partner", "product_group")
             .agg(F.sum(F.col("value_usd") * F.col("share")).alias("union_usd")).collect()}
    parts = (reached.join(code_parts, ["list_set", "hs6"])
             .groupBy("list_set", "partner", "year", "product_group", "first_chapter", "mask")
             .agg(F.sum(F.col("value_usd") * F.col("share")).alias("part_usd"),
                  F.countDistinct(F.when(F.col("share") > 0, F.col("hs6"))).alias("codes"))
             .collect())

    out = []
    for r in parts:
        total, whole = imports[r.partner, r.product_group], union[r.list_set, r.partner, r.product_group]
        if not (total > 0 and whole > 0):
            continue
        rule = part_rules[r.list_set, r.mask]
        out.append({"list_set": r.list_set, "lists": len(sets[r.list_set]), "partner": r.partner, "year": r.year,
                    "product_group": r.product_group, "first_chapter": r.first_chapter, "mask": r.mask,
                    "part": " ".join(rule["part"]), "part_lists": len(rule["part"]),
                    "imports_usd": round(total, 2), "union_usd": round(whole, 2),
                    "part_usd": round(r.part_usd, 2) + 0.0, "part_share": round(r.part_usd / total, 9) + 0.0,
                    "codes": r.codes, "on_part": rule["on_part"], "charged_headings": " ".join(rule["charged"]),
                    "one_of": " ".join(rule["one_of"]), "cap_heading": rule["cap_heading"],
                    "part_points": fixed_points(rule, rates[r.list_set, r.partner][1])})
    out.sort(key=lambda row: (row["list_set"], row["partner"], row.pop("first_chapter"), row["mask"]))
    return out


def fixed_points(rule, rates):
    """A part's points above column 1 where they do not depend on the column 1 rate, as the mart's part_points: every
    list charged additive, no cap, a mutually exclusive pair of equal points, the part settled; else None."""
    charged = [rates[h] for h in rule["charged"]]
    pair = [rates[h][1] for h in rule["one_of"]]
    if (rule["on_part"] == "not settled" or rule["cap_heading"] or any(kind != "additive" for kind, _ in charged)
            or (pair and pair[0] != pair[1])):
        return None
    return list_sets.points(rule, {h: rates[h][1] for h in rule["part"]})


def write(rows, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        out = csv.writer(handle, lineterminator="\n")
        out.writerow(FIELDS)
        for r in rows:
            out.writerow(["" if r[f] is None else r[f] for f in FIELDS])


def inputs(spark, store, base, partners=None):
    """(units, rules, partner_rates, trade, groups) from <base>/list_sets/, <base>/comtrade/us_imports_hs6.csv and
    the tariff book's WITS groups."""
    from pyspark.sql import functions as F
    units = spark.read.csv(str(folder(base) / "units.csv"), header=True,
                           schema="heading string, hs6 string, unit string, weight double")
    trade = spark.read.csv(str(Path(base) / "comtrade" / "us_imports_hs6.csv"), header=True,
                           schema="partner string, year int, hs6 string, value_usd double")
    if partners:
        trade = trade.where(F.col("partner").isin(list(partners)))
    return (units, read_csv(folder(base) / "pair_rules.csv"), read_csv(folder(base) / "partner_rates.csv"), trade,
            store.book.wits_groups())


def run(spark, store, base, partners=None):
    """The job over the inputs under `base`, writing base/list_sets/parts.csv."""
    path = folder(base) / OUT
    rows = list_set_parts(spark, *inputs(spark, store, base, partners))
    write(rows, path)
    return "%d parts of %d sets for %d partners written to %s" % (
        len(rows), len({r["list_set"] for r in rows}), len({r["partner"] for r in rows}), path)


def main(argv=()):
    from ..store import Store
    from .covered_shares import session
    (base, partners), store, spark = arguments(argv), Store(), session("list_sets")
    try:
        print(run(spark, store, base, partners))
    finally:
        spark.stop()


if __name__ == "__main__":
    main(sys.argv[1:])
