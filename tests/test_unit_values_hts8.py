"""Ad valorem equivalents by 8-digit subheading from Census's 10-digit quantities: the rate's parts and Census's
units, the reader on real lines, a small schedule worked by hand in Spark and in SQLite (barrels and proof liters
included, and the lines that have no AVE with their reasons), three stored subheadings worked by hand from the
Census quantities, the job against the SQLite query on every stored line, and the committed files."""
import csv
import filecmp
import os
import shutil
import subprocess
import sys
import zipfile

import pytest

from tariffatlas import unit_rates
from tariffatlas.paths import DATA, ROOT
from tariffatlas.sources import census
from tariffatlas.tariff_book import TariffBook, digits

from test_ordinary_rates import RELEASE, java_runs, line, spark  # noqa: F401  (the shared Spark session)

SAMPLES = ROOT / "tests" / "data" / "census" / "units"
STORED = DATA / "census" / "imports_hts10_units.csv"

GROUPS = [("01", "05", "Animal"), ("06", "15", "Vegetable"), ("16", "24", "Food Products"), ("27", "27", "Fuels"),
          ("64", "67", "Footwear")]
SCHEDULE = [line("0409.00.00", "1.9¢/kg"),
            line("0709.99.05", "30.9¢/kg + 14.9%"), line("0709.99.10", "11.3%"),
            line("2204.30.00", "4.4¢/liter + 31.4¢/pf. liter"),
            line("2207.10.30", "18.9¢/pf.liter"),
            line("2208.90.80", "21.1¢/pf.liter"),
            line("2709.00.10", "5.25¢/bbl"), line("2709.00.20", "10.5¢/bbl"),
            line("2710.19.30", "84¢/bbl"),
            line("6403.99.60", "90¢/pr. + 20%")]
# Comtrade: partner, year, hs6, value (the trade weights, split evenly over each code's subheadings).
TRADE = [("AAA", 2023, "040900", 900.0), ("AAA", 2023, "070999", 600.0), ("AAA", 2023, "220430", 500.0),
         ("AAA", 2023, "220710", 400.0), ("AAA", 2023, "220890", 1000.0), ("AAA", 2023, "270900", 2000.0),
         ("AAA", 2023, "271019", 300.0), ("AAA", 2023, "640399", 600.0)]
# Census: partner, year, 10-digit number, unit 1, quantity 1, unit 2, quantity 2, value.
CENSUS = [("AAA", 2025, "0709990500", "KG", 400.0, "", 0.0, 1000.0),
          ("AAA", 2025, "0709990590", "KG", 0.0, "", 0.0, 500.0),      # no quantity: left out of the unit value
          ("AAA", 2025, "0709991000", "KG", 50.0, "", 0.0, 9999.0),     # 0709.99.10 is ad valorem: not listed
          ("AAA", 2025, "2204300000", "L", 1000.0, "PFL", 200.0, 2000.0),
          ("AAA", 2025, "2207103000", "L", 800.0, "", 0.0, 600.0),
          ("AAA", 2025, "2208908010", "PFL", 100.0, "", 0.0, 900.0),
          ("AAA", 2025, "2208908020", "PFL", 50.0, "", 0.0, 300.0),
          ("AAA", 2025, "2709001000", "BBL", 1000.0, "", 0.0, 60000.0),
          ("AAA", 2025, "2709002090", "L", 158987.294928, "", 0.0, 70000.0),
          ("AAA", 2025, "2710193080", "KG", 5000.0, "", 0.0, 4000.0),
          ("AAA", 2025, "6403996075", "PRS", 100.0, "", 0.0, 2000.0),
          ("BBB", 2025, "2208908010", "PFL", 1.0, "", 0.0, 1000000.0)]  # another partner: never mixed in

