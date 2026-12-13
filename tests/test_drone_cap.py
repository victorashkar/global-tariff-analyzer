"""Duty caps and the order of stacking (ROADMAP 3): the drone headings of a country and a certification (US note
43(d), 9903.08.23 and 9903.08.24), the EU drones' 15% cap "including any duty rate under Column 1" against the car
parts list, and passenger vehicles against trucks.

The worked example throughout: a German docking-station part, HTS 8537.10.91.70 (column 1 rate 2.7%), $10,000 FOB by
sea, certified under note 43(d) (9903.08.24) and also on the car parts list (9903.94.05, + 25%). By hand:

    ordinary duty      2.7% x 10,000                                          =    270.00
    cap, 9903.08.24    MIN(100 points of 9903.08.21, 15 - 2.7 = 12.3) x 10,000 =  1,230.00   column 1 + cap = 15%
    car parts          25% x 10,000, added after the cap                       =  2,500.00
    9903.05.39         the EU's section 301 heading; 9903.05.90 keeps car parts out of it      0.00
    duty                                                                          4,000.00   (40%)
    processing fee     0.3464% x 10,000 = 34.64 (between $34.58 and $670.86)
    harbor fee         0.125% x 10,000                                         =     12.50
    owed                                                                          4,047.14

Taken in the other order (the car parts duty first, then the cap over everything) the duty would be 15% of
$10,000 = $1,500. Proclamation 11055 sets the first order: the cap counts the column 1 rate and the drone duty
only (clause (4); note 43(d) sums those two), and clause (3) adds the drone duty to any other duty.
"""
import csv
import io
import re

import pytest
from openpyxl import load_workbook
from pptx import Presentation

from formula_evaluator import Evaluator
from tariffatlas import countries
from tariffatlas.customs import batch, deck, sharepoint, workbook
from tariffatlas.paths import DATA, ROOT
from tariffatlas.sources import list_notes

STORED = (DATA / "hts" / "notes_lists.txt").read_text(encoding="utf-8")
DRONE = {"origin": "DEU", "price": "10000", "terms": "FOB", "hts": "8537.10.91.70", "transport": "ocean",
         "product_lists": "9903.08.24 9903.94.05"}


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def overlap(heading_a, heading_b, partner=None):
    rows = read_csv(DATA / "history" / "list_pair_overlap.csv")
    newest = max(r["as_of"] for r in rows)
    return [r for r in rows if r["as_of"] == newest and (r["heading_a"], r["heading_b"]) == (heading_a, heading_b)
            and (partner is None or r["partner"] == partner)]


# The lists of note 43(d), against the stored chapter 99 text -------------------------------------------------------

def test_note_43d_gives_its_two_headings_the_codes_of_subdivision_c_each_once():
    """Note 43(d) prints no code: its headings apply "to articles provided for in subdivision (c) of this note".
    Subdivision (c) prints 16 codes in (1) to (3) and the 6 of (3) again in (4): 16 distinct codes, so 16 rows for
    each of 9903.08.23 and 9903.08.24, and 31 lists of 11,334 + 32 = 11,366 codes in all."""
    rows = list_notes.parse(STORED)
    by_key = {}
    for r in rows:
        by_key.setdefault(r["list_key"], []).append(r["entry"])
    assert len(by_key) == 31 and len(rows) == 11366
    subdivision_c = list(dict.fromkeys(by_key["43c"] + by_key["43d"]))
    assert len(by_key["43c"]) == 16 and len(by_key["43d"]) == 6 and len(subdivision_c) == 16
    assert by_key["43e"] == by_key["43f"] == subdivision_c
    assert "8537.10.9170" in by_key["43f"]                      # the docking-station part of the worked example
    headings = {r["list_key"]: r["heading"] for r in rows}
    assert (headings["43e"], headings["43f"]) == ("9903.08.23", "9903.08.24")
    # The same counts are stored for the dbt project.
    stored = read_csv(DATA / "hts" / "list_codes.csv")
    assert len(stored) == 11366
    assert sum(r["heading"] == "9903.08.24" for r in stored) == 16


