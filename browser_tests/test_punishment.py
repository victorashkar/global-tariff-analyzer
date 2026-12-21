"""The punishment slider of the terms-of-trade page, moved with the keyboard as a reader without a mouse moves it, with
constant elasticities and with straight lines (the curve-shape switch), in both themes.

Equal sides (demand elasticity 2, supply 4): the optimal tariff is 25% and free trade needs d >= 0.549 at 100%, 0.414
at 150% and 0.347 at 200% (tests/test_terms_of_trade.py); below 50% nothing holds it. The chart puts x = 0% to 300%
over pixels 56 to 696, so 150% is at 376 and 200% at 482.7; y = 0 to 1 over 254 to 34, so d = 0.414 is at 162.8.
"""
import pytest
from playwright.sync_api import expect

SYMMETRIC = "/terms-of-trade?supply=4&demand=2&partner_demand=2&partner_pass_through=66.6667"


def readout(page, row):
    return page.locator("#punishment-readout tbody tr").nth(row).locator("[data-cell]").all_text_contents()


def test_the_arrow_keys_move_the_punishment_and_redraw_the_patience(page, app_url):
    page.goto(app_url + SYMMETRIC)
    slider = page.locator("#punishment")
    expect(page.locator("#punishment-value")).to_have_text("100%")
    assert readout(page, 0)[:2] == ["25.00%", "0.549"]
    slider.focus()
    for _ in range(10):                                            # step 5: 100% -> 150%
        page.keyboard.press("ArrowRight")
    expect(page.locator("#punishment-value")).to_have_text("150%")
    expect(slider).to_have_attribute("aria-valuetext", "150% of the optimal tariff")
    assert readout(page, 0) == ["37.50%", "0.414", "141.3%", "no"] == readout(page, 1)
    expect(page.locator("#punishment-credible")).to_contain_text("not subgame perfect")
    expect(page.locator('#punishment-table tr[data-share="150"]')).to_have_class("is-current")
    expect(page.locator('#punishment-table tr[data-share="100"]')).not_to_have_class("is-current")
    marker = page.locator("#chart-marker")
    expect(marker).to_have_attribute("style", "transform: translate(376px, 0px);")
    assert page.locator("#chart-marker-0").get_attribute("style") == "transform: translate(0px, 162.8px);"
    assert "punishment=150" in page.url                            # a reload keeps the choice
    assert page.locator("#punishment-kept").input_value() == "150"


def test_home_and_end_reach_no_punishment_and_the_harshest(page, app_url):
    page.goto(app_url + SYMMETRIC)
    page.locator("#punishment").focus()
    page.keyboard.press("Home")
    expect(page.locator("#punishment-value")).to_have_text("0%")
    expect(page.locator("#punishment-held")).to_have_text(
        "At this punishment neither side can be held to free trade, however patient.")
    expect(page.locator("#chart-marker-0")).to_have_attribute("visibility", "hidden")
    expect(page.locator("#punishment-credible")).to_contain_text("the threat is credible")
    page.keyboard.press("End")
    expect(page.locator("#punishment-value")).to_have_text("300%")
    expect(page.locator("#chart-marker-0")).to_have_attribute("visibility", "visible")
    assert readout(page, 0)[0] == "75.00%"


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_the_chart_follows_the_theme(open_page, app_url, scheme):
    page = open_page(color_scheme=scheme)
    page.goto(app_url + SYMMETRIC)
    stroke = page.evaluate("getComputedStyle(document.querySelector('#punishment-chart polyline')).stroke")
    assert stroke == ("rgb(31, 95, 168)" if scheme == "light" else "rgb(124, 180, 240)")   # --chart-1


def test_without_javascript_the_form_shows_the_chosen_punishment(browser, app_url):
    context = browser.new_context(java_script_enabled=False)
    page = context.new_page()
    page.goto(app_url + SYMMETRIC + "&punishment=200")
    expect(page.locator("#punishment-value")).to_have_text("200%")
    assert readout(page, 0)[:2] == ["50.00%", "0.347"]
    expect(page.get_by_role("button", name="Show")).to_be_visible()
    context.close()


