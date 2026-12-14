"""The map, driven as a reader drives it: a click on a country, its keys, the trade-flow lines and a two-finger pinch.

The map is one canvas, so the tests find a country through window.tariffMap (where a country's line starts and
where its middle is, in canvas pixels) and read the map's state from the canvas's data-zoom, data-view, data-flows
and data-measure attributes, which the map sets each time it draws.
"""
import socket

import pytest
from playwright.sync_api import expect


def money(v):
    return "$%.1f billion" % (v / 1e9) if v >= 1e9 else "$%.1f million" % (v / 1e6)


def open_map(page, app_url, query=""):
    page.goto(app_url + "/" + query)
    canvas = page.locator("#map")
    expect(canvas).to_have_attribute("data-measure", "mfn")       # the shapes and the first measure are drawn
    return canvas


def at(page, canvas, point):
    """The page coordinates of a point in canvas pixels."""
    box = canvas.bounding_box()
    return box["x"] + point[0], box["y"] + point[1]


def flows(page, app_url):
    response = page.request.get(app_url + "/api/flows")
    assert response.ok
    data = response.json()
    return data, {c["iso3"]: c for c in data["countries"].values()}


def test_the_tests_have_no_way_out_but_the_app():
    with pytest.raises(OSError):
        socket.create_connection(("pypi.org", 443), timeout=5)


def test_a_click_on_a_country_opens_its_panel_and_then_its_page(page, app_url):
    canvas = open_map(page, app_url)
    point = page.evaluate("tariffMap.anchor('BRA')")
    page.mouse.click(*at(page, canvas, point))
    expect(page.locator("#panel h2")).to_have_text("Brazil")
    page.get_by_role("link", name="Product groups, headings, analysis and export").click()
    expect(page).to_have_url(app_url + "/country/BRA")
    expect(page.locator("h1")).to_contain_text("Brazil")


def test_the_keys_zoom_change_the_measure_turn_the_globe_and_show_the_flows(page, app_url):
    canvas = open_map(page, app_url)
    canvas.focus()
    page.keyboard.press("+")
    expect(canvas).to_have_attribute("data-zoom", "1.300")
    page.keyboard.press("+")
    expect(canvas).to_have_attribute("data-zoom", "1.690")
    page.keyboard.press("-")
    expect(canvas).to_have_attribute("data-zoom", "1.300")
    page.keyboard.press("0")
    expect(canvas).to_have_attribute("data-zoom", "1.000")

    page.keyboard.press("m")
    expect(canvas).to_have_attribute("data-measure", "applied")
    expect(page.locator("#metric")).to_have_value("applied")
    expect(page.locator("#legend strong")).to_have_text("Applied tariff it charges, all partners (trade-weighted, %)")

    page.keyboard.press("g")
    expect(canvas).to_have_attribute("data-view", "globe")
    expect(page.locator("#globe")).to_have_attribute("aria-pressed", "true")
    page.keyboard.press("g")
    expect(canvas).to_have_attribute("data-view", "flat")

    page.keyboard.press("f")
    expect(canvas).to_have_attribute("data-flows", "on")
    expect(page.locator("#flows")).to_have_attribute("aria-pressed", "true")
    expect(page.locator("#legend strong")).to_have_text("US imports by partner, 2025, and change since 2024")
    page.keyboard.press("f")
    expect(canvas).to_have_attribute("data-flows", "off")
    expect(page.locator("#legend strong")).to_have_text("Applied tariff it charges, all partners (trade-weighted, %)")