def test_the_certification_is_the_condition_a_user_states():
    said = list_notes.statements(STORED)
    assert said["43e"] == said["43f"] == (
        "(d) Headings 9903.08.23 and 9903.08.24 apply to articles provided for in subdivision (c) of this note if "
        "substantially all the critical components and technology are the product of the United States, Japan, the "
        "Republic of Korea, Taiwan, Switzerland, Liechtenstein, a member nation of the European Union or the United "
        "Kingdom.")
    quote = next(r["quote"] for r in list_notes.parse(STORED) if r["list_key"] == "43f")
    assert quote.endswith("the sum of the column 1 rate of duty and the additional ad valorem rate of duty pursuant "
                          "to heading 9903.08.24 will total 15 percent ad valorem.")
    # Note 43(a) makes all six drone headings mutually exclusive, the two new ones too.
    alone = list_notes.exclusive(STORED)
    assert alone["43f"] == ["9903.08.21", "9903.08.22", "9903.08.23", "9903.08.25", "9903.08.26"]
    assert list_notes.excludes(STORED)["43f"] == []
    lists = {r["list_key"]: r for r in read_csv(DATA / "hts" / "lists.csv")}
    assert lists["43f"]["statement"] == said["43f"] and lists["43e"]["statement"] == said["43e"]


def test_the_eu_heading_reaches_each_member_nation_in_the_marts():
    """9903.08.24 names "EU" among its countries; the macro reaches() lists the 27 members as the app does."""
    macro = (ROOT / "warehouse" / "macros" / "reach.sql").read_text()
    body = macro.split("macro eu_members()", 1)[1].split("endmacro", 1)[0]
    assert set(re.findall(r"'([A-Z]{3})'", body)) == countries.EU_MEMBERS
    reached = {r["partner"] for r in read_csv(DATA / "history" / "scenario_list_coverage.csv")
               if r["heading"] == "9903.08.24"}
    assert {"DEU", "FRA", "ITA", "JPN", "KOR", "CHE", "TWN"} <= reached and not {"GBR", "CHN", "USA"} & reached
    assert {r["partner"] for r in read_csv(DATA / "history" / "scenario_list_coverage.csv")
            if r["heading"] == "9903.08.23"} == {"GBR"}


# The mart list_pair_overlap -----------------------------------------------------------------------------------------

def test_the_eu_drone_cap_against_the_car_parts_list_is_settled_by_the_proclamation(store):
    """Germany, machinery: 8537.10 has four subheadings (8537.10.30, .60, .80, .91) and 8537.10.91 five lines (.20,
    .30, .50, .60, .70). The car parts list names all of 8537.10; the drone list names the one line 8537.10.91.70,
    1/4 x 1/5 = 1/20 of the code. Germany sold the US $1,101,687,282 of 8537.10 in 2023, so 1/20 of it,
    $55,084,364.10, is on both lists. Once 'not settled' would have been the outcome of a total against an
    addition; the seed makes it 'cap, then add', quoting Proclamation 11055."""
    lines = [code for code, *_ in store.book.starting_with("853710", 100)]
    subheadings = {code[:10] for code in lines}
    assert sorted(subheadings) == ["8537.10.30", "8537.10.60", "8537.10.80", "8537.10.91"]
    assert [c for c in lines if c.startswith("8537.10.91.")] == [
        "8537.10.91.20", "8537.10.91.30", "8537.10.91.50", "8537.10.91.60", "8537.10.91.70"]
    trade = next(r for r in read_csv(DATA / "comtrade" / "partners" / "DEU.csv") if r["hs6"] == "853710")
    assert int(trade["value_usd"]) == 1101687282
    (row,) = [r for r in overlap("9903.08.24", "9903.94.05", "DEU") if r["product_group"] == "Mach and Elec"]
    assert float(row["both_usd"]) == pytest.approx(1101687282 / 20, abs=0.005) == 55084364.10
    assert int(row["codes_on_both"]) == 1
    assert row["on_both"] == "cap, then add" and row["on_both_document"] == "2026-16979"
    assert row["on_both_points"] == ""                             # it depends on the good's column 1 rate
    # The part after the cap is Germany's own on the car parts list: the EU's 9903.94.53, 15% in all.
    assert (float(row["cap_points"]), float(row["after_cap_points"])) == (15.0, 15.0)
    assert (row["rate_heading_b"], row["rate_kind_b"]) == ("9903.94.53", "total")
    assert "including any duty rate under Column 1" in row["on_both_basis"]
    rows = overlap("9903.08.24", "9903.94.05")
    assert len(rows) == 180 and len({r["partner"] for r in rows}) == 31        # 27 members, CHE, JPN, KOR, TWN
    assert {r["on_both"] for r in rows} == {"cap, then add"}
    assert not [r for r in read_csv(DATA / "history" / "list_pair_overlap.csv") if r["on_both"] == "cap, then add"
                and r["heading_a"] != "9903.08.24"]


