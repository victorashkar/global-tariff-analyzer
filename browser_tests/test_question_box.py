"""The question box's comparison of two countries, in both themes and on a phone.

The figures are those of tests/data/questions_two_countries.csv, checked by hand against data/wits/tariffs.csv:
the US on China's Metals 2.48%, on Vietnam's 2.08%; on Japan's goods 1.57% and 1.71%, none for Taiwan's. A missing
figure sits on --missing-bg: #eef1f5, rgb(238, 241, 245), in the light theme and #1d2833, rgb(29, 40, 51), in the dark.
"""
import pytest
from playwright.sync_api import expect

STEEL = "/ask?q=Is+the+US+tariff+on+steel+higher+for+China+or+Vietnam%3F"
TAIWAN = "/ask?q=US+tariff+on+Taiwan+or+Japan"


def cells(page, row):
    return page.locator("#comparison tbody tr").nth(row).locator("td .figure").all_text_contents()


def test_the_two_countries_stand_side_by_side_in_the_order_asked(page, app_url):
    page.goto(app_url + STEEL)
    table = page.locator("#comparison")
    expect(table).to_be_visible()
    assert table.locator("thead th").all_text_contents() == ["Measure", "China", "Vietnam", "Higher"]
    assert cells(page, 2) == ["2.48%", "2.08%"]
    expect(table.locator("tbody tr").nth(2).locator(".higher")).to_have_text("China")
    expect(table.locator("tbody tr").nth(0).locator(".higher")).to_have_text("same")
    assert table.locator("td .cite a").count() == 8                     # a source under every figure


@pytest.mark.parametrize("scheme,missing", [("light", "rgb(238, 241, 245)"), ("dark", "rgb(29, 40, 51)")])
def test_a_missing_figure_is_marked_in_both_themes(open_page, app_url, scheme, missing):
    page = open_page(color_scheme=scheme)
    page.goto(app_url + TAIWAN)
    expect(page.locator("#comparison-missing")).to_contain_text("No stored figure for Taiwan on 2 of the 3 rows")
    gap = page.locator("#comparison td.is-missing").first
    expect(gap).to_contain_text("WITS publishes trade values but no tariff averages")
    assert gap.evaluate("e => getComputedStyle(e).backgroundColor") == missing
    assert cells(page, 1) == ["No figure: WITS publishes trade values but no tariff averages.", "1.57%"]


def test_on_a_phone_the_table_scrolls_sideways_with_the_measure_in_view(open_page, app_url):
    page = open_page(viewport={"width": 390, "height": 844})
    page.goto(app_url + STEEL)
    box = page.locator(".comparison .table-scroll")
    assert box.evaluate("e => e.scrollWidth > e.clientWidth")           # the table scrolls, the page does not
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    measure = page.locator("#comparison tbody th").first
    assert measure.evaluate("e => getComputedStyle(e).position") == "sticky"
    box.evaluate("e => e.scrollLeft = 200")
    assert measure.bounding_box()["x"] == pytest.approx(box.bounding_box()["x"] + 1, abs=2)
