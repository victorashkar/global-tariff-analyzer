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

GROUPS = [("01", "05", "Animal"), ("06", "15", "Vegetable"), ("16", "24", "Food Products"), ("25", "26", "Minerals"),
          ("27", "27", "Fuels"), ("64", "67", "Footwear"), ("68", "71", "Stone and Glass"), ("90", "99", "Miscellaneous")]
def stat(htsno, unit):
    """A statistical line: no rate of its own, the unit of quantity the schedule names for it."""
    return dict(line(htsno, ""), units=[unit])


SCHEDULE = [line("0409.00.00", "1.9¢/kg"),
            line("0709.99.05", "30.9¢/kg + 14.9%"), line("0709.99.10", "11.3%"),
            line("2204.30.00", "4.4¢/liter + 31.4¢/pf. liter"),
            line("2207.10.30", "18.9¢/pf.liter"),
            line("2208.90.80", "21.1¢/pf.liter"),
            line("2709.00.10", "5.25¢/bbl"), line("2709.00.20", "10.5¢/bbl"),
            line("2710.19.30", "84¢/bbl"),
            line("2603.00.00", "1.7¢/kg on lead content"),
            line("2613.10.00", "12.8¢/kg on molybdenum content + 1.8%"),
            line("6403.99.60", "90¢/pr. + 20%"),
            line("7005.29.18", "14.5¢/m2"),
            line("9609.10.00", "14¢/gross + 4.3%"),
            line("1212.93.00", "$1.24/t"),
            line("1509.20.20", "5¢/kg on contents and container"),
            line("2005.51.20", "1.5¢/kg on entire contents of container"),
            line("2005.70.04", "3.7¢/kg on drained weight"),
            line("2620.19.60", "0.7¢/kg on copper content + 0.7¢/kg on lead content"),
            stat("2620.19.60.10", "Cu kg"), stat("2620.19.60.20", "Pb kg"), stat("2620.19.60.30", "Zn kg"),
            line("9102.11.30", "44¢ each + 6% on the case + 2.8% on the strap, band or bracelet + 5.3% on the battery"),
            line("9102.99.20", "20¢ each + 3% on the case"),
            line("9105.11.40", "3.9% on the movement and case + 5.3% on the battery")]