def test_the_uk_drone_heading_adds_to_the_car_parts_duty():
    """The British rate is "no higher than 10 percent ad valorem", without the column 1 rate, and the schedule
    prints it as + 10%: both add, 35 points on a part on both lists."""
    rows = overlap("9903.08.23", "9903.94.05")
    assert {r["partner"] for r in rows} == {"GBR"} and {r["on_both"] for r in rows} == {"both add"}
    assert {float(r["on_both_points"]) for r in rows} == {35.0}
    assert {r["on_both_document"] for r in rows} == {"2026-16979"}


def test_passenger_vehicles_against_trucks_pay_one_duty(store):
    """8704.60 (electric goods vehicles) has one subheading, 8704.60.00, named by both note 33(b) (light trucks) and
    note 38(b) (medium- and heavy-duty vehicles): all of a partner's 8704.60 is on both lists. Canada sold the US
    $164,171,497 of it in 2023. Proclamation 10984, clause (9): one duty, 25 points, where the notes alone gave
    25 + 25. On Canada's trade the extra duty on these goods falls by 25% x 164,171,497 = $41,042,874.25."""
    assert [code for code, *_ in store.book.starting_with("870460", 10)] == ["8704.60.00.00"]
    trade = next(r for r in read_csv(DATA / "comtrade" / "partners" / "CAN.csv") if r["hs6"] == "870460")
    assert int(trade["value_usd"]) == 164171497
    (row,) = [r for r in overlap("9903.74.01", "9903.94.01", "CAN") if float(r["both_usd"]) > 0]
    assert float(row["both_usd"]) == 164171497.0
    assert row["on_both"] == "one of the two" and float(row["on_both_points"]) == 25.0
    assert row["on_both_document"] == "2025-19639" and "clause (9)" in row["on_both_basis"]
    assert round(0.25 * float(row["both_usd"]), 2) == 41042874.25
    rows = overlap("9903.74.01", "9903.94.01")
    assert round(sum(float(r["both_usd"]) for r in rows), 2) == 225425426.0
    assert {r["on_both"] for r in rows} == {"one of the two"}


# The shipment worksheet, the workbook and the brief ------------------------------------------------------------------

