"""The punishment slider of the terms-of-trade page, moved with the keyboard as a reader without a mouse moves it.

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