# Comtrade: partner, year, hs6, value (the trade weights, split evenly over each code's subheadings).
TRADE = [("AAA", 2023, "040900", 900.0), ("AAA", 2023, "070999", 600.0), ("AAA", 2023, "220430", 500.0),
         ("AAA", 2023, "220710", 400.0), ("AAA", 2023, "220890", 1000.0), ("AAA", 2023, "270900", 2000.0),
         ("AAA", 2023, "271019", 300.0), ("AAA", 2023, "640399", 600.0), ("AAA", 2023, "260300", 100.0),
         ("AAA", 2023, "261310", 300.0), ("AAA", 2023, "700529", 200.0), ("AAA", 2023, "960910", 400.0),
         ("AAA", 2023, "121293", 200.0), ("AAA", 2023, "150920", 200.0), ("AAA", 2023, "200551", 300.0),
         ("AAA", 2023, "200570", 300.0), ("AAA", 2023, "262019", 100.0), ("AAA", 2023, "910211", 800.0),
         ("AAA", 2023, "910299", 100.0), ("AAA", 2023, "910511", 100.0)]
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
          ("AAA", 2025, "6403996090", "DPR", 5.0, "", 0.0, 1200.0),       # 5 dozen pairs = 60 pairs
          ("AAA", 2025, "2603000010", "KG", 800.0, "", 0.0, 1600.0),      # net kg only: no lead content
          ("AAA", 2025, "2613100000", "KG", 1000.0, "CKG", 500.0, 10000.0),
          ("AAA", 2025, "7005291810", "M2", 400.0, "", 0.0, 1000.0),
          ("AAA", 2025, "9609100000", "NO", 14400.0, "", 0.0, 1000.0),    # 14,400 pencils = 100 gross
          ("AAA", 2025, "1212930000", "T", 100.0, "", 0.0, 5000.0),        # metric tons
          ("AAA", 2025, "1509202030", "KG", 1000.0, "", 0.0, 4000.0),     # net kg: no container weight
          ("AAA", 2025, "2005512020", "KG", 2000.0, "", 0.0, 3000.0),     # net kg: the entire contents
          ("AAA", 2025, "2005700430", "KG", 1000.0, "", 0.0, 2000.0),     # net kg: not the drained weight
          ("AAA", 2025, "2620196010", "CKG", 1000.0, "", 0.0, 3000.0),    # copper content
          ("AAA", 2025, "2620196020", "CKG", 2000.0, "", 0.0, 1000.0),    # lead content
          ("AAA", 2025, "2620196030", "CKG", 4000.0, "", 0.0, 1000.0),    # zinc content: not charged
          ("AAA", 2025, "9102113010", "NO", 100.0, "", 0.0, 5000.0),      # movements: one per watch
          ("AAA", 2025, "9102113020", "NO", 100.0, "", 0.0, 1000.0),      # cases
          ("AAA", 2025, "9102113030", "NO", 100.0, "", 0.0, 2000.0),      # straps, bands or bracelets
          ("AAA", 2025, "9102113040", "NO", 100.0, "", 0.0, 500.0),       # batteries
          ("AAA", 2025, "9102992020", "NO", 5.0, "", 0.0, 100.0),         # cases only: no movement line
          ("AAA", 2025, "9105114010", "NO", 10.0, "", 0.0, 100.0),        # a clock, not a watch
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
#   2613.10.00  12.8¢/kg on molybdenum content + 1.8%   1,000 kg of ore holding 500 content kg (CKG) for $10,000:
#                                  $20 a kg of molybdenum; 0.128 / 20 x 100 + 1.8 = 0.64 + 1.8 = 2.44%
#                                  (per net kg it would have been 0.128 / 10 x 100 + 1.8 = 3.08%: the wrong base)
#   6403.99.60  90¢/pr. + 20%      100 pairs for $2,000 and 5 dozen pairs (60 pairs) for $1,200: 160 pairs for
#                                  $3,200, $20 a pair; 0.90 / 20 x 100 + 20 = 4.5 + 20 = 24.5%
#   7005.29.18  14.5¢/m2           400 square meters for $1,000: $2.50 a m2; 0.145 / 2.5 x 100 = 5.8%
#   9609.10.00  14¢/gross + 4.3%   14,400 pencils counted by number = 100 gross (144 each) for $1,000:
#                                  $10 a gross; 0.14 / 10 x 100 + 4.3 = 1.4 + 4.3 = 5.7%
#   1212.93.00  $1.24/t            100 metric tons for $5,000: $50 a ton; 1.24 / 50 x 100 = 2.48%
#   2005.51.20  1.5¢/kg on entire contents of container   2,000 net kg (beans and liquid, no can) for $3,000:
#                                  $1.50 a kg; 0.015 / 1.5 x 100 = 1.0%
#   2620.19.60  0.7¢/kg on copper content + 0.7¢/kg on lead content   three lines of the same ash: 1,000 kg of
#                                  copper ($3,000), 2,000 kg of lead ($1,000) and 4,000 kg of zinc ($1,000, no duty):
#                                  duty 0.007 x 1,000 + 0.007 x 2,000 = $21 on $5,000 = 0.42%
#                                  (unit value $5 a kg of copper, the first content the rate names)
#   9102.11.30  44¢ each + 6% on the case + 2.8% on the strap + 5.3% on the battery   100 watches: movements $5,000,
#                                  cases $1,000, straps $2,000, batteries $500, $8,500 in all ($85 a watch):
#                                  duty 0.44 x 100 + 6% x 1,000 + 2.8% x 2,000 + 5.3% x 500 = 44 + 60 + 56 + 26.5
#                                  = $186.50; 186.5 / 8,500 x 100 = 2.194118%
HAND = {"07099905": (2.5, 27.26), "22043000": (2.0, 5.34), "22089080": (8.0, 2.6375), "27090010": (60.0, 0.0875),
        "27090020": (70.0, 0.15), "26131000": (20.0, 2.44), "64039960": (20.0, 24.5), "70052918": (2.5, 5.8),
        "96091000": (10.0, 5.7), "12129300": (50.0, 2.48), "20055120": (1.5, 1.0), "26201960": (5.0, 0.42),
        "91021130": (85.0, 186.5 / 8500 * 100)}
WHY = {"04090000": "Census records no imports of this subheading from this partner in 2025",
       "22071030": "the rate is per proof liter but Census reports this subheading in L; the stored files state no "
                   "alcohol strength to turn liters into proof liters",
       "27101930": "the rate is per barrel but Census reports this subheading in KG; the stored files state no "
                   "density to turn kilograms into barrels",
       "26030000": "the rate is per kilogram of a metal content but Census reports this subheading in KG; the stored "
                   "files state no metal content to turn kilograms into content kilograms",
       "15092020": unit_rates.CONTAINER_REASON, "20057004": unit_rates.DRAINED_REASON,
       "91029920": "Census reports no movement line (suffix 10) of this subheading from this partner, so the number "
                   "of watches the amount each is charged on is not known",
       "91051140": unit_rates.WATCH_HEADING_REASON}
