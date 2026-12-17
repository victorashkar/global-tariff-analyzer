"""Covered shares of note 52's lists by 10-digit line, where Census gives the lines: a PySpark step after covered_shares.

    python -m tariffatlas.spark.covered_shares_hts10 [--base DIR] [--chapters 01-97]
                                        after covered_shares; writes DIR/comtrade/covered_share_codes.csv and rewrites
                                        the rows of DIR/comtrade/covered_shares.csv of the partners it has lines for

covered_shares.py splits each 6-digit code's trade evenly over its 8-digit subheadings, since Comtrade gives trade by
code only. For Canada and Mexico, Census gives every month's imports by 10-digit number, and the latest 12 months are
kept in every chapter (census.ALL_CHAPTERS, DIR/census/usmca_monthly_hts10_all/YYYY-MM.csv, written by
scripts/refresh.py census_hts10_all). This step measures note 52's lists on those lines, so that the covered share
of the two largest partners rests on what they sold line by line, not on an assumed even split:

- Each line of the latest MONTHS months held, in the chapters chosen (--chapters, the Databricks job parameter
  `line_chapters`; all 97 by default), is on a list when an entry lifting the partner's country-wide heading is ''
  or the first 2, 4, 6 or 8 digits of its number (the rule of covered_shares.py, applied to the line's own
  subheading), or an entry of 10 digits is its number (the eight entries of note 52 that name a single line, which
  trade by code cannot see; the USMCA claims read the same mark, on_note52 of the dbt model int_usmca_hts10_lines).
- A code's listed share is the dollars of its listed lines over the dollars of all its lines (and its conditional
  share the same for the lines only a list with a condition holds), where its lines add up to more than $0.
- That share is set on the code's Comtrade dollars in place of the even split; every other code keeps the even split.
  Each code is marked by its basis, '10-digit lines' or 'even split', and so is each product group (by whether any
  of its codes was measured by line, lines_usd being their Comtrade dollars).

    even split  share = listed subheadings / subheadings          (each subheading counts the same)
    by line     share = dollars of listed lines / dollars of lines  (each line counts by its trade)

The two differ where the listed and unlisted lines of a code differ in size. The dbt model int_note52_code_shares
gives the same line shares from the same files on Census's codes (a dbt test holds the two together within a cent).
"""
import csv
import sys
from pathlib import Path

from ..sources import census
from . import arguments, comtrade_folder
from .covered_shares import EVEN, FIELDS, LINES, even_shares, group_totals, latest_trade, mark

MONTHS = 12   # the latest 12 months, the window the country, diversion and every-origin scenarios read claims over
LINE_SCHEMA = ("year int, month int, partner string, hts10 string, program string, rate_provision string, "
               "kind string, value_usd double, dutiable_usd double, duty_usd double")
CODE_FIELDS = ("partner", "year", "heading", "hs6", "basis", "imports_usd", "subheadings", "listed_subheadings",
               "even_listed_share", "lines", "line_usd", "line_listed_usd", "line_listed_share", "listed_share",
               "conditional_share", "first_month", "last_month")


def latest_lines(lines, months=MONTHS, chapters=census.ALL_CHAPTERS):
    """partner, hts10, value_usd, first_month, last_month: each line's dollars over the latest `months` months held,
    in `chapters` (two-digit text)."""
    from pyspark.sql import functions as F
    stamped = lines.withColumn("stamp", F.col("year") * 12 + F.col("month") - 1)
    last = stamped.agg(F.max("stamp").alias("last"))
    kept = (stamped.crossJoin(last).where(F.col("stamp") > F.col("last") - months)
            .where(F.substring("hts10", 1, 2).isin(*chapters)))

    def month(stamp):
        return F.format_string("%d-%02d", (stamp / 12).cast("int"), (stamp % 12 + 1).cast("int"))
    return kept.groupBy("partner", "hts10").agg(
        F.sum("value_usd").alias("value_usd"),
        month(F.min("last") - months + 1).alias("first_month"), month(F.max("last")).alias("last_month"))


