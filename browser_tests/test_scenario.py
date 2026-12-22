"""The scenario page in a browser: adding and removing rows redraws the dashboard from /api/scenario, the guide shows
on a first visit and stays closed once closed, the panel stacks above the dashboard on a phone, and both themes paint
the bars from their tokens.

The two-row case is the one worked by hand in tests/test_scenario.py: 20 extra points on China's and 10 on Vietnam's
Textiles and Clothing lose $7.6 billion of US imports, $3.6 billion of it diverted to the other origins, and collect
$5.3 billion of extra duty. China alone at 20 points: tests/test_scenario.py checks it equals the diversion page.
"""
import pytest
from playwright.sync_api import expect

GROUP = "Textiles and Clothing"
TWO_ROWS = ("/scenario?country=CHN&group=Textiles+and+Clothing&mode=points&duty=20"
            "&country=VNM&group=Textiles+and+Clothing&mode=points&duty=10")


def closed_guide(page, app_url):
    """The page with the guide already dismissed, as on a second visit."""
    page.goto(app_url + "/scenario")
    page.evaluate("window.localStorage.setItem('scenario-guide', 'dismissed')")


def fill_row(row, country, duty, group=GROUP):
    row.locator('[data-field="country"]').select_option(country)
    row.locator('[data-field="group"]').select_option(group)
    row.locator('[data-field="duty"]').fill(duty)


def test_adding_rows_redraws_the_dashboard_and_the_address(page, app_url):
    closed_guide(page, app_url)
    page.goto(app_url + "/scenario")
    expect(page.locator("#scenario-empty")).to_be_visible()
    rows = page.locator("#scenario-rows [data-row]")
    fill_row(rows.nth(0), "CHN", "20")
    expect(page.locator("#tile-lost")).not_to_be_empty()
    page.locator("#add-row").click()
    expect(rows).to_have_count(2)
    expect(rows.nth(1).locator('[data-field="country"]')).to_be_focused()
    fill_row(rows.nth(1), "VNM", "10")
    expect(page.locator("#tile-lost")).to_have_text("$7.6 billion")
    expect(page.locator("#tile-diverted")).to_have_text("$3.6 billion")
    expect(page.locator("#tile-duty")).to_have_text("$5.3 billion")
    expect(page.locator("#origin-bars .bar-row")).to_have_count(3)
    expect(page.locator("#impact-table tbody tr")).to_have_count(3)
    assert "country=VNM" in page.url and "duty=10" in page.url          # the address keeps the scenario
    expect(page.locator("#scenario-export")).to_have_attribute("href", "/export/scenario.xlsx?" + page.url.split("?", 1)[1])


def test_removing_a_row_redraws_the_dashboard(page, app_url):
    closed_guide(page, app_url)
    page.goto(app_url + TWO_ROWS)
    expect(page.locator("#tile-lost")).to_have_text("$7.6 billion")
    rows = page.locator("#scenario-rows [data-row]")
    expect(rows).to_have_count(3)                                        # two rows and a blank one
    rows.nth(1).get_by_role("button", name="Remove row 2").click()
    expect(rows).to_have_count(2)
    expect(page.locator("#origin-bars .bar-row")).to_have_count(2)
    expect(page.locator("#origin-bars")).not_to_contain_text("Vietnam")
    assert "VNM" not in page.url
    expect(rows.nth(1).locator("[data-number]")).to_have_text("2")


def test_a_bad_duty_gets_a_message_in_place(page, app_url):
    closed_guide(page, app_url)
    page.goto(app_url + TWO_ROWS)
    page.locator('#scenario-rows [data-row] [data-field="duty"]').first.fill("-4")
    expect(page.get_by_role("alert")).to_contain_text("Row 1: enter a duty between 0 and 300.")
    expect(page.locator("#scenario-result")).to_be_hidden()


def test_sorting_the_table_by_a_click(page, app_url):
    closed_guide(page, app_url)
    page.goto(app_url + TWO_ROWS)
    page.locator('#impact-table th[data-sort="imports"] a').click()
    first = page.locator("#impact-table tbody tr").first.locator("td").nth(1)
    expect(first).to_have_text("Vietnam")
    page.locator('#impact-table th[data-sort="imports"] a').click()
    expect(first).to_have_text("Every other origin")
    expect(page.locator('#impact-table th[data-sort="imports"]')).to_have_attribute("aria-sort", "descending")


def test_the_guide_shows_on_a_first_visit_and_stays_closed(page, app_url):
    page.goto(app_url + "/scenario")
    guide = page.locator("#guide")
    expect(guide).to_be_visible()
    expect(page.locator('[data-guide-step="1"]')).to_have_attribute("aria-current", "step")
    expect(page.locator('#scenario-rows [data-field="country"]').first).to_have_class("is-guided")
    page.get_by_role("button", name="Next step").click()
    expect(page.locator('[data-guide-step="2"]')).to_have_attribute("aria-current", "step")
    expect(page.locator('#scenario-rows [data-field="duty"]').first).to_have_class("is-guided")
    page.get_by_role("button", name="Next step").click()
    expect(page.locator("#dashboard")).to_have_class("dashboard is-guided")
    expect(page.get_by_role("button", name="Next step")).to_be_hidden()
    page.get_by_role("button", name="Close the guide").click()
    expect(guide).to_be_hidden()
    assert page.evaluate("window.localStorage.getItem('scenario-guide')") == "dismissed"
    page.reload()
    expect(guide).to_be_hidden()
    reopen = page.get_by_role("button", name="Show the guide")
    expect(reopen).to_be_visible()
    reopen.click()
    expect(guide).to_be_visible()
    expect(page.locator('[data-guide-step="1"]')).to_have_attribute("aria-current", "step")


def test_the_narrow_layout_stacks_the_panel_above_the_dashboard(open_page, app_url):
    page = open_page(viewport={"width": 390, "height": 844})
    page.goto(app_url + TWO_ROWS)
    panel = page.locator("#scenario-form").bounding_box()
    board = page.locator("#dashboard").bounding_box()
    assert board["y"] >= panel["y"] + panel["height"] - 1
    assert panel["width"] <= 390 and board["width"] <= 390
    assert page.evaluate("document.documentElement.scrollWidth") <= 390     # nothing wider than the phone
    tiles = page.locator(".tile")
    assert tiles.nth(1).bounding_box()["y"] > tiles.nth(0).bounding_box()["y"]   # one tile per line


@pytest.mark.parametrize("scheme,loss,gain", [("light", "rgb(180, 83, 9)", "rgb(31, 95, 168)"),
                                              ("dark", "rgb(240, 160, 96)", "rgb(124, 180, 240)")])
def test_both_themes_paint_the_bars_from_their_tokens(open_page, app_url, scheme, loss, gain):
    page = open_page(color_scheme=scheme, reduced_motion="reduce")
    page.goto(app_url + TWO_ROWS)
    colour = "getComputedStyle(document.querySelector('%s')).backgroundColor"
    assert page.evaluate(colour % "#origin-bars .bar.loss") == loss              # --chart-2
    assert page.evaluate(colour % "#origin-bars .bar.gain") == gain              # --chart-1
    surface = page.evaluate(colour % ".tile")
    assert surface == ("rgb(255, 255, 255)" if scheme == "light" else "rgb(23, 32, 42)")   # --surface
    duration = page.evaluate("getComputedStyle(document.querySelector('#origin-bars .bar')).transitionDuration")
    assert duration == "0s"                                                      # reduced motion: no transition
