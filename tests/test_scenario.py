"""The scenario page: rows of (country, product group, duty) run by many-origin CES, worked by hand, and checked on the
page, in the JSON the page's script reads and in the workbook's formulas.

The hand-worked case (docs/HOW_IT_WORKS.md, "Several duties at once"): 20 extra points on China's and 10 on Vietnam's
Textiles and Clothing, at the page's sigma 2.53 and eta 1.53. From the committed data:

    US imports of the group from the world   T = $114,567,918,880 at 8.68% (WITS, applied, trade-weighted)
    China     M = $28,744,402,860 at 10.56%, the duty reaching 99.9970514% of it (trade by code)
    Vietnam   M = $15,456,529,410 at 13.01%, the duty reaching 99.9997627%
    others    M = T - 28,744,402,860 - 15,456,529,410 = $70,366,986,610, at the rate that keeps the world's 8.68%:
              (0.0868 x 114,567,918,880 - 0.1056 x 28,744,402,860 - 0.1301 x 15,456,529,410) / 70,366,986,610
              = 0.0696092326

    extra rate         China 0.20 x 0.999970514 = 0.1999941028; Vietnam 0.10 x 0.999997627 = 0.0999997627
    spending           China 28,744,402,860 x 1.1056 = 31,779,811,802; Vietnam 17,467,423,886; others 75,265,178,551
                       total 124,512,414,239, so the shares are 0.255234, 0.140287 and 0.604479
    cost factor        China (1.1056 + 0.1999941) / 1.1056 = 1.180892; Vietnam 1.088488; others 1
    price index        (0.255234 x 1.180892^-1.53 + 0.140287 x 1.088488^-1.53 + 0.604479)^(1 / -1.53) = 1.051828
    change             M x (k^-2.53 x P^(2.53 - 1.53) - 1):
                       China   28,744,402,860 x (0.656611 x 1.051828 - 1) = -$8,892,314,982
                       Vietnam 15,456,529,410 x (0.806931 x 1.051828 - 1) = -$2,337,756,688
                       others  70,366,986,610 x (1.051828 - 1)           = +$3,646,954,472
    duty collected     0.1999941 x (28,744,402,860 - 8,892,314,982) + 0.0999998 x (15,456,529,410 - 2,337,756,688)
                       = 3,970,300,504 + 1,311,874,159 = $5,282,174,663
    US imports lost    8,892,314,982 + 2,337,756,688 - 3,646,954,472 = $7,583,117,198
    trade diverted     $3,646,954,472, the other origins' gain
"""
import io
from urllib.parse import urlencode

import pytest
from formula_evaluator import Evaluator
from openpyxl import load_workbook

from tariffatlas import diversion, scenario, trade_shift

GROUP = "Textiles and Clothing"
TWO_ROWS = [("country", "CHN"), ("group", GROUP), ("mode", "points"), ("duty", "20"),
            ("country", "VNM"), ("group", GROUP), ("mode", "points"), ("duty", "10")]
QUERY = urlencode(TWO_ROWS)
HAND = {"China": -8892314982, "Vietnam": -2337756688, "Every other origin": 3646954472}
TILES = {"duty": 5282174663, "lost": 7583117198, "diverted": 3646954472, "before": 114567918880}


class Args(dict):
    def getlist(self, name):
        return self.get(name, [])


def rows_of(store, **columns):
    return scenario.read_rows(store, Args(columns), scenario.modelled_countries(store))