# Worked by hand. Over the 10-digit lines of the subheading that have a quantity in the rate's unit:
# unit value = value / quantity, AVE = (amount x quantity [+ amount 2 x quantity 2]) / value x 100 + percentage.
#
#   0709.99.05  30.9¢/kg + 14.9%   one line of 400 kg for $1,000 (the line of $500 has no kg and is left out):
#                                  $2.50 a kg; 0.309 / 2.50 x 100 + 14.9 = 12.36 + 14.9 = 27.26%
#   2204.30.00  4.4¢/liter + 31.4¢/pf. liter   1,000 liters and 200 proof liters for $2,000:
#                                  duty 0.044 x 1,000 + 0.314 x 200 = 44 + 62.8 = $106.80; 106.80 / 2,000 = 5.34%
#                                  (unit value $2.00 a liter)
#   2208.90.80  21.1¢/pf.liter     two lines, 100 + 50 = 150 proof liters for $900 + $300 = $1,200:
#                                  $8.00 a proof liter; 0.211 / 8 x 100 = 2.6375%
#   2709.00.10  5.25¢/bbl          1,000 barrels for $60,000: $60 a barrel; 0.0525 / 60 x 100 = 0.0875%
#   2709.00.20  10.5¢/bbl          158,987.294928 liters = 1,000 barrels of 158.987294928 liters (42 US gallons):
#                                  $70 a barrel; 0.105 / 70 x 100 = 0.15%
HAND = {"07099905": (2.5, 27.26), "22043000": (2.0, 5.34), "22089080": (8.0, 2.6375), "27090010": (60.0, 0.0875),
        "27090020": (70.0, 0.15)}
WHY = {"04090000": "Census records no imports of this subheading from this partner in 2025",
       "22071030": "the rate is per proof liter but Census reports this subheading in L; the stored files state no "
                   "alcohol strength to turn liters into proof liters",
       "27101930": "the rate is per barrel but Census reports this subheading in KG; the stored files state no "
                   "density to turn kilograms into barrels",
       "64039960": unit_rates.NOT_PER_CENSUS_UNIT}
# The group averages with AVE by subheading, by hand (the trade weights are Comtrade's):
#
# Vegetable: 0709.99.10 11.3% ($300) and 0709.99.05's AVE 27.26% ($300):
#   simple = (11.3 + 27.26) / 2 = 19.28%; weighted = (300 x 11.3 + 300 x 27.26) / 600 = 19.28%
# Food Products: no ad valorem line; 2204.30.00 5.34% ($500), 2208.90.80 2.6375% ($1,000), 2207.10.30 none:
#   simple = (5.34 + 2.6375) / 2 = 3.98875%; weighted = (500 x 5.34 + 1,000 x 2.6375) / 1,500 = 5,307.5 / 1,500
#   = 3.538333%
# Fuels: 2709.00.10 0.0875% ($1,000) and 2709.00.20 0.15% ($1,000); 2710.19.30 none:
#   simple = weighted = (0.0875 + 0.15) / 2 = 0.11875%
# Animal and Footwear: no AVE and no ad valorem line, so no average.
AVERAGES = {"Animal": (None, None, 0.0, 0), "Vegetable": (19.28, 19.28, 300.0, 1),
            "Food Products": (3.98875, 3.538333, 1500.0, 2), "Fuels": (0.11875, 0.11875, 2000.0, 2),
            "Footwear": (None, None, 0.0, 0)}


# -- The rate's parts and Census's units ---------------------------------------

@pytest.mark.parametrize("text, parts, percent", [
    ("10.5¢/bbl", [("bbl", 0.105)], 0.0), ("23.7¢/pf.liter", [("pf.liter", 0.237)], 0.0),
    ("4.4¢/liter + 31.4¢/pf. liter", [("liter", 0.044), ("pf.liter", 0.314)], 0.0),
    ("3.1¢/liter + 22.1¢/pf. liter on ethyl alcohol content", [("liter", 0.031), ("pf.liter", 0.221)], 0.0),
    ("$1.035/kg + 17%", [("kg", 1.035)], 17.0), ("2¢ each + 5.1%", [("each", 0.02)], 5.1),
    ("2.8¢/doz.", [("doz.", 0.028)], 0.0), ("0.2¢/liter", [("liter", 0.002)], 0.0)])
