"""The automotive Appendix to USMCA Annex 4-B as stored data: Articles 1, 3, 6 and 7 and Tables A.1 and A.2 cut from the
Chapter 4 PDF, Table A.1 and the thresholds of the four tests as dbt seeds quoting that text word for word, and both
read through SQL in the SQLite book. Three rows of Table A.1 are held to words typed by hand from page 4-B-1-34."""
import csv
import re

import pytest

from tariffatlas.paths import AUTOMOTIVE_CORE_PARTS, AUTOMOTIVE_THRESHOLDS, DATA
from tariffatlas.sources import usmca

APPENDIX = DATA / "usmca" / "appendix_automotive.txt"


@pytest.fixture(scope="module")
def stored():
    return APPENDIX.read_text(encoding="utf-8")


def rows(path):
    with open(path, encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


# -- the seeds and the stored text --------------------------------------------------------------------------------

def test_table_a1_has_17_rows_and_three_of_them_read_by_hand_from_the_pdf(stored):
    seed = rows(AUTOMOTIVE_CORE_PARTS)
    assert len(seed) == 17
    assert [r["position"] for r in seed] == [str(n) for n in range(1, 18)]
    lines = stored.splitlines()
    # Typed from page 4-B-1-34 of the Chapter 4 PDF, row by row.
    by_hand = {
        "8407.34": ("no", "8407.34 Reciprocating piston engines of a kind used for the propulsion of vehicles of "
                          "Chapter 87, of a cylinder capacity exceeding 1,000 cc"),
        "8507.60": ("no", "8507.60 Lithium-ion batteries"),
        "8708.29": ("yes", "Ex 8708.29 Body stampings"),
    }
    seeded = {r["subheading"]: r for r in seed}
    for subheading, (ex, row) in by_hand.items():
        assert row in lines
        assert (seeded[subheading]["ex"], seeded[subheading]["table_row"]) == (ex, row)
        assert row.endswith(seeded[subheading]["description"])
    assert sum(r["ex"] == "yes" for r in seed) == 3                 # Ex 8408.20, Ex 8708.29, Ex 8708.99


def test_every_core_part_row_is_a_row_of_the_stored_table(stored):
    seed = rows(AUTOMOTIVE_CORE_PARTS)
    parsed = usmca.core_parts(stored)
    assert [(p["subheading"], p["row"]) for p in parsed] == [(r["subheading"], r["table_row"]) for r in seed]
    table = stored[stored.index("TABLE A.1"):stored.index("TABLE A.2")]
    assert all(r["table_row"] in table.splitlines() for r in seed)


def test_every_threshold_quotes_the_stored_text_and_names_its_figure(stored):
    flat = usmca.appendix_flat(stored)
    seed = rows(AUTOMOTIVE_THRESHOLDS)
    assert len(seed) == 15
    for r in seed:
        assert r["quote"] in flat, r["measure"]
        value = float(r["value"])
        printed = "US$%g" % value if r["unit"].startswith("US dollars") else "%g percent" % value
        if r["unit"] == "percentage points":
            printed = "%g percentage points" % value
        assert printed in r["quote"], (r["measure"], printed)
    found = {(r["measure"], r["vehicle"]): float(r["value"]) for r in seed}
    assert found[("vehicle_rvc_net_cost", "passenger vehicle")] == found[("vehicle_rvc_net_cost", "light truck")] == 75
    assert found[("lvc", "passenger vehicle")] == 40 and found[("lvc", "light truck")] == 45
    assert found[("lvc_material_manufacturing", "passenger vehicle")] == 25
    assert found[("lvc_material_manufacturing", "light truck")] == 30
    assert found[("steel_originating", "both")] == found[("aluminum_originating", "both")] == 70
    assert found[("high_wage_rate", "both")] == 16


def test_the_stored_appendix_keeps_the_articles_tables_and_footnotes_the_tests_rest_on(stored):
    for heading in ("Article 1: Definitions", "Article 3: Regional Value Content for Passenger Vehicles",
                    "Article 6: Steel and Aluminum", "Article 7: Labor Value Content", "TABLE A.1", "TABLE A.2",
                    "Footnotes"):
        assert heading in stored
    assert "Article 2:" not in stored and "Article 4:" not in stored and "TABLE B" not in stored
    assert not re.search(r"^4-B-1-\d+$", stored, re.M)               # no page numbers
    assert "light truck means a vehicle of subheading 8704.21 or 8704.31" in stored
    assert [p for p, _ in usmca.super_core_parts(stored)] == [
        "ENGINE", "TRANSMISSION", "BODY AND CHASSIS", "AXLE", "SUSPENSION SYSTEM", "STEERING SYSTEM", "ADVANCED BATTERY"]
    notes = stored[stored.index("\nFootnotes\n"):]
    assert re.findall(r"^(\d+) ", notes, re.M) == ["51", "52", "53", "54", "55", "73", "74", "75", "76", "77", "78",
                                                   "79", "80", "81"]


def test_the_excerpt_joins_a_paragraph_across_a_page_and_gathers_its_footnote():
    text = "\n".join([
        "Section C: Revised Tariff Items", "", "APPENDIX", "", "Article 1:  Definitions", "",
        "light truck means a vehicle of subheading 8704.21 or 8704.31;53", "", "Article 2:  Rules", "",
        "Article 3:  Regional Value Content", "", "1. the requirement for a passenger vehicle is 75 percent under",
        " " * 40, "53  A vehicle that is solely or principally for off -road use.", "", "4-B-1-2",
        "the net cost method.", "", "Article 4:  Heavy Trucks", "", "Article 6:  Steel and Aluminum", "",
        "1. at least 70 percent of steel purchases.", "", "Article 8:  Transitions", "",
        "TABLE A.1", "CORE PARTS FOR PASSENGER VEHICLES AND LIGHT TRUCKS", "HS 2012 DESCRIPTION",
        "8706.00 Chassis fitted with engines, for the motor vehicles of heading 87.03 or subheading",
        "8704.21 or 8704.31", "Ex 8708.29 Body stampings", "TABLE A.2", "ENGINE Heads, Blocks", "TABLE B", ""])
    excerpt = usmca.appendix_excerpt(text)
    assert "1. the requirement for a passenger vehicle is 75 percent under the net cost method." in excerpt
    assert "53 A vehicle that is solely or principally for off-road use." in excerpt
    assert [p["row"] for p in usmca.core_parts(excerpt)] == [
        "8706.00 Chassis fitted with engines, for the motor vehicles of heading 87.03 or subheading 8704.21 or 8704.31",
        "Ex 8708.29 Body stampings"]


def test_the_book_reads_table_a1_and_the_thresholds_through_sql(store):
    book = store.book
    assert len(book.core_parts()) == 17
    stamping = book.core_part("8708.29.50")
    assert (stamping.printed, stamping.ex, stamping.position, stamping.description) == ("8708.29", 1, 12, "Body stampings")
    assert book.core_part("8703.23.01") is None and book.core_part("8708.30") is None
    car, truck = book.automotive_requirements("passenger vehicle"), book.automotive_requirements("light truck")
    assert (car["lvc"].value, car["lvc_material_manufacturing"].value) == (40, 25)
    assert (truck["lvc"].value, truck["lvc_material_manufacturing"].value) == (45, 30)
    assert car["steel_originating"].provision == "Article 6.1(a)" and truck["high_wage_rate"].value == 16
    assert list(car)[0] == "vehicle_rvc_net_cost"                    # ordered as the four tests