def line_shares(lines, headings, lists, months=MONTHS, chapters=census.ALL_CHAPTERS, single_lines=None):
    """partner, heading, hs6, lines, line_usd, line_listed_usd, line_conditional_usd, first_month, last_month: each
    code's lines over the latest `months` months in `chapters`, marked on or off the lists lifting the partner's
    heading (`lists`, entries down to 8 digits, and `single_lines`, the entries of 10 digits, matched to the whole
    number)."""
    from pyspark.sql import functions as F
    held = (latest_lines(lines, months, chapters).join(headings, "partner")
            .withColumn("hs6", F.substring("hts10", 1, 6)).withColumn("sub8", F.substring("hts10", 1, 8)))
    keys = ["partner", "heading", "hs6", "hts10", "value_usd", "first_month", "last_month"]
    entries = lists if single_lines is None else lists.unionByName(single_lines)
    marked = mark(held, entries, "sub8", keys, line="hts10")
    return marked.groupBy("partner", "heading", "hs6", "first_month", "last_month").agg(
        F.count("hts10").alias("lines"),
        F.sum("value_usd").alias("line_usd"),
        F.sum(F.col("value_usd") * F.col("listed")).alias("line_listed_usd"),
        F.sum(F.when(F.col("listed") == 1, 0.0).otherwise(F.col("value_usd") * F.col("conditional")))
         .alias("line_conditional_usd"))


def covered_shares_hts10(trade, headings, lists, subheadings, groups, lines, months=MONTHS,
                         chapters=census.ALL_CHAPTERS, single_lines=None):
    """(codes, groups): CODE_FIELDS for every traded code of the partners `lines` holds, and covered_shares.FIELDS
    for their product groups, each code taking its line share where its lines add up to more than $0.

    trade, headings, lists, subheadings, groups  as covered_shares.covered_shares
    lines         Census's monthly imports by 10-digit number (LINE_SCHEMA)
    chapters      the chapters read by line (two-digit text); codes of other chapters keep the even split
    single_lines  heading, hts_prefix, condition_text of the list entries of 10 digits (tariff_book.lifted_lines);
                  None leaves them out, as the even split must
    """
    from pyspark.sql import functions as F
    by_line = line_shares(lines, headings, lists, months, chapters, single_lines)
    traded = latest_trade(trade, headings).join(by_line.select("partner").distinct(), "partner")
    even = even_shares(traded.select("heading", "hs6").distinct(), lists, subheadings).select(
        "heading", "hs6", "subheadings", "listed_subheadings", F.col("listed_share").alias("even_listed_share"),
        F.col("conditional_share").alias("even_conditional_share"))
    window = by_line.select("partner", "first_month", "last_month").distinct()
    by_line = by_line.drop("first_month", "last_month")
    on_lines = F.coalesce(F.col("line_usd"), F.lit(0.0)) > 0
    codes = (traded.join(even, ["heading", "hs6"], "left").join(by_line, ["partner", "heading", "hs6"], "left")
             .join(window, "partner")
             .fillna(0, ["subheadings", "listed_subheadings", "lines"])
             .fillna(0.0, ["even_listed_share", "even_conditional_share", "line_usd", "line_listed_usd",
                           "line_conditional_usd"])
             .withColumn("basis", F.when(on_lines, F.lit(LINES)).otherwise(F.lit(EVEN)))
             .withColumn("line_listed_share",
                         F.when(on_lines, F.col("line_listed_usd") / F.col("line_usd")))
             .withColumn("listed_share", F.when(on_lines, F.col("line_listed_share"))
                         .otherwise(F.col("even_listed_share")))
             .withColumn("conditional_share", F.when(on_lines, F.col("line_conditional_usd") / F.col("line_usd"))
                         .otherwise(F.col("even_conditional_share")))
             .withColumnRenamed("value_usd", "imports_usd"))
    totals = group_totals(codes.withColumnRenamed("imports_usd", "value_usd"), groups)
    return codes.orderBy("partner", "hs6").select(*CODE_FIELDS), totals


def read_lines(spark, base):
    """Census's monthly imports by 10-digit number in every chapter under base/census/usmca_monthly_hts10_all/, or
    None without a file."""
    files = sorted((Path(base) / "census" / census.HTS10_ALL_FOLDER).glob("*.csv"))
    return spark.read.csv([str(p) for p in files], header=True, schema=LINE_SCHEMA) if files else None