def test_rates_per_barrel_proof_liter_and_of_two_amounts_are_read(text, parts, percent):
    found = unit_rates.census_rate_parts(text)
    assert found["reason"] == "" and found["ad_valorem"] == percent
    assert [u for u, _ in found["parts"]] == [u for u, _ in parts]
    assert [d for _, d in found["parts"]] == pytest.approx([d for _, d in parts])


@pytest.mark.parametrize("text, reason", [
    ("90¢/pr. + 20%", unit_rates.NOT_PER_CENSUS_UNIT), ("3.7¢/kg on drained weight", unit_rates.CENSUS_PART_REASON),
    ("13.5¢/kg + 6.3% + 1.9¢/article", unit_rates.NOT_PER_CENSUS_UNIT),
    ("The rate applicable to the natural juice in heading 2009", unit_rates.NOT_PER_CENSUS_UNIT)])
def test_other_forms_are_not_converted_and_say_why(text, reason):
    assert unit_rates.census_rate_parts(text) == {"parts": [], "ad_valorem": None, "reason": reason}


def test_a_census_unit_measures_a_rate_only_by_a_fixed_number():
    assert unit_rates.LITERS_PER_BARREL == pytest.approx(158.987294928)
    assert unit_rates.census_factor("bbl", "L", "") == (1, pytest.approx(1 / 158.987294928))
    assert unit_rates.census_factor("kg", "DOZ", "KG") == (2, 1.0)
    assert unit_rates.census_factor("doz.", "NO", "") == (1, pytest.approx(1 / 12))
    assert unit_rates.census_factor("pf.liter", "L", "") == (None, None)
    assert unit_rates.census_reason("each", ["PCS"]) == "the rate is per item but Census reports this subheading in PCS"


# -- The reader, on real lines of the December 2025 file ----------------------

def zipped(tmp_path):
    archive = tmp_path / "IMDB2512.ZIP"
    with zipfile.ZipFile(archive, "w") as handle:
        handle.writestr("IMP_DETL.txt", (SAMPLES / "imp_detl_2512_units_sample.txt").read_bytes())
        handle.writestr("CONCORD.txt", (SAMPLES / "concord_units_sample.txt").read_bytes())
        handle.writestr("COUNTRY.txt", (SAMPLES / "country_sample.txt").read_bytes())
    return archive


def stored_rows():
    with STORED.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def test_the_reader_adds_up_districts_and_programs_to_the_stored_10_digit_rows(tmp_path):
    """tests/data/census/units/ holds every Mexican line of 2204.21.80, 2204.30.00, 2208.90.80 and 6205.30.15 and every
    Italian line of 2204.30.00 in IMP_DETL.TXT of December 2025 (34 lines, one per district, program and rate provision), with
    their CONCORD.TXT and COUNTRY.TXT lines. Summed, they are the stored rows of those numbers."""
    archive = zipped(tmp_path)
    units = census.concordance(census.zipped_lines(archive, census.CONCORD))
    assert units["2204300000"] == ("L", "PFL") and units["6205301510"] == ("DOZ", "KG")
    countries = census.country_codes(census.zipped_lines(archive, census.COUNTRIES), {"MEXICO": "MEX", "ITALY": "ITA"})
    assert countries == {"2010": "MEX", "4759": "ITA"}
    lines = list(census.detail_lines(archive))
    assert len(lines) == 34
    rows = census.unit_lines(lines, units, countries, {"22042180", "22089080", "62053015", "22043000"})
    stored = {(r["partner"], r["hts10"]): r for r in stored_rows()}
    assert [(r["partner"], r["hts10"]) for r in rows] == [
        ("ITA", "2204300000"), ("MEX", "2204218030"), ("MEX", "2204218060"), ("MEX", "2204300000"),
        ("MEX", "2208908010"),
        ("MEX", "2208908020"), ("MEX", "6205301510"), ("MEX", "6205301520")]
    for r in rows:
        assert {k: str(v) for k, v in r.items()} == stored[r["partner"], r["hts10"]], r["hts10"]
    # A subheading not asked for is skipped; a line of another month is refused.
    assert census.unit_lines(lines, units, countries, {"22042180"})[0]["hts10"] == "2204218030"
    with pytest.raises(census.CensusError, match="not 2025-11"):
        census.unit_lines(lines, units, countries, {"22042180"}, month=11)