# The group averages with AVE by subheading, by hand (the trade weights are Comtrade's):
#
# Vegetable: 0709.99.10 11.3% ($300), 0709.99.05's AVE 27.26% ($300) and 1212.93.00's 2.48% ($200); 1509.20.20 none:
#   simple = (11.3 + 27.26 + 2.48) / 3 = 13.68%; weighted = (300 x 11.3 + 300 x 27.26 + 200 x 2.48) / 800
#   = 12,064 / 800 = 15.08%
# Food Products: no ad valorem line; 2204.30.00 5.34% ($500), 2208.90.80 2.6375% ($1,000), 2005.51.20 1.0% ($300);
#   2207.10.30 and 2005.70.04 none: simple = (5.34 + 2.6375 + 1.0) / 3 = 2.9925%;
#   weighted = (500 x 5.34 + 1,000 x 2.6375 + 300 x 1.0) / 1,800 = 5,607.5 / 1,800 = 3.115278%
# Fuels: 2709.00.10 0.0875% ($1,000) and 2709.00.20 0.15% ($1,000); 2710.19.30 none:
#   simple = weighted = (0.0875 + 0.15) / 2 = 0.11875%
# Minerals: 2613.10.00 2.44% ($300) and 2620.19.60 0.42% ($100); 2603.00.00 none: simple = (2.44 + 0.42) / 2
#   = 1.43%; weighted = (300 x 2.44 + 100 x 0.42) / 400 = 774 / 400 = 1.935%
# Miscellaneous: 9609.10.00 5.7% ($400) and 9102.11.30 2.194118% ($800); the other two none:
#   simple = (5.7 + 2.194118) / 2 = 3.947059%; weighted = (400 x 5.7 + 800 x 2.194118) / 1,200 = 3.362745%
# Footwear 24.5% ($600) and Stone and Glass 5.8% ($200): one AVE each.
# Animal: no AVE and no ad valorem line, so no average.
AVERAGES = {"Animal": (None, None, 0.0, 0), "Vegetable": (13.68, 15.08, 500.0, 2),
            "Food Products": (2.9925, 3.115278, 1800.0, 3), "Minerals": (1.43, 1.935, 400.0, 2),
            "Fuels": (0.11875, 0.11875, 2000.0, 2), "Footwear": (24.5, 24.5, 600.0, 1),
            "Stone and Glass": (5.8, 5.8, 200.0, 1), "Miscellaneous": (3.947059, 3.362745, 1200.0, 2)}


# -- The rate's parts and Census's units ---------------------------------------

@pytest.mark.parametrize("text, parts, percent", [
    ("10.5¢/bbl", [("bbl", 0.105)], 0.0), ("23.7¢/pf.liter", [("pf.liter", 0.237)], 0.0),
    ("4.4¢/liter + 31.4¢/pf. liter", [("liter", 0.044), ("pf.liter", 0.314)], 0.0),
    ("3.1¢/liter + 22.1¢/pf. liter on ethyl alcohol content", [("liter", 0.031), ("pf.liter", 0.221)], 0.0),
    ("$1.035/kg + 17%", [("kg", 1.035)], 17.0), ("2¢ each + 5.1%", [("each", 0.02)], 5.1),
    ("2.8¢/doz.", [("doz.", 0.028)], 0.0), ("0.2¢/liter", [("liter", 0.002)], 0.0),
    ("90¢/pr. + 37.5%", [("pr.", 0.9)], 37.5), ("14.5¢/m2 + 0.4%", [("m2", 0.145)], 0.4),
    ("14¢/gross + 4.3%", [("gross", 0.14)], 4.3), ("0.3¢/line/ gross + 4.6%", [("line/gross", 0.003)], 4.6),
    ("20¢/thousand + 3.5%", [("thousand", 0.2)], 3.5), ("10¢/1,000 pins + 3.5%", [("thousand", 0.1)], 3.5),
    ("$1.34/1000", [("thousand", 1.34)], 0.0), ("1.7¢/kg on lead content", [("kg content", 0.017)], 0.0),
    ("14.8¢/kg on magnesium content + 3.5%", [("kg content", 0.148)], 3.5),
    ("0.01¢/kg of total sugars", [("kg sugars", 0.0001)], 0.0), ("18.7¢/clean kg", [("clean kg", 0.187)], 0.0),
    ("$1.24/t", [("t", 1.24)], 0.0), ("39.7¢/t", [("t", 0.397)], 0.0),
    ("1.5¢/kg on entire contents of container", [("kg contents", 0.015)], 0.0)])