def test_the_two_row_scenario_worked_by_hand(store):
    T, rate = 114567918880.0, 0.0868
    china, vietnam = (28744402860.0, 0.1056, 0.999970514), (15456529410.0, 0.1301, 0.999997627)
    others = T - china[0] - vietnam[0]
    other_rate = (rate * T - china[0] * china[1] - vietnam[0] * vietnam[1]) / others
    assert others == 70366986610.0 and other_rate == pytest.approx(0.0696092326, abs=1e-10)
    extra = [0.20 * china[2], 0.10 * vietnam[2], 0.0]
    imports, rates = [china[0], vietnam[0], others], [china[1], vietnam[1], other_rate]
    spent = [m * (1 + t) for m, t in zip(imports, rates)]
    shares = [s / sum(spent) for s in spent]
    assert [round(s, 6) for s in shares] == [0.255234, 0.140287, 0.604479]
    k = [(1 + t + d) / (1 + t) for t, d in zip(rates, extra)]
    assert [round(x, 6) for x in k] == [1.180892, 1.088488, 1.0]
    index = sum(s * x ** (1 - 2.53) for s, x in zip(shares, k)) ** (1 / (1 - 2.53))
    assert round(index, 6) == 1.051828
    changes = [m * (x ** -2.53 * index ** (2.53 - 1.53) - 1) for m, x in zip(imports, k)]
    assert [round(c) for c in changes] == list(HAND.values())

    result = scenario.run(store, rows_of(store, country=["CHN", "VNM"], group=[GROUP, GROUP],
                                         mode=["points", "points"], duty=["20", "10"]))
    (market,) = result["markets"]
    assert market["world_imports"] == T and market["world_rate"] == rate
    by_name = {c["name"]: c for c in market["origins"]}
    assert {n: round(c["change"]) for n, c in by_name.items()} == HAND
    assert by_name["China"]["covered"] == china[2] and by_name["Vietnam"]["imports"] == vietnam[0]
    assert [round(by_name[n]["share"], 6) for n in HAND] == [0.255234, 0.140287, 0.604479]
    assert {k: round(v) for k, v in result["tiles"].items()} == TILES
    # Diverted trade is the gain of the origins without a duty; what the two lose beyond it leaves the group.
    assert result["tiles"]["lost"] == pytest.approx(-sum(changes), abs=1e-3)


def test_the_page_the_json_and_the_workbook_give_the_hand_worked_figures(browser, client):
    data = client.get("/api/scenario?" + QUERY).get_json()
    assert data["ok"] and {k: round(t["value"]) for k, t in data["tiles"].items()} == TILES
    assert {o["name"]: round(o["change"]) for o in data["origins"]} == HAND
    assert [o["name"] for o in data["origins"]] == ["China", "Vietnam", "Every other origin"]   # largest loss first
    page = browser.text("/scenario?" + QUERY)
    for text in ("$5.3 billion", "$7.6 billion", "$3.6 billion", "-$8.9 billion", "-$2.3 billion", "$114.6 billion"):
        assert text in page
    assert [t["text"] for t in (data["tiles"][k] for k in ("duty", "lost", "diverted"))] == \
        ["$5.3 billion", "$7.6 billion", "$3.6 billion"]
    response = client.get("/export/scenario.xlsx?" + QUERY)
    assert response.status_code == 200
    book = load_workbook(io.BytesIO(response.data))
    calc = Evaluator(book)
    assert {name: round(calc.name(name.capitalize())) for name in TILES} == TILES
    sheet = book["Impact"]
    assert sheet["N5"].value.startswith("=D5*(K5^(-Sigma)")                      # a formula, not a value
    assert sheet["G5"].value.startswith("=IF(Scenario!$E$8=")                    # over the scenario's input
    changes = {calc.value("Impact", "B%d" % r): round(calc.value("Impact", "N%d" % r)) for r in (5, 6, 7)}
    assert changes == HAND


def test_the_workbook_works_a_changed_duty_out_again(client):
    book = load_workbook(io.BytesIO(client.get("/export/scenario.xlsx?" + QUERY).data))
    calc = Evaluator(book)
    calc.set("Scenario", "F9", 0)                     # Vietnam's duty to nothing: China alone against the rest
    one = client.get("/api/scenario?" + urlencode(TWO_ROWS[:4] + [("country", "VNM"), ("group", GROUP),
                                                                    ("duty", "0")])).get_json()
    assert calc.name("Lost") == pytest.approx(one["tiles"]["lost"]["value"], rel=1e-12)
    calc.set("Scenario", "E8", "total")               # China at 20% in all: 20 - 10.56 = 9.44 points
    calc.set("Scenario", "F8", 20)
    assert calc.value("Impact", "G5") == pytest.approx(20 - 10.56)


@pytest.mark.parametrize("iso3,points", [("CHN", 20.0), ("CAN", 10.0), ("TWN", 15.0), ("VNM", None)])
def test_one_row_equals_the_country_scenario_at_that_rate(store, iso3, points):
    """One row on all of a country's groups is its scenario on the country's diversion page (two-level CES, linked
    from the country page), at the rate typed or, blank, at its live heading."""
    duty = "" if points is None else "%g" % points
    result = scenario.run(store, rows_of(store, country=[iso3], group=[scenario.ALL], mode=["points"], duty=[duty]))
    page = trade_shift.run(store, iso3, points=points)["totals"]["ces"]
    mine = sum(c["change"] for c in result["cells"] if c["iso3"] == iso3)
    others = sum(c["change"] for c in result["cells"] if c["iso3"] is None)
    assert mine == pytest.approx(page["target"], rel=1e-12)
    assert others == pytest.approx(page["rest"], rel=1e-9)