def test_the_stored_file_covers_the_partners_with_trade_by_code_that_sold_such_goods():
    """Of the 233 partners with a Comtrade file, 54 have no row. Census has no country code for ten of them: the
    Aland Islands (ALA), Antarctica, St Barthelemy, Western Sahara, Guernsey, the Isle of Man, Jersey, St Martin,
    Puerto Rico (inside the US customs territory) and South Georgia, whose Comtrade files are the header alone. The
    other 44 have one (COUNTRY.TXT of the December 2025 file: Antigua and Barbuda 2484, Bhutan 5682, Iran 5070,
    Seychelles 7800, Liechtenstein 4411, Guam 9350, Niue 6144, Cuba 2390, Bermuda 2320, Greenland 1010, ...) but
    sold the US none of the 1,236 subheadings at a rate per unit in 2025."""
    from tariffatlas.spark import partner_files
    partners = {p.stem for p in partner_files(DATA / "comtrade" / "partners")}
    stored = stored_rows()
    assert len(stored) == 21431 and {r["year"] for r in stored} == {"2025"}
    assert len(partners) == 233 and partners - {r["partner"] for r in stored} == {
        "ALA", "ASM", "ATA", "ATF", "ATG", "BLM", "BMU", "BTN", "CAF", "COK", "COM", "CUB", "ERI", "ESH", "FLK", "GGY",
        "GNB", "GNQ", "GRL", "GUM", "HMD", "IMN", "IOT", "IRN", "JEY", "KIR", "LBR", "LCA", "LIE", "MAF", "MDV", "MHL",
        "MNP", "MRT", "MSR", "NFK", "NIU", "PCN", "PLW", "PRI", "PRK", "PYF", "SDN", "SGS", "SHN", "SLB", "SPM", "STP",
        "SYC", "TCA", "TLS", "VAT", "VUT", "WLF"}
    assert "ALAND ISLANDS" not in census.CENSUS_NAMES and census.CENSUS_NAMES["CENTRAL AFRICAN REPUBLIC"] == "CAF"


# -- A small schedule by hand: Spark, then SQLite ------------------------------

def spark_run(spark):  # noqa: F811
    from tariffatlas.spark import ordinary_rates, unit_values_hts8
    trade = spark.createDataFrame(TRADE, "partner string, year int, hs6 string, value_usd double")
    lines = spark.createDataFrame([(digits(r["htsno"]), r["general"]) for r in SCHEDULE], "code string, general string")
    groups = spark.createDataFrame(GROUPS, "first_chapter string, last_chapter string, product_group string")
    averages, listed = ordinary_rates.ordinary_rates(trade, lines, groups)
    lines10 = spark.createDataFrame(CENSUS, unit_values_hts8.CENSUS_SCHEMA)
    values = unit_values_hts8.unit_values_hts8(spark, listed, lines10).cache()
    return values.collect(), unit_values_hts8.with_ave_hts8(averages, values).collect()


@pytest.fixture(scope="module")
def by_hand(spark):  # noqa: F811
    return spark_run(spark)


def test_the_spark_job_gives_the_hand_computed_aves(by_hand):
    values, _ = by_hand
    found = {r.subheading.replace(".", ""): r for r in values}
    assert set(found) == set(HAND) | set(WHY)
    for code, (unit_value, ave) in HAND.items():
        r = found[code]
        assert r.unit_value_usd == pytest.approx(unit_value), code
        assert r.ave == pytest.approx(ave, abs=1e-9) and r.reason == "", code
    assert (found["07099905"].census_value_usd, found["07099905"].value_usd, found["07099905"].census_lines) == (
        1500.0, 1000.0, 2)
    assert (found["22043000"].quantity, found["22043000"].second_quantity) == (1000.0, 200.0)
    assert found["27090020"].quantity == pytest.approx(1000.0)


