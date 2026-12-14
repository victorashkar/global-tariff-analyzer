"""The trade-flow lines of the map (/api/flows), checked by hand against data/imf/us_imports.csv.

From the file (US imports, dollars, at customs value):

    MEX 2024 505,850,598,583   2025 534,873,535,391   the largest partner of 2025
    CHN 2024 438,947,386,145   2025 308,379,722,302
    CAN 2024 412,695,719,877   2025 382,960,302,417
    PRK 2022, 2024 and 2025 only (no 2023)

Widths, the largest partner 14 pixels:
    Mexico  14 x 534,873,535,391 / 534,873,535,391 = 14
    China   14 x 308,379,722,302 / 534,873,535,391 = 14 x 0.576547 = 8.0717
    Canada  14 x 382,960,302,417 / 534,873,535,391 = 14 x 0.715983 = 10.0238
Changes 2024 to 2025:
    Mexico  (534.874 - 505.851) / 505.851 = +5.74%   rose 5% to 20%
    China   (308.380 - 438.947) / 438.947 = -29.75%  fell more than 20%
    Canada  (382.960 - 412.696) / 412.696 = -7.21%   fell 5% to 20%
"""
import pytest

from tariffatlas import recorded
from tariffatlas.web import flowdata


def by_iso(data):
    return {c["iso3"]: c for c in data["countries"].values()}


@pytest.fixture(scope="module")
def flows(client):
    response = client.get("/api/flows")
    assert response.status_code == 200
    return response.get_json()


def test_the_latest_two_years_by_default_and_mexico_is_the_widest(flows):
    assert (flows["year"], flows["base"]) == (2025, 2024)
    assert flows["largest"] == {"iso3": "MEX", "name": "Mexico", "imports": 534873535391.0}
    lines = by_iso(flows)
    assert lines["MEX"]["width"] == 14
    assert max(c["width"] for c in lines.values() if c["imports"] is not None) == 14


@pytest.mark.parametrize("iso3, imports, before, width, change_pct, change_class", [
    ("MEX", 534873535391, 505850598583, 14.0, 5.74, 3),
    ("CHN", 308379722302, 438947386145, 8.0717, -29.75, 0),
    ("CAN", 382960302417, 412695719877, 10.0238, -7.21, 1),
])
def test_widths_and_changes_by_hand(flows, iso3, imports, before, width, change_pct, change_class):
    line = by_iso(flows)[iso3]
    assert line["imports"] == imports and line["before"] == before
    assert line["width"] == width
    assert round(line["change_pct"], 2) == change_pct
    assert flows["classes"][line["change_class"]]["label"] == flowdata.CLASSES[change_class]["label"]
    assert line["change_class"] == change_class


def test_the_same_figures_as_the_us_imports_page(flows, store):
    rows = {r["iso3"]: r for r in recorded.shift(store, 2024, 2025)["rows"]}
    lines = {k: v for k, v in by_iso(flows).items() if v["imports"] is not None}
    assert set(lines) == set(rows)
    assert len(lines) == 204
    for iso3, line in lines.items():
        assert line["imports"] == rows[iso3]["after"] and line["change_pct"] == rows[iso3]["change_pct"]


def test_a_country_with_no_figure_has_no_line_and_a_reason(flows):
    lines = by_iso(flows)
    assert lines["ESH"]["imports"] is None and "width" not in lines["ESH"]
    assert lines["ESH"]["why"] == "the IMF publishes no US imports from it (IMTS has no series for this partner)"
    assert lines["USA"]["why"] == "every line ends here: these are US imports"
    assert sum(1 for c in lines.values() if c["imports"] is None) == 31     # 30 with no IMF series and the US
    assert all(c["why"] for c in lines.values() if c["imports"] is None)


def test_a_partner_with_no_figure_for_the_earlier_year_keeps_its_line_without_a_change(client):
    lines = by_iso(client.get("/api/flows?year=2024&base=2023").get_json())
    assert lines["PRK"]["imports"] > 0 and lines["PRK"]["before"] is None
    assert lines["PRK"]["change_pct"] is None and lines["PRK"]["change_class"] is None
    gone = by_iso(client.get("/api/flows?year=2023&base=2022").get_json())["PRK"]
    assert gone["imports"] is None and gone["why"] == "the IMF publishes no US imports from it for 2023"


@pytest.mark.parametrize("pct, index", [
    (-29.7, 0), (-20.0, 1), (-5.01, 1), (-5.0, 2), (0, 2), (5.0, 2), (5.01, 3), (20.0, 3), (20.01, 4), (None, None)])
def test_class_edges(pct, index):
    assert flowdata.change_class(pct) == index


@pytest.mark.parametrize("query, message", [
    ("year=2025&base=2025", "The first year must come before the second."),
    ("year=2024&base=2025", "The first year must come before the second."),
    ("year=1999", "Choose years from 2022, 2023, 2024, 2025."),
    ("year=x", "Choose years from 2022, 2023, 2024, 2025."),
    ("year=2022", "The first year must come before the second."),
])
def test_bad_years_are_refused(client, query, message):
    response = client.get("/api/flows?" + query)
    assert response.status_code == 400 and response.get_json()["error"] == message


def test_the_map_page_offers_the_flows_and_names_their_source(browser, store):
    page = browser.text("/")
    assert '<button id="flows" aria-pressed="false">Trade flows to the US</button>' in page
    assert '<select id="flow-year"><option>2023</option><option>2024</option><option selected>2025</option>' in page
    assert '<select id="flow-base"><option>2022</option><option>2023</option><option selected>2024</option>' in page
    assert "the largest partner 14 pixels" in page
    assert "F the trade flows" in page and "pinch with two fingers" in page
    assert "IMF International Trade in Goods (IMTS), US imports by partner at customs value, retrieved %s" % (
        store.manifest["imf"]["retrieved"]) in page