def test_the_worksheet_applies_the_cap_as_a_line_of_its_own(store):
    result = batch.assess_text(store, DRONE)
    lines = [(s.label, s.amount) for s in result.steps if s.part in ("duty", "chapter 99")]
    assert lines == [
        ("Ordinary duty (ad valorem)", 270.00),
        ("9903.08.24, Unmanned aircraft and components, cap of 15% with column 1", 1230.00),
        ("9903.94.05, Passenger vehicles, light trucks and parts", 2500.00),
        ("9903.05.39, Section 301 actions on 60 economies (forced-labor import bans)", 0.00)]
    cap = next(s for s in result.steps if s.label.startswith("9903.08.24"))
    assert cap.rule.startswith("cap: the column 1 rate (2.7%) and this heading together no higher than 15%: "
                               "MIN(100 points of heading 9903.08.21 without the cap, 15 - 2.7 = 12.3) = 12.3 points")
    assert "including any duty rate under Column 1" in cap.rule and "Proclamation 11055" in cap.rule
    added = next(s for s in result.steps if s.label.startswith("9903.94.05"))
    assert added.rule.startswith("adds 25 points after the cap of heading 9903.08.24")
    assert result.duty == 4000.00 and round(result.owed, 2) == 4047.14
    assert result.duty != 0.15 * 10000                     # the other order: the cap over everything, $1,500


def test_the_heading_the_cap_replaces_is_shown_and_not_counted(store):
    """A broker who also enters the uncertified heading 9903.08.21 (100%): note 43(a) allows one drone heading, and
    clause (1) charges 100 percent "unless a lower rate of duty applies pursuant to clause (4)". Before the cap rule
    the worksheet charged both, $10,000 + $1,230 + $2,500 + $270 + fees = $14,047.14 (the code of commit c8a810d,
    run on these inputs); now $4,047.14."""
    result = batch.assess_text(store, dict(DRONE, product_lists="9903.08.21 9903.08.24 9903.94.05"))
    replaced = next(s for s in result.steps if s.label.startswith("9903.08.21"))
    assert replaced.amount == 0.0 and not replaced.layer.counted
    assert "unless a lower rate of duty applies pursuant to clause (4)" in replaced.rule
    assert round(result.owed, 2) == 4047.14


def test_the_cap_is_zero_when_column_1_is_already_above_it(store):
    """At a typed column 1 rate of 20% the cap leaves nothing: MIN(100, 15 - 20) is below 0, so 0; the car parts
    duty still adds: 2,000 + 0 + 2,500 = 4,500."""
    result = batch.assess_text(store, dict(DRONE, hts="", rate="20%"))
    assert [s.amount for s in result.steps if s.part in ("duty", "chapter 99")][:3] == [2000.00, 0.00, 2500.00]
    assert result.duty == 4500.00


def test_the_workbook_computes_the_cap_with_a_live_min_over_named_inputs(store):
    result = batch.assess_text(store, DRONE)
    book = load_workbook(io.BytesIO(workbook.shipment_workbook(store, result)))
    formula = next(row[1].value for row in book["Worksheet"].iter_rows()
                   if row[0].value == "Heading 9903.08.24, cap of 15% with column 1")
    assert formula == ("=IF(Heading_9903_08_24_counted=1,ROUND(MAX(0,MIN(Heading_9903_08_24_uncapped/100*Customs_value,"
                       "Heading_9903_08_24/100*Customs_value-Ordinary_before_rounding)),2),0)")
    sheet = Evaluator(book)
    assert sheet.name("Heading_9903_08_24") == 15 and sheet.name("Heading_9903_08_24_uncapped") == 100
    assert sheet.name("Duty") == pytest.approx(4000.00, abs=1e-9)
    assert sheet.name("Owed") == pytest.approx(4047.14, abs=1e-9)
    # The inputs are live: at 20% column 1 the cap gives 0 and the duty is 2,000 + 2,500.
    sheet.set_name("Ad_valorem_rate", 0.20)
    assert sheet.name("Duty") == pytest.approx(4500.00, abs=1e-9)
    # The MIN is live too: with 5 points typed as the duty without the cap (no rate of clause (1) is that low; this
    # only moves the input) the 5 points are below the 12.3 the cap leaves, and are charged whole: 270 + 500 + 2,500.
    sheet = Evaluator(book)
    sheet.set_name("Ad_valorem_rate", 0.027)
    sheet.set_name("Heading_9903_08_24_uncapped", 5)
    assert sheet.name("Duty") == pytest.approx(3270.00, abs=1e-9)