def test_lines_without_an_ave_keep_the_reason(by_hand):
    values, _ = by_hand
    found = {r.subheading.replace(".", ""): r for r in values}
    for code, reason in WHY.items():
        assert (found[code].ave, found[code].reason) == (None, reason), code
        assert found[code].unit_value_usd is None and found[code].value_usd is None, code


def test_the_averages_with_ave_by_subheading_by_hand(by_hand):
    _, rates = by_hand
    got = {r.product_group: (None if r.simple_average_with_ave_hts8 is None else round(r.simple_average_with_ave_hts8, 6),
                             None if r.weighted_average_with_ave_hts8 is None
                             else round(r.weighted_average_with_ave_hts8, 6), r.ave_hts8_usd, r.ave_hts8_lines)
           for r in rates}
    assert got == AVERAGES


def test_the_sql_query_gives_the_hand_computed_aves():
    book = TariffBook(SCHEDULE, RELEASE)
    book.add_trade([{"partner": p, "year": y, "hs6": h, "value_usd": v} for p, y, h, v in TRADE])
    book.add_census_lines([dict(zip(("partner", "year", "hts10", "unit1", "quantity1", "unit2", "quantity2",
                                     "value_usd"), row)) for row in CENSUS])
    rows = {r[1]: r for r in book.unit_values_hts8("AAA", 2023)}
    assert set(rows) == set(HAND) | set(WHY)
    for code, (unit_value, ave) in HAND.items():
        assert rows[code][6] == pytest.approx(unit_value) and abs(rows[code][7] - ave) < 1e-9, code
    for code in WHY:
        assert rows[code][4:] == (None, None, None, None), code


# -- Three stored subheadings, by hand from the Census quantities -------------

def test_three_stored_subheadings_worked_by_hand_from_the_census_quantities():
    """Mexico, 2025, from data/census/imports_hts10_units.csv:

    6205.30.15 men's and boys' shirts of man-made fibres, 49.6¢/kg + 19.7%: Census counts them in dozens and kg
      (quantity 2). 6205301510 4,465 kg for $216,680 and 6205301520 65 kg for $2,183: 4,530 kg for $218,863,
      $48.3141 a kg; AVE = 0.496 / 48.3141 x 100 + 19.7 = 1.0266 + 19.7 = 20.7266%.
    2204.21.80 wine over 14% alcohol in containers of 2 liters or less, 16.9¢/liter: 2204218030 372,829 liters
      for $972,349 and 2204218060 2,683 liters for $48,923: 375,512 liters for $1,021,272, $2.7197 a liter;
      AVE = 0.169 / 2.7197 x 100 = 6.2140%. The 6-digit code 2204.21 sold for about $10.41 a liter and gave 1.6241%.
    2208.90.80 undenatured ethyl alcohol under 80%, 21.1¢/pf.liter: 2208908010 222,586 proof liters for $4,427,626
      and 2208908020 619,506 for $3,236,464: 842,092 proof liters for $7,664,090, $9.1013 a proof liter;
      AVE = 0.211 / 9.1013 x 100 = 2.3184%. Comtrade's code has no proof liters, so there was no AVE before."""
    rows = {r["hts10"]: r for r in stored_rows() if r["partner"] == "MEX"}
    shirts = [rows["6205301510"], rows["6205301520"]]
    assert [(r["unit2"], r["quantity2"], r["value_usd"]) for r in shirts] == [("KG", "4465", "216680"),
                                                                             ("KG", "65", "2183")]
    wine = [rows["2204218030"], rows["2204218060"]]
    assert [(r["unit1"], r["quantity1"], r["value_usd"]) for r in wine] == [("L", "372829", "972349"),
                                                                           ("L", "2683", "48923")]
    spirits = [rows["2208908010"], rows["2208908020"]]
    assert [(r["unit1"], r["quantity1"], r["value_usd"]) for r in spirits] == [("PFL", "222586", "4427626"),
                                                                              ("PFL", "619506", "3236464")]
    assert round(218863 / 4530, 4) == 48.3141 and round(0.496 / (218863 / 4530) * 100 + 19.7, 4) == 20.7266
    assert round(1021272 / 375512, 4) == 2.7197 and round(0.169 / (1021272 / 375512) * 100, 4) == 6.2140
    assert round(7664090 / 842092, 4) == 9.1013 and round(0.211 / (7664090 / 842092) * 100, 4) == 2.3184
    with (DATA / "comtrade" / "unit_values_hts8.csv").open(newline="", encoding="utf-8") as handle:
        job = {r["subheading"]: r for r in csv.DictReader(handle) if r["partner"] == "MEX"}
    for code, ave, before in (("6205.30.15", 20.7266, "21.289433"), ("2204.21.80", 6.2140, "1.624092"),
                              ("2208.90.80", 2.3184, "")):
        assert round(float(job[code]["ave"]), 4) == ave and job[code]["ave_hs6"] == before, code
    assert (job["6205.30.15"]["value_usd"], job["6205.30.15"]["quantity"]) == ("218863", "4530.000")
    assert (job["2208.90.80"]["unit"], job["2208.90.80"]["census_lines"]) == ("pf.liter", "2")