# Straight lines by hand (docs/HOW_IT_WORKS.md, section 6): every elasticity 1, so the optimal duty is 2/3 and trade
# stops at 2, which is 300% of the optimal. A punishment of 120% is a duty of 0.8: sellers' price falls by 0.4, 60% of
# the trade is left, the exporters lose 0.4 x 1.6 / 2 = 0.32, and d = (1/6) / 0.32 = 0.521. At 200% (a duty of 4/3)
# they lose 4/9 and d = 3/8 = 0.375, so rates up to 8/3 - 1 = 166.7%. With constant elasticities the same inputs give
# an optimal tariff of 100% and d = 0.563 at 120%. The chart puts 200% at 56 + 640 x 2/3 = 482.7 and d = 0.375 at
# 254 - 220 x 0.375 = 171.5.
HAND = "/terms-of-trade?demand=1&supply=1&partner_demand=1&partner_pass_through=50"


def press(page, key, times=1):
    for _ in range(times):
        page.keyboard.press(key)


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_the_slider_moves_in_both_shapes_and_both_themes(open_page, app_url, scheme):
    page = open_page(color_scheme=scheme)
    page.goto(app_url + HAND)
    slider = page.locator("#punishment")
    expect(slider).to_have_attribute("max", "300")
    slider.focus()
    press(page, "ArrowRight", 4)                                   # constant elasticity: 100% -> 120%
    expect(page.locator("#punishment-value")).to_have_text("120%")
    assert readout(page, 0) == ["120.00%", "0.563", "77.8%", "no"]
    assert page.locator("#punishment-chart .guide").count() == 1    # the optimal tariff only

    page.get_by_role("radio", name="Straight lines").check()
    expect(page.locator("#shape-note")).to_contain_text("trade stops at the prohibitive tariff: 200.00%")
    expect(page.locator("#punishment-value")).to_have_text("120%")   # the punishment is kept
    assert readout(page, 0) == ["80.00%", "0.521", "92.0%", "no"]
    assert "shape=lines" in page.url and page.locator("#shape-kept").input_value() == "lines"
    expect(page.get_by_role("radio", name="Straight lines")).to_be_focused()
    expect(page.locator("#punishment-section")).not_to_have_class("is-swapping")
    assert page.locator("#punishment-chart .guide").count() == 2    # optimal and prohibitive

    slider = page.locator("#punishment")
    slider.focus()
    press(page, "ArrowRight", 16)                                  # 120% -> 200%
    expect(page.locator("#punishment-value")).to_have_text("200%")
    assert readout(page, 0) == ["133.33%", "0.375", "166.7%", "no"] == readout(page, 1)
    expect(page.locator("#chart-marker")).to_have_attribute("style", "transform: translate(482.7px, 0px);")
    assert page.locator("#chart-marker-0").get_attribute("style") == "transform: translate(0px, 171.5px);"
    assert "punishment=200" in page.locator("#punishment-export").get_attribute("href")
    page.keyboard.press("End")                                     # the slider ends at the prohibitive tariff
    expect(page.locator("#punishment-value")).to_have_text("300%")
    assert readout(page, 0)[:2] == ["200.00%", "0.333"]
    expect(page.locator("#punishment-credible")).to_contain_text("a harsher threat cannot stop trade that has "
                                                                 "already stopped")
    stroke = page.evaluate("getComputedStyle(document.querySelector('#punishment-chart polyline')).stroke")
    assert stroke == ("rgb(31, 95, 168)" if scheme == "light" else "rgb(124, 180, 240)")   # --chart-1

    page.get_by_role("radio", name="Constant elasticity").check()
    expect(page.locator("#shape-note")).to_contain_text("there is no prohibitive tariff")
    expect(page.locator("#punishment-value")).to_have_text("300%")
    assert "shape=constant" in page.url
    assert page.locator("#punishment-chart .guide").count() == 1


def test_the_switch_fades_but_not_under_reduced_motion(open_page, app_url):
    for motion, durations in (("no-preference", {"0.2s"}), ("reduce", {"0s"})):
        page = open_page(reduced_motion=motion)
        page.goto(app_url + HAND)
        found = page.evaluate("getComputedStyle(document.getElementById('punishment-section')).transitionDuration")
        assert set(found.split(", ")) == durations
        page.get_by_role("radio", name="Straight lines").check()
        expect(page.locator("#shape-note")).to_contain_text("prohibitive tariff")


def test_without_javascript_the_switch_redraws_the_section(browser, app_url):
    context = browser.new_context(java_script_enabled=False)
    page = context.new_page()
    page.goto(app_url + HAND + "&punishment=200")
    page.get_by_role("radio", name="Straight lines").check()
    page.get_by_role("button", name="Redraw").click()
    expect(page.locator("#punishment")).to_have_attribute("max", "300")
    assert "shape=lines" in page.url
    assert readout(page, 0) == ["133.33%", "0.375", "166.7%", "no"]
    context.close()
