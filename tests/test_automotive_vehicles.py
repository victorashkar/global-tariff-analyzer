"""The four tests the automotive Appendix to USMCA Annex 4-B sets a passenger vehicle or light truck, worked by hand on
the origin page, through the origin workbook's Automotive sheet (tests/formula_evaluator.py) and in the table of the
PowerPoint brief of the origin check. Excel and PowerPoint were not available, so the files were read back with
openpyxl and python-pptx only.

The car of docs/HOW_IT_WORKS.md (origin_pages.AUTO_EXAMPLE), by hand:

    (a) net cost 30,000 - 2,000 = 28,000; (28,000 - 7,000) / 28,000 = 75%            at least 75%: met
    (b) engine (4,000 - 800) / 4,000 = 80%, gear box (2,500 - 700) / 2,500 = 72%,
        suspension 1,200 / 1,500 = 80%, body stampings 1,600 / 2,000 = 80%;
        the gear box is short alone, the super-core (10,000 - 2,200) / 10,000 = 78%    at least 75%: met
    (c) steel 36,000,000 / 50,000,000 = 72%, aluminum 7,500,000 / 10,000,000 = 75%     at least 70% each: met
    (d) 5,600 + 1,400 + 560 = 7,560 from plants paying US$16 or more (the seats plant
        at US$8.20 is left out); 7,560 / 28,000 = 27 points; 135 / 1,500 = 9 points;
        assembly credit 5; 27 + 9 + 5 = 41                                             at least 40: met

With originating steel of 32,500,000 the share is 65% and the car fails (c); with R&D and IT wages of 90,000,000 the
technology points are 6 and the content 27 + 6 + 5 = 38, short of 40; as a light truck whose engine plant sells it
6,440, 6,440 + 1,400 + 560 = 8,400 / 28,000 = 30 points (the light truck's minimum) and 30 + 9 + 5 = 44, short of 45.
"""
import io
import re
import sys
from pathlib import Path
from urllib.parse import urlencode

import pytest
from openpyxl import load_workbook
from pptx import Presentation

sys.path.insert(0, str(Path(__file__).resolve().parent))
from formula_evaluator import Evaluator                       # noqa: E402
from tariffatlas.customs import automotive, origin_deck, origin_workbook  # noqa: E402
from tariffatlas.web import origin_pages                      # noqa: E402


# -- the four tests, by hand -------------------------------------------------------------------------------------

def vehicle_of(store, example, **changes):
    result = origin_pages.assess(dict(example, **changes), store)
    assert result["problem"] is None, result["problem"]
    return result, result["vehicle"]


def test_the_car_of_how_it_works_meets_the_four_tests_by_the_hand_figures(store):
    _, car = vehicle_of(store, origin_pages.AUTO_EXAMPLE)
    assert car.verdict == "meets"
    assert car.rvc == 75.0                                           # 21,000 / 28,000
    assert [p.content for p in car.parts] == [80.0, 72.0, 80.0, 80.0]
    assert car.super_core == (10000, 2200, 78.0)
    assert car.each_part_passes is False and car.test("core").passes  # the gear box alone fails; the super-core holds
    assert (car.steel_share, car.aluminum_share) == (72.0, 75.0)
    assert car.high_wage_total == 7560                               # the US$8.20 seats plant is left out
    assert (round(car.material_points, 9), round(car.technology_points, 9), car.assembly_points) == (27, 9, 5)
    assert round(car.lvc, 9) == 41


def test_a_car_at_75_percent_buying_65_percent_originating_steel_fails(store):
    _, car = vehicle_of(store, origin_pages.AUTO_STEEL_EXAMPLE)
    assert car.rvc == 75.0 and car.test("rvc").passes
    assert car.steel_share == 65.0                                   # 32,500,000 / 50,000,000
    assert [t.status for t in car.tests] == ["met", "met", "not met", "met"]
    assert car.verdict == "fails"