def test_rates_per_barrel_proof_liter_pair_area_count_content_and_of_two_amounts_are_read(text, parts, percent):
    found = unit_rates.census_rate_parts(text)
    assert found["reason"] == "" and found["ad_valorem"] == percent and found["lines"] == []
    assert [u for u, _ in found["parts"]] == [u for u, _ in parts]
    assert [d for _, d in found["parts"]] == pytest.approx([d for _, d in parts])


@pytest.mark.parametrize("text, reason", [
    ("3.7¢/kg on drained weight", unit_rates.DRAINED_REASON),
    ("6¢/kg on drained weight + 8.5%", unit_rates.DRAINED_REASON),
    ("5¢/kg on contents and container", unit_rates.CONTAINER_REASON),
    ("2.5% on the value of the lead content", unit_rates.NOT_PER_CENSUS_UNIT),
    ("13.5¢/kg + 6.3% + 1.9¢/article", unit_rates.NOT_PER_CENSUS_UNIT),
    ("36¢ each + 5.6% + 2¢/jewel", unit_rates.NOT_PER_CENSUS_UNIT),
    ("57¢ each + 3.7¢/jewel over 7 + 4.9% on the case", unit_rates.NOT_PER_CENSUS_UNIT),
    ("3.9% on the apparatus + 5.3% on the battery", unit_rates.NOT_PER_CENSUS_UNIT),
    ("The rate applicable to the natural juice in heading 2009", unit_rates.NOT_PER_CENSUS_UNIT)])
def test_other_forms_are_not_converted_and_say_why(text, reason):
    assert unit_rates.census_rate_parts(text) == {"parts": [], "ad_valorem": None, "reason": reason, "lines": []}


@pytest.mark.parametrize("text, lines", [
    ("$1.75 each + 4.8% on the case + 2.2% on the strap, band or bracelet",
     [("movement", 1.75, 0.0), ("case", 0.0, 4.8), ("strap, band or bracelet", 0.0, 2.2)]),
    ("51¢ each + 6.25% on the case and strap, band or bracelet + 5.3% on the battery",
     [("movement", 0.51, 0.0), ("case", 0.0, 6.25), ("strap, band or bracelet", 0.0, 6.25), ("battery", 0.0, 5.3)]),
    ("76¢ each + 6% on the case + 5.3% on the battery",
     [("movement", 0.76, 0.0), ("case", 0.0, 6.0), ("battery", 0.0, 5.3)]),
    ("3.9% on the movement and case+ 5.3% on the battery", [("movement", 0.0, 3.9), ("battery", 0.0, 5.3)]),
    ("36¢ each + 5.3% on the battery", [("movement", 0.36, 0.0), ("battery", 0.0, 5.3)]),
    ("0.7¢/kg on copper content + 0.7¢/kg on lead content", [("copper", 0.007, 0.0), ("lead", 0.007, 0.0)])])
def test_watch_parts_and_two_metal_contents_are_read_line_by_line(text, lines):
    found = unit_rates.census_rate_parts(text)
    assert found["reason"] == "" and found["ad_valorem"] == 0.0
    assert [(p, round(d, 6), r) for p, d, r in found["lines"]] == lines


def test_the_line_rules_place_each_part_on_its_statistical_line():
    """Copper on .10 and lead on .20 at 0.7¢ a content kg, zinc on .30 at nothing; a watch's movement on 10 with
    the amount each, then case, strap and battery with their percentages; a clock's parts are not placed."""
    rules = {(r[0], r[1]): r[2:] for r in TariffBook(SCHEDULE, RELEASE).census_line_rules()}
    assert {k: (round(v[0], 6),) + v[1:4] + (v[5],) for k, v in rules.items() if k[0] == "26201960"} == {
        ("26201960", "10"): (0.007, 0.0, "CKG", 1, ""), ("26201960", "20"): (0.007, 0.0, "CKG", 2, ""),
        ("26201960", "30"): (0.0, 0.0, "", 0, "")}
    assert {k[1]: v[:4] for k, v in rules.items() if k[0] == "91021130"} == {
        "10": (0.44, 0.0, "NO", 1), "20": (0.0, 6.0, "", 0), "30": (0.0, 2.8, "", 0), "40": (0.0, 5.3, "", 0)}
    assert rules["91051140", ""] == (None, None, None, None, None, unit_rates.WATCH_HEADING_REASON)
    # Two metals with no line naming each in the schedule cannot be split.
    alone = TariffBook([line("2620.19.60", "0.7¢/kg on copper content + 0.7¢/kg on lead content")], RELEASE)
    assert alone.census_line_rules() == [("26201960", "", None, None, None, None, None,
                                          unit_rates.TWO_CONTENTS % "copper and lead")]