def group_row(r):
    """A row of covered_shares.csv, formatted as covered_shares.write formats it."""
    return {"partner": r.partner, "year": str(r.year), "heading": r.heading, "product_group": r.product_group,
            "imports_usd": "%.2f" % r.imports_usd, "listed_usd": "%.2f" % r.listed_usd,
            "conditional_usd": "%.2f" % r.conditional_usd, "covered_share": "%.9f" % r.covered_share,
            "covered_share_if_conditions_met": "%.9f" % r.covered_share_if_conditions_met, "basis": r.basis,
            "lines_usd": "%.2f" % r.lines_usd}


def rewrite_groups(rows, path):
    """covered_shares.csv with the rows of the partners of `rows` in place of the ones covered_shares wrote, the
    others as they were, sorted by partner as before."""
    with path.open(newline="", encoding="utf-8") as handle:
        kept = list(csv.DictReader(handle))
    new = {}
    for r in rows:
        new.setdefault(r.partner, []).append(group_row(r))
    out, done = [], set()
    for row in kept:
        partner = row["partner"]
        if partner in new:
            if partner not in done:
                out.extend(new[partner])
                done.add(partner)
            continue
        out.append({f: row.get(f, "") for f in FIELDS})
    for partner in sorted(set(new) - done):
        out.extend(new[partner])
    out.sort(key=lambda row: row["partner"])  # stable: each partner's groups keep their order
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(out)


def write_codes(rows, path):
    def share(x):
        return "" if x is None else "%.9f" % x
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        out = csv.writer(handle, lineterminator="\n")
        out.writerow(CODE_FIELDS)
        for r in rows:
            out.writerow([r.partner, r.year, r.heading, r.hs6, r.basis, "%.2f" % r.imports_usd, r.subheadings,
                          r.listed_subheadings, share(r.even_listed_share), r.lines, "%.0f" % r.line_usd,
                          "%.0f" % r.line_listed_usd, share(r.line_listed_share), share(r.listed_share),
                          share(r.conditional_share), r.first_month, r.last_month])


def options(argv=()):
    """The keyword arguments of run() beyond the common ones: {"chapters": ...} from --chapters, when given."""
    from . import chapters_argument
    chapters = chapters_argument(argv)
    return {"chapters": chapters} if chapters else {}


def run(spark, store, base, partners=None, chapters=None):
    """The step over the files under `base` (the partners of `partners` only, when given, and the chapters of
    `chapters`, every one by default): writes comtrade/covered_share_codes.csv and rewrites those partners' rows of
    comtrade/covered_shares.csv, which covered_shares must have written first."""
    from .covered_shares import inputs
    folder = comtrade_folder(base)
    path = folder / "covered_shares.csv"
    if not path.exists():
        raise FileNotFoundError("%s: run covered_shares first" % path)
    lines = read_lines(spark, base)
    if lines is None:
        return "no 10-digit lines under %s: %s left as covered_shares wrote it" % (Path(base) / "census", path)
    if partners:
        lines = lines.where(lines.partner.isin(*partners))
    chapters = tuple(chapters or census.ALL_CHAPTERS)
    single_lines = spark.createDataFrame(store.book.lifted_lines() or [],
                                         "heading string, hts_prefix string, condition_text string")
    codes, groups = covered_shares_hts10(*inputs(spark, store, folder / "partners", partners), lines,
                                         chapters=chapters, single_lines=single_lines)
    code_rows, group_rows = codes.collect(), groups.collect()
    write_codes(code_rows, folder / "covered_share_codes.csv")
    rewrite_groups(group_rows, path)
    measured = sum(1 for r in code_rows if r.basis == LINES)
    window = sorted({(r.first_month, r.last_month) for r in code_rows})
    return "%d codes of %s, %d measured by 10-digit line in %d chapters (%s), written to %s; their %d product " \
           "groups rewritten in %s" % (len(code_rows), ", ".join(sorted({r.partner for r in code_rows})) or
                                       "no partner", measured, len(chapters),
                                       ", ".join("%s to %s" % w for w in window), folder / "covered_share_codes.csv",
                                       len(group_rows), path)


def main(argv=()):
    from ..store import Store
    from .covered_shares import session
    (base, partners), store, spark = arguments(argv), Store(), session("covered_shares_hts10")
    try:
        print(run(spark, store, base, partners, **options(argv)))
    finally:
        spark.stop()


if __name__ == "__main__":
    main(sys.argv[1:])