def test_a_car_at_38_percent_labor_value_content_fails(store):
    _, car = vehicle_of(store, origin_pages.AUTO_LVC_EXAMPLE)
    assert round(car.technology_points, 9) == 6                      # 90,000,000 / 1,500,000,000
    assert round(car.lvc, 9) == 38                                   # 27 + 6 + 5
    assert [t.status for t in car.tests] == ["met", "met", "met", "not met"]
    assert car.verdict == "fails"


def test_a_light_truck_at_44_percent_fails_where_a_car_would_pass(store):
    _, truck = vehicle_of(store, origin_pages.TRUCK_EXAMPLE)
    assert truck.high_wage_total == 8400                             # 6,440 + 1,400 + 560
    assert round(truck.material_points, 9) == 30 and round(truck.lvc, 9) == 44
    assert truck.threshold("lvc") == 45 and truck.verdict == "fails"
    _, car = vehicle_of(store, origin_pages.TRUCK_EXAMPLE, auto_vehicle="passenger vehicle", hts="8703.23.01")
    assert round(car.lvc, 9) == 44 and car.verdict == "meets"


def test_technology_counts_at_most_10_points_and_a_battery_is_left_out_of_the_75(store):
    _, car = vehicle_of(store, origin_pages.AUTO_EXAMPLE, auto_technology_wages="180000000",
                        auto_parts=origin_pages.AUTO_EXAMPLE["auto_parts"] + "\n8507.60.00, 9000, 6000, battery pack")
    assert round(car.technology_raw, 9) == 12 and car.technology_points == 10
    assert car.parts[-1].battery and car.super_core == (10000, 2200, 78.0)
    assert any("Article 3.3" in line for line in car.test("core").lines)


def test_a_part_off_table_a1_or_more_originating_metal_than_bought_is_refused(store):
    result = origin_pages.assess(dict(origin_pages.AUTO_EXAMPLE, auto_parts="8708.30, 1000, 100, brakes"), store)
    assert "8708.30 is not a core part of Table A.1" in result["problem"]
    result = origin_pages.assess(dict(origin_pages.AUTO_EXAMPLE, auto_steel_originating="60000000"), store)
    assert "more than all steel purchases" in result["problem"]


def test_missing_figures_leave_a_test_not_tested_and_the_vehicle_not_shown_to_meet(store):
    example = {k: v for k, v in origin_pages.AUTO_EXAMPLE.items() if not k.startswith("auto_aluminum")}
    _, car = vehicle_of(store, example)
    assert car.test("steel").passes is None and car.verdict == "incomplete"


# -- on the page, in the workbook and in the brief -------------------------------------------------------------------

