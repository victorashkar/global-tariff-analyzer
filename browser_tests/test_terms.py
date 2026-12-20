"""The yearly tariff game in a real browser: the punishment sliders and the partners table redraw the threshold.

The page starts from equal sides (both demand elasticities 2, both supply elasticities 4, so both optimal tariffs are
25%). The thresholds are those worked by hand in tests/test_terms_of_trade.py: 0.549 for a punishment at the optimal
tariff for ever, 0.347 at twice it (0.034129 / 0.098248), 0.901 for partners A and B together.
"""
import re

import pytest
from playwright.sync_api import expect

EQUAL = "/terms-of-trade?supply=4&demand=2&partner_demand=2&partner_pass_through=66.6667"
# --chart-1 of style.css: #1f5fa8 in the light theme, #7cb4f0 in the dark one
LINE = {"light": "rgb(31, 95, 168)", "dark": "rgb(124, 180, 240)"}


def server_points(page, app_url, query):
    """The chart's points as the server works them out for this query, read from the game's own JSON."""
    return page.request.get(app_url + "/api/terms-of-trade/game?" + query).json()["points"]["you"]


def test_moving_the_punishment_sliders_redraws_the_threshold(page, app_url):
    page.goto(app_url + EQUAL)
    you, line = page.locator("#game-you"), page.locator("#line-you")
    expect(you).to_have_text("0.549")
    start = line.get_attribute("points")

    page.locator("input[name=punish_multiple]").fill("2")              # twice the optimal tariff, for ever
    expect(you).to_have_text("0.347")
    expect(page.locator("#game-you-rate")).to_have_text("187.9%")
    expect(page.locator("#multiple-out")).to_have_text("2 x: 50.00% on your goods")
    expect(page.locator("#game-table tr").first.locator("td").nth(4)).to_have_text("0.347")
    query = EQUAL.split("?")[1] + "&punish_multiple=2&punish_years=11"
    expect(line).to_have_attribute("points", re.compile("^" + re.escape(server_points(page, app_url, query)) + "$"))
    assert line.get_attribute("points") != start
    assert "punish_multiple=2" in page.url                             # a reload or a shared link keeps the choice

    years = page.locator("input[name=punish_years]")
    years.fill("3")                                                    # three years of punishment, then free trade
    expect(page.locator("#years-out")).to_have_text("3 years")
    expect(you).to_have_text("0.358")
    marker = page.locator("#dot-you")
    expect(marker).to_have_attribute("cx", "168")

    page.locator("input[name=punish_multiple]").fill("1")
    years.focus()
    page.keyboard.press("Home")                                        # by keyboard: down to one year
    expect(page.locator("#years-out")).to_have_text("1 year")
    expect(you).to_have_text("none below 1")
    expect(page.locator("#game-verdict")).to_contain_text("1 year of punishment cost it less")
    page.keyboard.press("End")
    expect(you).to_have_text("0.549")
    expect(page.locator("#years-out")).to_have_text("for ever")


def test_partners_typed_into_the_table_redraw_the_threshold(page, app_url):
    """A buys 60% and sells 60% at elasticity 4; B 40% at 2. Together they hold you at 0.901; alone, B cannot."""
    page.goto(app_url + EQUAL)
    rows = page.locator("#partner-rows tr")
    expect(rows).to_have_count(2)                                      # the partner and a blank row
    first, blank = rows.nth(0), rows.nth(1)
    first.locator("[name=partner_name]").fill("A")
    first.locator("[name=partner_imports]").fill("60")
    first.locator("[name=partner_exports]").fill("60")
    # B's shares before its name: a named partner with no shares yet is refused (400, "Each partner needs imports or
    # exports above zero"), and whether the page asks in that moment depends on the machine's speed (one question an
    # animation frame), so with the name first the number of 400s in the console varied from run to run.
    blank.locator("[name=partner_imports]").fill("40")
    blank.locator("[name=partner_exports]").fill("40")
    blank.locator("[name=partner_supply]").fill("2")
    blank.locator("[name=partner_name]").fill("B")
    expect(page.locator("#game-you")).to_have_text("0.901")
    expect(page.locator("#game-table th")).to_have_text(["You, against every partner", "A", "B"])
    expect(page.locator("#game-verdict")).to_contain_text("against 0.901 when they answer together")

    page.locator("#add-partner").click()
    expect(rows).to_have_count(3)
    expect(rows.nth(2).locator("[name=partner_name]")).to_be_focused()
    rows.nth(2).locator(".remove-partner").click()
    blank.locator(".remove-partner").click()                           # B goes: A alone, its shares scaled to 100%
    expect(page.locator("#game-you")).to_have_text("0.549")
    expect(page.locator("#game-scaled")).to_contain_text("scaled by their sum")

    # One field at a time, each answer awaited before the next change: two fills in a row can land in one animation
    # frame (one question) or in two (two questions, and two 400s in the console), depending on the machine's speed.
    # Chromium logs the 400 apart from the page's script, sometimes after the page already shows the problem, so the
    # test waits for that console message too.
    problem = page.locator("#game-problem")
    for field in ("partner_imports", "partner_exports"):
        with page.expect_console_message(lambda m: m.type == "error"):
            first.locator("[name=%s]" % field).fill("0")
        expect(problem).to_be_visible()
        expect(problem).to_contain_text("above zero")
        first.locator("[name=%s]" % field).fill("100")
        expect(problem).to_be_hidden()
    # the console messages expected: the game's two answers to a share of zero, 400 on purpose
    assert page.errors == ["Failed to load resource: the server responded with a status of 400 (BAD REQUEST)"] * 2
    page.errors.clear()


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_the_threshold_chart_follows_the_theme(open_page, app_url, scheme):
    page = open_page(color_scheme=scheme)
    page.goto(app_url + EQUAL)
    line = page.locator("#line-you")
    assert line.evaluate("l => getComputedStyle(l).stroke") == LINE[scheme]
    page.locator("input[name=punish_multiple]").fill("4")
    expect(page.locator("#game-you")).not_to_have_text("0.549")
    assert line.evaluate("l => getComputedStyle(l).stroke") == LINE[scheme]


def test_the_game_fits_a_phone(open_page, app_url):
    page = open_page(viewport={"width": 390, "height": 844})
    page.goto(app_url + EQUAL)
    width = page.evaluate("[document.documentElement.scrollWidth, window.innerWidth]")
    assert width[0] <= width[1]                                        # nothing pushes the page wider than the screen
    slider = page.locator("input[name=punish_multiple]")
    box = slider.bounding_box()
    assert box["x"] >= 0 and box["x"] + box["width"] <= 390
    chart = page.locator("#game-chart").bounding_box()
    assert chart["width"] <= 390
    table = page.locator(".table-scroll").filter(has=page.locator("#partners-table"))
    assert table.evaluate("b => b.scrollWidth > b.clientWidth")        # the partners table scrolls in its own box
    slider.fill("2")
    expect(page.locator("#game-you")).to_have_text("0.347")


def test_under_reduced_motion_the_lines_jump_to_their_new_place(open_page, app_url):
    page = open_page(reduced_motion="reduce")
    page.goto(app_url + EQUAL)
    page.locator("input[name=punish_multiple]").fill("2")
    game = page.locator("#game")
    expect(game).to_have_attribute("data-updates", "1")
    query = EQUAL.split("?")[1] + "&punish_multiple=2&punish_years=11"
    # read at once after the update: no frame of an animation in between
    assert page.locator("#line-you").get_attribute("points") == server_points(page, app_url, query)