def test_a_rate_of_two_amounts_on_the_stored_data():
    """Italy, 2204.30.00 (grape must, 4.4¢/liter + 31.4¢/pf. liter): 71,588 liters and 1,516 proof liters for
    $98,443; duty 0.044 x 71,588 + 0.314 x 1,516 = 3,149.87 + 476.02 = $3,625.90, or 3.6832% of the value."""
    with (DATA / "comtrade" / "unit_values_hts8.csv").open(newline="", encoding="utf-8") as handle:
        row = next(r for r in csv.DictReader(handle) if (r["partner"], r["subheading"]) == ("ITA", "2204.30.00"))
    assert (row["quantity"], row["second_quantity"], row["value_usd"]) == ("71588.000", "1516.000", "98443")
    assert round((0.044 * 71588 + 0.314 * 1516) / 98443 * 100, 4) == 3.6832 == round(float(row["ave"]), 4)


# -- Spark against SQLite on every stored line --------------------------------

@pytest.fixture(scope="module")
def stored(spark, store):  # noqa: F811
    from tariffatlas.spark import covered_shares, ordinary_rates, unit_values_hts8
    trade = covered_shares.read_trade(spark)
    _, listed = ordinary_rates.ordinary_rates(*ordinary_rates.inputs(
        spark, store, trade.select("partner", "year", "hs6", "value_usd")))
    lines10 = spark.read.csv(str(STORED), header=True, schema=unit_values_hts8.CENSUS_SCHEMA)
    return unit_values_hts8.unit_values_hts8(spark, listed, lines10).collect()


def test_the_spark_job_and_the_sql_query_give_the_same_aves_on_every_line(stored, store):
    partners = sorted({r.partner for r in stored})
    # 217 partners with trade by code, less 13: every code Eritrea, Guinea-Bissau, Heard and McDonald Islands, the
    # British Indian Ocean Territory, Kiribati, Norfolk Island, Niue, the Holy See, and of the partners merged on
    # 12 December 2026 Cuba, Greenland, Pitcairn, Turkmenistan and Timor-Leste sold is Free or a plain percentage
    # (ordinary_rates.csv: no dollar at another rate, none unmatched).
    assert len(partners) == 204 and not {"ERI", "GNB", "HMD", "IOT", "KIR", "NFK", "NIU", "VAT", "CUB", "GRL", "PCN",
                                         "TKM", "TLS"} & set(partners)
    converted = 0
    for partner in partners:
        spark_rows = {r.subheading.replace(".", ""): r for r in stored if r.partner == partner}
        sqlite = {r[1]: r for r in store.book.unit_values_hts8(partner, 2023)}
        assert set(spark_rows) == set(sqlite), partner
        for code, r in spark_rows.items():
            other = sqlite[code][7]
            assert (r.ave is None) == (other is None), (partner, code)
            if r.ave is not None:
                assert abs(r.ave - other) < 0.01, (partner, code)
                converted += 1
    assert converted == sum(1 for r in stored if r.ave is not None) == 10582