def text_of(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


@pytest.mark.parametrize("example, verdict, lines", [
    (origin_pages.AUTO_EXAMPLE, "The passenger vehicle meets all four tests",
     ["(NC - VNM) / NC = (28,000 - 7,000) / 28,000 = 75%, against at least 75%.",
      "Super-core (Article 3.9, the parts as one): (10,000 - 2,200) / 10,000 = 78%.",
      "Labor value content: 27 + 9 + 5 = 41%, against at least 40%."]),
    (origin_pages.AUTO_STEEL_EXAMPLE, "The passenger vehicle does not meet the Appendix : it fails Steel and aluminum",
     ["Steel: 32,500,000 originating of 50,000,000 purchased = 65%, against at least 70%."]),
    (origin_pages.AUTO_LVC_EXAMPLE, "The passenger vehicle does not meet the Appendix : it fails Labor value content",
     ["Technology: 90,000,000 / 1,500,000,000 = 6 points, counted 6 (at most 10).",
      "Labor value content: 27 + 6 + 5 = 38%, against at least 40%."]),
    (origin_pages.TRUCK_EXAMPLE, "The light truck does not meet the Appendix : it fails Labor value content",
     ["Material and manufacturing: 8,400 / 28,000 = 30 points (at least 30).",
      "Labor value content: 30 + 9 + 5 = 44%, against at least 45%."]),
])
def test_the_page_works_each_vehicle_by_hand(browser, example, verdict, lines):
    page = text_of(browser.text("/origin?" + urlencode(example)))
    assert verdict in page
    for line in lines:
        assert line in page
    assert "This is an invented example." in page
    assert "Article 6.1(a): “" not in page                       # quotes are <q> on the page, not typed marks
    assert "the vehicle producer’s purchases of steel by value in the territories of the Parties" in page


def test_the_page_says_section_b_sends_a_car_to_the_appendix_and_lists_table_a1(browser):
    page = text_of(browser.text("/origin?" + urlencode(dict(origin_pages.AUTO_EXAMPLE, auto_vehicle=""))))
    assert "Section B of Annex 4-B prints no rule for 8703.23.01" in page
    assert "Choose the kind of vehicle in the form" in page
    assert "the 17 core parts of a passenger vehicle or light truck" in page and "Ex 8708.99 Chassis frames" in page


def test_the_csv_export_carries_a_row_per_test(browser):
    found = browser.rows("/export/origin.csv?" + urlencode(origin_pages.TRUCK_EXAMPLE))
    appendix = {r["method"]: (r["content_percent"], r["passes"]) for r in found if r["method"].startswith("Appendix")}
    assert appendix["Appendix: Steel purchases originating"] == ("72", "met")
    assert appendix["Appendix: Labor value content"] == ("44", "not met")


def workbook(store, example):
    result = origin_pages.assess(example, store)
    return load_workbook(io.BytesIO(origin_workbook.origin_workbook(store, result)))


@pytest.mark.parametrize("example, rvc, steel, lvc, verdict", [
    (origin_pages.AUTO_EXAMPLE, 1, 1, 1, "meets"),
    (origin_pages.AUTO_STEEL_EXAMPLE, 1, 0, 1, "does not meet"),
    (origin_pages.AUTO_LVC_EXAMPLE, 1, 1, 0, "does not meet"),
    (origin_pages.TRUCK_EXAMPLE, 1, 1, 0, "does not meet"),
])
def test_the_workbooks_automotive_sheet_reaches_each_verdict_by_its_formulas(store, example, rvc, steel, lvc, verdict):
    book = workbook(store, example)
    assert "Automotive" in book.sheetnames and book.sheetnames.index("Automotive") == 1
    calc = Evaluator(book)
    assert (calc.name("RVC_met"), calc.name("Core_parts_met"), calc.name("Steel_aluminum_met"),
            calc.name("LVC_met")) == (rvc, 1, steel, lvc)
    assert calc.name("Automotive_verdict") == verdict
    assert calc.name("Vehicle_RVC") == 0.75 and calc.name("Super_core_RVC") == pytest.approx(0.78)
    _, vehicle = vehicle_of(store, example)
    assert 100 * calc.name("Steel_share") == pytest.approx(vehicle.steel_share)
    assert 100 * calc.name("Labor_value_content") == pytest.approx(vehicle.lvc)


def test_the_workbooks_tests_are_formulas_and_the_vehicle_type_switches_the_thresholds(store):
    book = workbook(store, origin_pages.TRUCK_EXAMPLE)
    sheet = book["Automotive"]
    names = book.defined_names
    for name in ("RVC_met", "Core_parts_met", "Steel_aluminum_met", "LVC_met", "Automotive_verdict", "LVC_threshold",
                 "Material_points", "Technology_points"):
        ref = names[name].attr_text.split("!")[1].replace("$", "")
        assert str(sheet[ref].value).startswith("="), name
    calc = Evaluator(book)
    assert (calc.name("LVC_threshold"), calc.name("LVC_material_threshold")) == (0.45, 0.3)
    calc.set_name("Vehicle_type", "passenger vehicle")                # the same figures as a car: 44 >= 40
    assert (calc.name("LVC_threshold"), calc.name("LVC_met"), calc.name("Automotive_verdict")) == (0.4, 1, "meets")
    calc.set_name("Steel_originating", 32500000)                      # and 65% steel fails it
    assert (calc.name("Steel_aluminum_met"), calc.name("Automotive_verdict")) == (0, "does not meet")


def test_the_workbook_leaves_the_seats_plant_out_at_8_dollars_20_an_hour(store):
    book = workbook(store, origin_pages.AUTO_EXAMPLE)
    calc = Evaluator(book)
    assert calc.name("High_wage_total") == 7560
    calc.set_name("High_wage_rate", 8)                               # a lower wage line takes the seats plant in
    assert calc.name("High_wage_total") == 10560
    assert calc.name("Material_points") == pytest.approx(10560 / 28000)


def deck(browser, example):
    response = browser.client.get("/export/origin.pptx?" + urlencode(example))
    assert response.status_code == 200 and response.mimetype == origin_deck.MIMETYPE
    return Presentation(io.BytesIO(response.data))


def table_rows(slide):
    tables = [s.table for s in slide.shapes if s.has_table]
    return [[c.text for c in row.cells] for row in tables[0].rows]


@pytest.mark.parametrize("example, figures, results", [
    (origin_pages.AUTO_EXAMPLE, ["75%", "78%", "72%", "75%", "41%"], ["met"] * 5),
    (origin_pages.AUTO_STEEL_EXAMPLE, ["75%", "78%", "65%", "75%", "41%"], ["met", "met", "not met", "met", "met"]),
    (origin_pages.AUTO_LVC_EXAMPLE, ["75%", "78%", "72%", "75%", "38%"], ["met", "met", "met", "met", "not met"]),
    (origin_pages.TRUCK_EXAMPLE, ["75%", "78%", "72%", "75%", "44%"], ["met", "met", "met", "met", "not met"]),
])
def test_the_brief_shows_the_four_tests_as_an_editable_chart_and_a_table(browser, example, figures, results):
    slides = list(deck(browser, example).slides)
    titles = [s.shapes.title.text for s in slides]
    assert titles[0] == "USMCA origin brief" and titles[1].startswith("The Appendix's four tests")
    tests = slides[1]
    chart = next(s.chart for s in tests.shapes if s.has_chart)
    assert chart.chart_type is not None and len(chart.plots[0].categories) == 5
    vehicle, asked = [list(series.values) for series in chart.series]
    assert vehicle == [float(f.rstrip("%")) for f in figures]
    assert asked[2:4] == [70.0, 70.0]
    table = table_rows(tests)
    assert table[0] == ["Test", "Vehicle", "Asked", "Result", "Rule"]
    assert [r[1] for r in table[1:]] == figures and [r[3] for r in table[1:]] == results
    assert [r[4] for r in table[1:]] == ["Article 3.1(d)", "Article 3.2(d)", "Article 6.1(a)", "Article 6.1(b)",
                                         "Article 7.2" if example is origin_pages.TRUCK_EXAMPLE else "Article 7.1(d)"]
    notes = tests.notes_slide.notes_text_frame.text
    assert "Article 6.1(a): “at least 70 percent of: (a) the vehicle producer’s purchases of steel" in notes


def test_the_brief_has_the_core_parts_and_labor_value_content_slides(browser):
    slides = list(deck(browser, origin_pages.TRUCK_EXAMPLE).slides)
    core = table_rows(slides[2])
    assert core[-1] == ["Super-core (Article 3.9)", "all above", "10,000", "2,200", "78.00%"]
    assert ["gear box", "8708.40", "2,500", "700", "72.00%"] in core
    lvc = [[c.text for c in row.cells] for row in [s.table for s in slides[3].shapes if s.has_table][1].rows]
    assert lvc[1:] == [["Material and manufacturing", "30.00", "at least 30"], ["Technology", "9.00", "at most 10"],
                       ["Assembly credit", "5.00", "at most 5"], ["Labor value content", "44.00", "at least 45"]]


def test_the_brief_of_a_good_that_is_not_a_vehicle_has_no_automotive_slides(browser):
    slides = list(deck(browser, origin_pages.SHIFT_EXAMPLE).slides)
    assert [s.shapes.title.text for s in slides] == ["USMCA origin brief",
                                                     "Regional value content at the agreement's usual thresholds"]


def test_the_rows_helper_keeps_steel_and_aluminum_apart(store):
    _, car = vehicle_of(store, origin_pages.AUTO_STEEL_EXAMPLE)
    assert [(r[0], r[3]) for r in automotive.rows(car)][2:4] == [("Steel purchases originating", "not met"),
                                                                 ("Aluminum purchases originating", "met")]