def test_the_widest_line_is_the_largest_partner_and_its_hover_names_the_source_and_period(page, app_url):
    data, by_iso = flows(page, app_url)
    largest = by_iso[data["largest"]["iso3"]]
    assert max(c["width"] for c in by_iso.values() if c["imports"] is not None) == largest["width"] == 14
    canvas = open_map(page, app_url)
    page.locator("#flows").click()
    expect(page.locator("#flow-largest")).to_have_text(
        "Widest: %s, %s in %d." % (largest["name"], money(largest["imports"]), data["year"]))

    page.mouse.move(*at(page, canvas, page.evaluate("tariffMap.lineMiddle('%s')" % largest["iso3"])))
    tip = page.locator("#tip")
    expect(tip).to_be_visible()
    expect(tip).to_contain_text(largest["name"])
    expect(tip).to_contain_text("US imports from it, %d: %s (IMF International Trade in Goods (IMTS)"
                                % (data["year"], money(largest["imports"])))
    expect(tip).to_contain_text("%d: %s, %+.1f%%" % (data["base"], money(largest["before"]), largest["change_pct"]))
    expect(tip).to_contain_text("Line 14.00 px wide.")


def test_china_s_line_in_the_panel(page, app_url):
    _, by_iso = flows(page, app_url)
    china = by_iso["CHN"]
    open_map(page, app_url, "?flows=on")
    page.locator("#pick").select_option("CHN")
    expect(page.locator("#panel h2")).to_have_text("China")
    expect(page.locator("#panel")).to_contain_text("Line %.2f px wide." % china["width"])
    expect(page.locator("#panel")).to_contain_text("%+.1f%% (fell more than 20%%)" % china["change_pct"])


def test_a_hatched_country_has_no_line_and_says_why(page, app_url):
    _, by_iso = flows(page, app_url)
    assert by_iso["ESH"]["imports"] is None
    canvas = open_map(page, app_url, "?flows=on")
    expect(canvas).to_have_attribute("data-flows", "on")
    page.mouse.move(*at(page, canvas, page.evaluate("tariffMap.anchor('ESH')")))
    expect(page.locator("#tip")).to_contain_text("No line: " + by_iso["ESH"]["why"] + ".")


def settle(page):
    """Wait for the map's next drawing (it draws on the animation frame after a move)."""
    page.evaluate("new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")


def touch(page, kind, points):
    page.cdp.send("Input.dispatchTouchEvent", {
        "type": kind, "touchPoints": [{"x": x, "y": y, "id": i} for i, (x, y) in enumerate(points)]})


def test_two_fingers_zoom_about_the_point_between_them_and_pan(touch_page, app_url):
    page = touch_page
    canvas = open_map(page, app_url)
    page.cdp = page.context.new_cdp_session(page)
    centre = page.evaluate("tariffMap.anchor('BRA')")
    cx, cy = at(page, canvas, centre)

    # Fingers 100 px apart move to 200 px apart around Brazil: twice the zoom, Brazil still between them.
    touch(page, "touchStart", [(cx - 50, cy), (cx + 50, cy)])
    for step in range(1, 11):
        half = 50 + 5 * step
        touch(page, "touchMove", [(cx - half, cy), (cx + half, cy)])
    touch(page, "touchEnd", [])
    expect(canvas).to_have_attribute("data-zoom", "2.000")
    settle(page)
    after = page.evaluate("tariffMap.anchor('BRA')")
    assert abs(after[0] - centre[0]) < 1 and abs(after[1] - centre[1]) < 1

    # Both fingers move 60 px right and 40 px down together: the map follows them, the zoom stays.
    touch(page, "touchStart", [(cx - 50, cy), (cx + 50, cy)])
    for step in range(1, 7):
        touch(page, "touchMove", [(cx - 50 + 10 * step, cy + 40 * step / 6), (cx + 50 + 10 * step, cy + 40 * step / 6)])
    touch(page, "touchEnd", [])
    settle(page)
    expect(canvas).to_have_attribute("data-zoom", "2.000")
    moved = page.evaluate("tariffMap.anchor('BRA')")
    assert abs(moved[0] - centre[0] - 60) < 1 and abs(moved[1] - centre[1] - 40) < 1
    expect(page.locator("#panel h2")).to_have_text("No country chosen")      # a pinch is not a click