def test_the_brief_shows_the_cap_line_with_its_rule(store):
    result = batch.assess_text(store, DRONE)
    presentation = Presentation(io.BytesIO(deck.shipment_deck(store, result)))
    duty = [s for s in presentation.slides if s.shapes.title is not None
            and s.shapes.title.text.startswith("Duty and fees")][0]
    (table,) = [[[c.text for c in row.cells] for row in shape.table.rows] for shape in duty.shapes if shape.has_table]
    rows = dict(table[1:])
    assert rows["Ordinary duty"] == "$270.00"
    assert rows["Heading 9903.08.24, cap of 15% with column 1"] == "$1,230.00"
    assert rows["Heading 9903.94.05"] == "$2,500.00"
    assert rows["Duty and fees owed"] == "$4,047.14"
    chart = next(shape.chart for shape in duty.shapes if shape.has_chart)
    bars = dict(zip(chart.plots[0].categories, chart.plots[0].series[0].values))
    assert bars["Heading 9903.08.24, cap of 15% with column 1"] == 1230.00
    notes = duty.notes_slide.notes_text_frame.text
    assert "Heading 9903.08.24, cap of 15% with column 1: cap: the column 1 rate (2.7%)" in notes
    sources = " ".join(c.text for s in presentation.slides for shape in s.shapes if shape.has_table
                       for row in shape.table.rows for c in row.cells)
    assert "including any duty rate under Column 1 of the HTSUS (Column 1 Duty Rate)." in sources


# SharePoint: a kept version the cap changes ---------------------------------------------------------------------------

def test_a_kept_version_whose_total_the_cap_changes_is_marked_changed(store):
    """A version kept on today's data with 9903.08.21, 9903.08.24 and 9903.94.05 was published at $14,047.14, what
    the worksheet gave before the cap rule (it charged 9903.08.21's 100 points beside the cap). Read back, it is
    worked out again at $4,047.14 and marked changed; a version of the same shipment without 9903.08.21, published
    at $4,047.14, is not."""
    from test_sharepoint import FakeGraph, library, listed
    kept_on = store.history.dates()[-1].isoformat()
    both = ("origin=DEU&price=10000&terms=FOB&hts=8537.10.91.70&transport=ocean&product_lists=9903.08.21"
            "&product_lists=9903.08.24&product_lists=9903.94.05")
    capped = "origin=DEU&price=10000&terms=FOB&hts=8537.10.91.70&transport=ocean&product_lists=9903.08.24" \
             "&product_lists=9903.94.05"
    old = listed("item-1", "drone-old", kept_on, 14047.14, "xlsx")
    old["fields"].update(KeptLink=both, Origin="DEU", HTSCode="8537.10.91.70")
    same = listed("item-2", "drone-capped", kept_on, 4047.14, "pptx")
    same["fields"].update(KeptLink=capped, Origin="DEU", HTSCode="8537.10.91.70")
    graph = FakeGraph([{"value": [old, same]}])
    reviews = {r.version_id: r for r in library(graph).review(store)}
    assert reviews["drone-old"].changed and reviews["drone-old"].changes == []
    assert reviews["drone-old"].today_total == 4047.14
    assert reviews["drone-old"].note == "Total 14047.14 when kept, 4047.14 on today's stored data (-10000.00)."
    assert not reviews["drone-capped"].changed
    assert [(r.url.split("/items/")[1].split("/")[0], r.json()) for r in graph.sent("PATCH")] == [
        ("item-1", {"ChangedSinceKept": sharepoint.CHANGED,
                    "ChangeNote": "Total 14047.14 when kept, 4047.14 on today's stored data (-10000.00)."})]