# -- The committed files ------------------------------------------------------

def read(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def test_the_four_jobs_write_the_committed_files_under_another_base(spark, store, tmp_path):  # noqa: F811
    from tariffatlas.spark import base_path, ordinary_rates, unit_values, unit_values_hts8
    shutil.copytree(DATA / "comtrade" / "partners", tmp_path / "comtrade" / "partners")
    shutil.copytree(DATA / "census", tmp_path / "census")
    base = base_path(["--base", str(tmp_path)])
    for job in (ordinary_rates, unit_values, unit_values_hts8):
        job.run(spark, store, base)
    for name in ("ordinary_rates.csv", "unit_values_hts8.csv"):
        fresh, committed = read(tmp_path / "comtrade" / name), read(DATA / "comtrade" / name)
        assert len(fresh) == len(committed) and list(fresh[0]) == list(committed[0]), name
        for a, b in zip(fresh, committed):
            for k in a:
                try:
                    assert float(a[k]) == pytest.approx(float(b[k]), abs=0.011), (name, k)
                except ValueError:
                    assert a[k] == b[k], (name, k)


def test_the_entry_point_runs_as_a_plain_script_in_local_mode(tmp_path):
    """spark/jobs/unit_values_hts8.py, as the Databricks task starts it, on a copy of data/comtrade and data/census,
    writes the committed unit_values_hts8.csv and ordinary_rates.csv again, byte for byte."""
    pytest.importorskip("pyspark")
    if not java_runs():
        if os.environ.get("CI"):
            pytest.fail("Spark needs Java 17 or 21 and CI must have it")
        pytest.skip("Spark needs Java 17 or 21: set JAVA_HOME")
    shutil.copytree(DATA / "comtrade", tmp_path / "comtrade")
    shutil.copytree(DATA / "census", tmp_path / "census")
    (tmp_path / "comtrade" / "unit_values_hts8.csv").unlink()
    env = dict(os.environ, PYSPARK_PYTHON=sys.executable, SPARK_LOCAL_IP="127.0.0.1")
    done = subprocess.run([sys.executable, str(ROOT / "spark" / "jobs" / "unit_values_hts8.py"), "--base",
                           str(tmp_path)], cwd=tmp_path, env=env, capture_output=True, text=True, timeout=600)
    assert done.returncode == 0, done.stderr[-2000:]
    assert "10582 with an AVE from Census's 10-digit quantities" in done.stdout
    for name in ("unit_values_hts8.csv", "ordinary_rates.csv"):
        assert filecmp.cmp(tmp_path / "comtrade" / name, DATA / "comtrade" / name, shallow=False), name


# -- The page ------------------------------------------------------------------

def test_the_country_page_says_which_level_each_ave_comes_from(browser, store):
    html = browser.text("/country/MEX")
    for words in ("Trade-weighted with AVE by code (6-digit)", "Trade-weighted with AVE by subheading (8-digit)",
                  "AVE from the 6-digit code", "AVE from the 8-digit subheading",
                  "Unit value of the 8-digit subheading (Census)", "tariffatlas/spark/unit_values_hts8.py"):
        assert words in html, words
    food = store.ordinary_rates("MEX")["Food Products"]
    assert "%.2f%%" % food["weighted_average_with_ave_hts8"] in html
    assert "the stored files state no" in html or "Census records no imports" in html
    exported = browser.text("/export/ordinary/MEX.csv").splitlines()[0]
    assert "simple_average_with_ave_hts8_pct,weighted_average_with_ave_hts8_pct" in exported