def test_a_census_unit_measures_a_rate_only_by_a_fixed_number():
    assert unit_rates.LITERS_PER_BARREL == pytest.approx(158.987294928)
    assert unit_rates.census_factor("bbl", "L", "") == (1, pytest.approx(1 / 158.987294928))
    assert unit_rates.census_factor("kg", "DOZ", "KG") == (2, 1.0)
    assert unit_rates.census_factor("doz.", "NO", "") == (1, pytest.approx(1 / 12))
    assert unit_rates.census_factor("pf.liter", "L", "") == (None, None)
    assert unit_rates.census_reason("each", ["PCS"]) == "the rate is per item but Census reports this subheading in PCS"
    assert unit_rates.census_factor("pr.", "DPR", "KG") == (1, 12.0)
    assert unit_rates.census_factor("gross", "NO", "") == (1, pytest.approx(1 / 144))
    assert unit_rates.census_factor("thousand", "NO", "") == (1, pytest.approx(0.001))
    assert unit_rates.census_factor("kg content", "KG", "CKG") == (2, 1.0)
    assert unit_rates.census_factor("kg content", "KG", "") == (None, None)  # net kg is not the metal's kg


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
    lines = spark.createDataFrame([(digits(r["htsno"]), r["general"]) for r in SCHEDULE if r["general"]],
                                  "code string, general string")
    groups = spark.createDataFrame(GROUPS, "first_chapter string, last_chapter string, product_group string")
    averages, listed = ordinary_rates.ordinary_rates(trade, lines, groups)
    lines10 = spark.createDataFrame(CENSUS, unit_values_hts8.CENSUS_SCHEMA)
    rules = TariffBook(SCHEDULE, RELEASE).census_line_rules()
    values = unit_values_hts8.unit_values_hts8(spark, listed, lines10, rules=rules).cache()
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
    assert (found["64039960"].quantity, found["64039960"].census_lines) == (160.0, 2)
    assert found["96091000"].quantity == pytest.approx(100.0) and found["26131000"].quantity == 500.0
    assert found["12129300"].quantity == 100.0 and found["20055120"].unit == "kg contents"
    assert (found["26201960"].quantity, found["26201960"].second_quantity, found["26201960"].census_lines) == (
        1000.0, 2000.0, 3)
    assert (found["91021130"].unit, found["91021130"].specific_usd, found["91021130"].quantity) == ("each", 0.44, 100.0)
    assert found["91021130"].value_usd == found["91021130"].census_value_usd == 8500.0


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
      AVE = 0.169 / 2.7197 x 100 = 6.2140%. The 6-digit code 2204.21 sold for about $10.41 a liter at CIF, $10.27
      at FOB (the code's own FOB / CIF from Census's charges, 0.987224; Mexico's over all goods is 0.990681), and
      gave 1.6451% (1.6241% at CIF).
    2208.90.80 undenatured ethyl alcohol under 80%, 21.1¢/pf.liter: 2208908010 222,586 proof liters for $4,427,626
      and 2208908020 619,506 for $3,236,464: 842,092 proof liters for $7,664,090, $9.1013 a proof liter;
      AVE = 0.211 / 9.1013 x 100 = 2.3184%. Comtrade's code has no proof liters, so there was no AVE before.
    Census's values are customs value already, so these AVEs need no scaling; the 6-digit ones (ave_hs6) are at FOB."""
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
    for code, ave, before in (("6205.30.15", 20.7266, "21.295065"), ("2204.21.80", 6.2140, "1.645111"),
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


def test_a_pair_a_square_meter_and_a_kg_of_content_worked_by_hand_from_the_census_quantities():
    """From data/census/imports_hts10_units.csv, 2025:

    Brazil, 6402.99.80 footwear with outer soles and uppers of rubber or plastics, 90¢/pr. + 20%: 6402998061
      4,596 pairs for $43,846 and 6402998091 2,315 pairs for $23,466: 6,911 pairs for $67,312, $9.7398 a pair;
      AVE = 0.90 / 9.7398 x 100 + 20 = 9.2404 + 20 = 29.2404%. One pair at that value owes $0.90 + 20% x $9.7398
      = $0.90 + $1.9480 = $2.85. Comtrade's 6-digit code 6402.99 has no pairs, so there was no AVE before.
    China, 7005.21.10 float glass, colored, under 10 mm, 14.5¢/m2 + 0.4%: 7005211010 837,844 m2 for $3,585,905 and
      7005211030 28,688 m2 for $154,976: 866,532 m2 for $3,740,881, $4.3171 a m2;
      AVE = 0.145 / 4.3171 x 100 + 0.4 = 3.3588 + 0.4 = 3.7588%.
    Canada, 2613.10.00 roasted molybdenum ores, 12.8¢/kg on molybdenum content + 1.8%: one line, 65,318 kg (KG)
      holding 40,498 kg of molybdenum (CKG) for $1,339,188: $33.0680 a kg of molybdenum;
      AVE = 0.128 / 33.0680 x 100 + 1.8 = 0.3871 + 1.8 = 2.1871%. Read per net kg ($20.5026) it would be 2.4243%."""
    rows = {(r["partner"], r["hts10"]): r for r in stored_rows()}
    shoes = [rows["BRA", "6402998061"], rows["BRA", "6402998091"]]
    assert [(r["unit1"], r["quantity1"], r["value_usd"]) for r in shoes] == [("PRS", "4596", "43846"),
                                                                            ("PRS", "2315", "23466")]
    glass = [rows["CHN", "7005211010"], rows["CHN", "7005211030"]]
    assert [(r["unit1"], r["quantity1"], r["value_usd"]) for r in glass] == [("M2", "837844", "3585905"),
                                                                            ("M2", "28688", "154976")]
    ore = rows["CAN", "2613100000"]
    assert (ore["unit1"], ore["quantity1"], ore["unit2"], ore["quantity2"], ore["value_usd"]) == (
        "KG", "65318", "CKG", "40498", "1339188")
    assert round(67312 / 6911, 4) == 9.7398 and round(0.90 / (67312 / 6911) * 100 + 20, 4) == 29.2404
    assert round(0.90 + 0.20 * 67312 / 6911, 2) == 2.85
    assert round(3740881 / 866532, 4) == 4.3171 and round(0.145 / (3740881 / 866532) * 100 + 0.4, 4) == 3.7588
    assert round(1339188 / 40498, 4) == 33.0680 and round(0.128 / (1339188 / 40498) * 100 + 1.8, 4) == 2.1871
    assert round(0.128 / (1339188 / 65318) * 100 + 1.8, 4) == 2.4243  # $20.5026 a net kg: the wrong base
    with (DATA / "comtrade" / "unit_values_hts8.csv").open(newline="", encoding="utf-8") as handle:
        job = {(r["partner"], r["subheading"]): r for r in csv.DictReader(handle)}
    for key, unit, ave, quantity in ((("BRA", "6402.99.80"), "pr.", 29.2404, "6911.000"),
                                     (("CHN", "7005.21.10"), "m2", 3.7588, "866532.000"),
                                     (("CAN", "2613.10.00"), "kg content", 2.1871, "40498.000")):
        assert (job[key]["unit"], round(float(job[key]["ave"]), 4), job[key]["quantity"]) == (unit, ave, quantity)
    assert job["BRA", "6402.99.80"]["ave_hs6"] == ""


def test_a_ton_two_metals_and_a_watch_worked_by_hand_from_the_census_quantities():
    """From data/census/imports_hts10_units.csv, 2025:

    China, 2511.10.50 natural barium sulfate (barytes), $1.25/t: one line, 151,125 metric tons (T) for $23,187,636,
      $153.4335 a ton; AVE = 1.25 / 153.4335 x 100 = 0.8147%.
    Canada, 2620.19.60 ash and residues of copper and lead, 0.7¢/kg on copper content + 0.7¢/kg on lead content: the
      schedule gives the subheading a line per metal (.10 Cu kg, .20 Pb kg, .30 Zn kg); Canada's only line is .20,
      91,634 kg of lead content for $6,350, and no copper line, so no copper is charged:
      duty 0.007 x 91,634 = $641.44, AVE = 641.44 / 6,350 x 100 = 10.1014%.
    China, 9102.11.30 wrist watches, 44¢ each + 6% on the case + 2.8% on the strap, band or bracelet + 5.3% on the
      battery: 9102113010 707,615 movements (one per watch) for $1,330,451, 20 cases $96,238, 30 straps $2,825,497,
      40 batteries $13,033, $4,265,219 in all ($6.0276 a watch);
      duty 0.44 x 707,615 + 0.06 x 96,238 + 0.028 x 2,825,497 + 0.053 x 13,033
         = 311,350.60 + 5,774.28 + 79,113.92 + 690.75 = $396,929.55; AVE = 396,929.55 / 4,265,219 x 100 = 9.3062%,
      of which the 44 cents alone is 0.44 / 6.0276 x 100 = 7.30 points."""
    rows = {(r["partner"], r["hts10"]): r for r in stored_rows()}
    barytes = rows["CHN", "2511105000"]
    assert (barytes["unit1"], barytes["quantity1"], barytes["value_usd"]) == ("T", "151125", "23187636")
    ash = [r for (p, code), r in rows.items() if p == "CAN" and code.startswith("26201960")]
    assert [(r["hts10"], r["unit1"], r["quantity1"], r["value_usd"]) for r in ash] == [
        ("2620196020", "CKG", "91634", "6350")]
    watches = [rows["CHN", "91021130%d0" % n] for n in (1, 2, 3, 4)]
    assert [(r["unit1"], r["quantity1"], r["value_usd"]) for r in watches] == [
        ("NO", "707615", "1330451"), ("NO", "10676", "96238"), ("NO", "1286241", "2825497"), ("NO", "1375", "13033")]
    assert round(23187636 / 151125, 4) == 153.4335 and round(1.25 / (23187636 / 151125) * 100, 4) == 0.8147
    assert round(0.007 * 91634, 2) == 641.44 and round(0.007 * 91634 / 6350 * 100, 4) == 10.1014
    duty = 0.44 * 707615 + 0.06 * 96238 + 0.028 * 2825497 + 0.053 * 13033
    assert round(duty, 3) == 396929.545 and round(duty / 4265219 * 100, 4) == 9.3062
    assert round(4265219 / 707615, 4) == 6.0276 and round(0.44 / (4265219 / 707615) * 100, 2) == 7.30
    with (DATA / "comtrade" / "unit_values_hts8.csv").open(newline="", encoding="utf-8") as handle:
        job = {(r["partner"], r["subheading"]): r for r in csv.DictReader(handle)}
    assert (job["CHN", "2511.10.50"]["unit"], round(float(job["CHN", "2511.10.50"]["ave"]), 4)) == ("t", 0.8147)
    assert round(float(job["CAN", "2620.19.60"]["ave"]), 4) == 10.1014
    assert job["CAN", "2620.19.60"]["second_quantity"] == "91634.000" and job["CAN", "2620.19.60"]["quantity"] == ""
    watch = job["CHN", "9102.11.30"]
    assert (watch["unit"], watch["quantity"], watch["value_usd"], watch["census_lines"]) == (
        "each", "707615.000", "4265219", "4")
    assert round(float(watch["ave"]), 4) == 9.3062 and round(float(watch["unit_value_usd"]), 4) == 6.0276


def test_every_stored_watch_line_has_a_suffix_its_rate_names(store):
    """The schedule stored prints no statistical lines under the watch subheadings, so the layout (10 movement,
    20 case, 30 strap or battery, 40 battery) is checked against every 9101, 9102 and 9108 line Census reports."""
    rules = {}
    for r in store.book.census_line_rules():
        if r[0][:4] in unit_rates.WATCH_HEADINGS:
            rules.setdefault(r[0], set()).add(r[1])
    checked = 0
    for r in stored_rows():
        if r["hts10"][:8] in rules:
            assert r["hts10"][8:] in rules[r["hts10"][:8]], r
            assert r["unit1"] == "NO", r
            checked += 1
    assert checked == 1354


def test_every_stored_line_without_an_ave_keeps_a_reason():
    with (DATA / "comtrade" / "unit_values_hts8.csv").open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    counts = {}
    for r in rows:
        assert bool(r["ave"]) != bool(r["reason"]), r
        if not r["ave"]:
            key = r["reason"] if not r["reason"].startswith("the rate is per ") or "Census reports this" not in \
                r["reason"] else "unit"
            counts[key] = counts.get(key, 0) + 1
    assert counts[unit_rates.DRAINED_REASON] == 643 and counts[unit_rates.CONTAINER_REASON] == 126
    assert counts[unit_rates.WATCH_HEADING_REASON] == 429
    assert sum(counts.values()) == len(rows) - 11784


def test_the_scenario_basis_by_hand(spark):  # noqa: F811
    """Three groups whose ad valorem trade is $900 of $1,000. Their averages by code cover $900 + $50 = 95%;
    by subheading, A's $50 (95%, equal), B's $41 (94.1%, 0.9 points less: within the 1-point tolerance) and C's $30
    (93%, 2 points less: not). A and B start from the averages by subheading, C from those by code."""
    from tariffatlas.spark import ordinary_rates, unit_values_hts8
    assert unit_values_hts8.SCENARIO_TOLERANCE == 1.0
    row = dict.fromkeys(ordinary_rates.FIELDS)
    rows = [dict(row, partner="AAA", year=2023, product_group=g, imports_usd=1000.0, ad_valorem_usd=900.0,
                 other_usd=100.0, unmatched_usd=0.0, ad_valorem_lines=9, other_lines=1, simple_average=2.0,
                 weighted_average=2.0, ave_usd=50.0, ave_lines=1, simple_average_with_ave=3.0,
                 weighted_average_with_ave=3.0) for g in "ABC"]
    averages = spark.createDataFrame([tuple(r[f] for f in ordinary_rates.FIELDS) for r in rows], ordinary_rates.SCHEMA)
    values = spark.createDataFrame([("AAA", 2023, "A", 50.0, 12.0), ("AAA", 2023, "B", 41.0, 12.0),
                                    ("AAA", 2023, "C", 30.0, 12.0)],
                                   "partner string, year int, product_group string, trade_usd double, ave double")
    got = {r.product_group: (round(r.covered_share_with_ave, 6), round(r.covered_share_with_ave_hts8, 6),
                             r.scenario_basis) for r in unit_values_hts8.with_ave_hts8(averages, values).collect()}
    assert got == {"A": (95.0, 95.0, "subheading"), "B": (95.0, 94.1, "subheading"), "C": (95.0, 93.0, "code")}


def test_the_stored_scenario_basis_follows_the_rule():
    with (DATA / "comtrade" / "ordinary_rates.csv").open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    counts = {}
    for r in rows:
        counts[r["scenario_basis"]] = counts.get(r["scenario_basis"], 0) + 1
        if r["weighted_average_with_ave_hts8"] and float(r["covered_share_with_ave_hts8"]) >= float(
                r["covered_share_with_ave"]) - 1.0:
            assert r["scenario_basis"] == "subheading", r
        elif r["weighted_average_with_ave"]:
            assert r["scenario_basis"] == "code", r
    assert counts == {"subheading": 2319, "code": 480, "": 3}


# -- Spark against SQLite on every stored line --------------------------------

@pytest.fixture(scope="module")
def stored(spark, store):  # noqa: F811
    from tariffatlas.spark import covered_shares, ordinary_rates, unit_values_hts8
    trade = covered_shares.read_trade(spark)
    _, listed = ordinary_rates.ordinary_rates(*ordinary_rates.inputs(
        spark, store, trade.select("partner", "year", "hs6", "value_usd")))
    lines10 = spark.read.csv(str(STORED), header=True, schema=unit_values_hts8.CENSUS_SCHEMA)
    return unit_values_hts8.unit_values_hts8(spark, listed, lines10, rules=store.book.census_line_rules()).collect()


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
    assert converted == sum(1 for r in stored if r.ave is not None) == 11784


# -- The committed files ------------------------------------------------------

def read(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def test_the_four_jobs_write_the_committed_files_under_another_base(spark, store, tmp_path):  # noqa: F811
    from tariffatlas.spark import base_path, freight_by_code, ordinary_rates, unit_values, unit_values_hts8
    shutil.copytree(DATA / "comtrade" / "partners", tmp_path / "comtrade" / "partners")
    shutil.copy(DATA / "comtrade" / "totals.csv", tmp_path / "comtrade" / "totals.csv")  # the partners' FOB / CIF
    shutil.copytree(DATA / "census", tmp_path / "census")  # with charges_hts10.csv, each code's own FOB / CIF
    base = base_path(["--base", str(tmp_path)])
    for job in (freight_by_code, ordinary_rates, unit_values, unit_values_hts8):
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
    assert "11784 with an AVE from Census's 10-digit quantities" in done.stdout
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
    assert "simple_average_with_ave_hts8_pct,weighted_average_with_ave_hts8_pct,covered_share_with_ave_pct," \
           "covered_share_with_ave_hts8_pct,scenario_basis" in exported


def test_the_taiwan_page_says_which_averages_its_scenario_used_and_why(browser, store):
    """Taiwan's scenario runs on its trade by code. Food products keep the averages by code (by subheading they cover
    78.3% of the group's trade against 92.7%), footwear takes those by subheading (97.1% against 96.0%)."""
    own = store.ordinary_rates("TWN")
    assert (own["Food Products"]["scenario_basis"], own["Footwear"]["scenario_basis"]) == ("code", "subheading")
    assert round(own["Footwear"]["weighted_average_with_ave_hts8"], 2) == 5.22
    html = browser.text("/country/TWN")
    for words in ("Scenario starts from", "Covered, by code", "Covered, by subheading",
                  "AVE by code: by subheading covers 78.3%, more than 1 point under the 92.7% by code",
                  "AVE by subheading: covers 97.1%, at least the 96.0% by code",
                  "less 1 point; otherwise those by code", "own trade by code, with AVE by subheading",
                  "own trade by code, with AVE by code"):
        assert words in html, words


def test_a_file_without_the_scenario_columns_falls_back_to_the_averages_by_code():
    from tariffatlas import analysis
    assert analysis.ordinary_basis({"scenario_basis": "subheading", "weighted_average_with_ave": 3.0}) == "subheading"
    assert analysis.ordinary_basis({"scenario_basis": "", "weighted_average_with_ave": 3.0}) == "code"
    assert analysis.ordinary_basis({"weighted_average_with_ave": None, "weighted_average": 2.0}) == "ad valorem"
    assert analysis.ordinary_basis({}) == "ad valorem"