def test_many_origin_ces_of_two_origins_is_the_two_origin_ces():
    market = diversion.Market(100.0, 300.0, 0.05, 0.03, 0.2)
    two = diversion.ces(market)
    many = diversion.ces_many([diversion.Origin(100.0, 0.05, 0.2), diversion.Origin(300.0, 0.03)])
    assert many == [pytest.approx(two.target), pytest.approx(two.rest)]


def test_a_row_for_one_group_wins_over_the_countrys_all_groups_row(store):
    rows = rows_of(store, country=["CHN", "CHN"], group=[scenario.ALL, GROUP], mode=["points", "points"],
                   duty=["10", "50"])
    cells = {c["group"]: c for c in scenario.run(store, rows)["cells"] if c["iso3"] == "CHN"}
    assert cells[GROUP]["points"] == 50 and cells["Footwear"]["points"] == 10


def test_a_total_rate_adds_only_what_is_above_the_ordinary_rate(store):
    rows = rows_of(store, country=["CHN"], group=[GROUP], mode=["total"], duty=["20"])
    (china,) = [c for c in scenario.run(store, rows)["cells"] if c["iso3"] == "CHN"]
    assert china["points"] == pytest.approx(20 - 10.56)


@pytest.mark.parametrize("query,message", [
    ("country=XYZ&duty=10", "XYZ is not a country in the stored tables"),
    ("country=CHN&duty=-5", "Row 1: enter a duty between 0 and 300."),
    ("country=CHN&duty=lots", "Row 1: enter the duty as a number"),
    ("country=CHN&duty=nan", "Row 1: enter a duty between 0 and 300."),
    ("country=CHN&group=Spaceships&duty=5", "Spaceships is not a product group"),
    ("country=&duty=5", "Row 1 has a duty but no country"),
    ("country=CHN&duty=5&country=CHN&duty=6", "Row 2 repeats row 1"),
    ("country=CHN&mode=forever&duty=5", "either extra points or a total rate"),
    ("&".join("country=CHN&group=%s&duty=1" % i for i in range(31)), "at most 30 rows; this one has 31"),
])
def test_bad_input_gets_a_message_not_an_error_page(browser, client, query, message):
    page = browser.text("/scenario?" + query)
    assert message in page and 'role="alert"' in page
    response = client.get("/api/scenario?" + query)
    data = response.get_json()
    assert response.status_code == 200 and data["ok"] is False and any(message in e for e in data["errors"])
    export = client.get("/export/scenario.xlsx?" + query)
    assert export.status_code == 400 and message in export.get_data(as_text=True)


def test_thirty_rows_are_taken(client):
    countries = ["CHN", "VNM", "MEX", "CAN", "DEU", "JPN", "KOR", "IND", "THA", "ITA", "IRL", "CHE", "MYS", "FRA",
                 "GBR", "BRA", "IDN", "SGP", "ISR", "AUS", "PHL", "NLD", "BEL", "ESP", "SWE", "COL", "ZAF", "TUR",
                 "AUT", "POL"]
    query = urlencode([(k, v) for iso3 in countries for k, v in (("country", iso3), ("duty", "10"))])
    data = client.get("/api/scenario?" + query).get_json()
    assert data["ok"] and len(data["rows"]) == 30


def test_the_empty_page_shows_the_guide_and_one_blank_row(browser):
    page = browser.text("/scenario")
    assert 'id="guide"' in page and "How to use this page, in three steps" in page
    assert page.count("data-row>") == 2              # the blank row and the template a script copies
    assert "Add a row with a country to see the impact." in page
    assert 'href="/scenario"' in page                # in the site's navigation


def test_without_javascript_rows_are_removed_by_link_and_added_by_the_form(browser):
    page = browser.text("/scenario?" + QUERY)
    assert 'href="/scenario?country=VNM&amp;group=Textiles+and+Clothing&amp;mode=points&amp;duty=10"' in page
    added = browser.text("/scenario?" + QUERY + "&add=1")
    assert added.count("data-row>") == page.count("data-row>") + 1


def test_the_table_sorts_without_javascript(browser):
    page = browser.text("/scenario?" + QUERY + "&sort=imports&dir=desc")
    order = [page.index('data-origin="%s"' % name) for name in ("Every other origin", "China", "Vietnam")]
    assert order == sorted(order)
    assert 'data-sort="imports" aria-sort="descending"' in page


def test_the_page_cites_its_sources_with_dates(browser):
    page = browser.text("/scenario?" + QUERY)
    assert "World Bank WITS, United States of America imports from World" in page and "2026-12-10" in page
    assert page.count("retrieved") >= 3
