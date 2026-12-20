"""The design system in a real browser: the theme and its toggle, the narrow-screen tables and menu, reduced motion.

Colours are compared as the browser computes them, rgb(r, g, b), against the --bg token of style.css: #f7f9fb in
the light theme is rgb(247, 249, 251) and #0f151c in the dark one rgb(15, 21, 28).
"""
import pytest
from playwright.sync_api import expect

LIGHT_BG, DARK_BG = "rgb(247, 249, 251)", "rgb(15, 21, 28)"
SHIPMENT = "/shipment?origin=CHN&price=50000&rate=3%25&transport=ocean"
# A page for every template that has a route of its own (orders.html is part of the shipment page, and macros.html
# of several; too_large.html answers an upload over the limit).
PAGES = ["/", "/ask", "/changes", "/compare", "/country/CHN", "/diversion/CHN", "/diversion/every-origin", "/markets",
         "/method", "/no-such-page", "/news", "/origin", "/ranking", SHIPMENT, "/shipments?sample=1", "/sources",
         "/structure/CHN", "/terms-of-trade", "/us-imports"]


def background(page):
    return page.evaluate("getComputedStyle(document.body).backgroundColor")


def test_the_toggle_picks_a_theme_that_survives_a_reload(open_page, app_url):
    page = open_page(color_scheme="light")
    page.goto(app_url + "/")
    canvas = page.locator("#map")
    expect(canvas).to_have_attribute("data-measure", "mfn")
    assert background(page) == LIGHT_BG and canvas.get_attribute("data-theme") == "light"
    toggle = page.locator("#theme-toggle")
    expect(toggle).to_have_text("Dark theme")
    toggle.click()
    expect(page.locator("html")).to_have_attribute("data-theme", "dark")
    assert background(page) == DARK_BG
    assert page.evaluate("localStorage.getItem('theme')") == "dark"
    expect(canvas).to_have_attribute("data-theme", "dark")           # the map read its tokens again
    expect(toggle).to_have_text("Light theme")

    page.reload()
    expect(page.locator("html")).to_have_attribute("data-theme", "dark")
    assert background(page) == DARK_BG                                 # a light system, a stored dark choice
    expect(page.locator("#map")).to_have_attribute("data-theme", "dark")
    page.goto(app_url + "/sources")                                    # and on the next page
    assert background(page) == DARK_BG

    page.locator("#theme-toggle").click()
    assert page.evaluate("localStorage.getItem('theme')") == "light" and background(page) == LIGHT_BG


def test_the_stored_theme_is_on_the_page_before_its_first_paint(open_page, app_url):
    page = open_page(color_scheme="light")
    page.goto(app_url + "/method")
    page.evaluate("localStorage.setItem('theme', 'dark')")
    # A script that runs before any of the page's own records the theme on <html> at the moment the parser reaches
    # the stylesheet link and the body: nothing can be painted before either, so a theme set by then cannot flash.
    page.add_init_script("""
        window.seen = {};
        new MutationObserver(function (_, observer) {
          const sheet = document.querySelector('link[rel=stylesheet]');
          if (sheet && !('sheet' in window.seen)) window.seen.sheet = document.documentElement.dataset.theme || null;
          if (document.body) { window.seen.body = document.documentElement.dataset.theme || null; observer.disconnect(); }
        }).observe(document, { childList: true, subtree: true });""")
    page.reload()
    assert page.evaluate("window.seen") == {"sheet": "dark", "body": "dark"}
    assert background(page) == DARK_BG


@pytest.mark.parametrize("scheme,expected", [("light", LIGHT_BG), ("dark", DARK_BG)])
def test_with_no_stored_choice_the_background_follows_the_system(open_page, app_url, scheme, expected):
    page = open_page(color_scheme=scheme)
    page.goto(app_url + "/")
    assert page.evaluate("localStorage.getItem('theme')") is None
    assert page.locator("html").get_attribute("data-theme") is None
    assert background(page) == expected
    expect(page.locator("#map")).to_have_attribute("data-theme", scheme)
    page.emulate_media(color_scheme="dark" if scheme == "light" else "light")    # the system setting changes
    assert background(page) == (DARK_BG if scheme == "light" else LIGHT_BG)
    expect(page.locator("#map")).to_have_attribute("data-theme", "dark" if scheme == "light" else "light")


@pytest.mark.parametrize("scheme,expected", [("light", LIGHT_BG), ("dark", DARK_BG)])
def test_every_page_renders_in_both_themes(open_page, app_url, scheme, expected):
    page = open_page(color_scheme=scheme)
    for path in PAGES:
        page.goto(app_url + path)
        if path == "/no-such-page":                                    # the page that answers 404 on purpose
            page.errors[:] = [e for e in page.errors if "404 (NOT FOUND)" not in e]
        assert background(page) == expected, path
        # text and the header follow the theme too
        ink, surface = page.evaluate("[getComputedStyle(document.body).color, "
                                     "getComputedStyle(document.querySelector('header')).backgroundColor]")
        assert ink == ("rgb(23, 33, 43)" if scheme == "light" else "rgb(230, 235, 240)"), path
        assert surface == ("rgb(255, 255, 255)" if scheme == "light" else "rgb(23, 32, 42)"), path


# The two-country answer: --surface is #ffffff / #17202a and --accent #1f5fa8 / #7cb4f0 in the light / dark theme.
COMPARE = "/ask?q=Compare+US+duty+on+steel+from+Japan+and+Korea"
SIDE_COLOURS = {"light": ["rgb(255, 255, 255)", "rgb(31, 95, 168)"], "dark": ["rgb(23, 32, 42)", "rgb(124, 180, 240)"]}


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_two_countries_are_answered_side_by_side_in_both_themes(open_page, app_url, scheme):
    page = open_page(color_scheme=scheme)
    page.goto(app_url + COMPARE)
    sides = page.locator(".side")
    expect(sides).to_have_count(2)
    expect(sides.nth(0).locator("h3")).to_have_text("US duty on goods of Japan")
    expect(sides.nth(1).locator("h3")).to_have_text("US duty on goods of South Korea")
    expect(sides.nth(0).locator("li").first).to_contain_text("9903.05.49")
    expect(sides.nth(1).locator("li").first).to_contain_text("9903.05.71")
    left, right = sides.nth(0).bounding_box(), sides.nth(1).bounding_box()
    assert abs(left["y"] - right["y"]) < 1 and left["x"] + left["width"] < right["x"]      # one row, two columns
    for i in range(2):
        colours = sides.nth(i).evaluate("s => [getComputedStyle(s).backgroundColor, getComputedStyle(s).borderTopColor]")
        assert colours == SIDE_COLOURS[scheme]
    page.set_viewport_size({"width": 390, "height": 844})                                 # a phone: one above the other
    left, right = sides.nth(0).bounding_box(), sides.nth(1).bounding_box()
    assert abs(left["x"] - right["x"]) < 1 and right["y"] >= left["y"] + left["height"]


def test_a_phone_scrolls_the_shipment_table_inside_its_box_not_the_page(open_page, app_url):
    page = open_page(viewport={"width": 390, "height": 844})
    page.goto(app_url + SHIPMENT)
    box = page.locator("#worksheet .table-scroll").first
    expect(box.locator("th").first).to_have_text("Step")
    sizes = box.evaluate("b => [b.scrollWidth, b.clientWidth]")
    assert sizes[0] > sizes[1]                                         # the table is wider than its box
    page_width = page.evaluate("[document.documentElement.scrollWidth, window.innerWidth]")
    assert page_width[0] <= page_width[1]                              # and the page is not wider than the screen
    box.evaluate("b => { b.scrollLeft = 200; }")
    assert box.evaluate("b => b.scrollLeft") > 0
    assert page.evaluate("window.scrollX") == 0
    # the first column stays at the box's left edge while the rest moves under it
    left = box.evaluate("""b => [b.getBoundingClientRect().left + b.clientLeft,
                                 b.querySelector('tbody td').getBoundingClientRect().left,
                                 b.querySelector('tbody td:nth-child(2)').getBoundingClientRect().left]""")
    assert abs(left[1] - left[0]) < 1
    assert left[2] < left[0] + box.evaluate("b => b.querySelector('tbody td').offsetWidth")


def test_the_header_row_stays_in_view_when_a_tall_table_scrolls(open_page, app_url):
    page = open_page(viewport={"width": 1280, "height": 500})
    page.goto(app_url + "/shipments?sample=1")
    box = page.locator(".table-scroll").filter(has=page.locator("th", has_text="Reference")).first
    assert box.evaluate("b => b.scrollHeight > b.clientHeight")
    box.evaluate("b => { b.scrollTop = 300; }")
    top = box.evaluate("b => [b.getBoundingClientRect().top + b.clientTop, b.querySelector('thead th')"
                       ".getBoundingClientRect().top]")
    assert abs(top[1] - top[0]) < 1


def test_forms_stack_to_one_column_and_the_nav_becomes_a_menu_on_a_phone(open_page, app_url):
    page = open_page(viewport={"width": 390, "height": 844})
    page.goto(app_url + "/shipment")
    columns = page.evaluate("getComputedStyle(document.querySelector('fieldset')).gridTemplateColumns")
    assert len(columns.split()) == 1
    nav, menu = page.locator("#site-nav"), page.locator("#menu-button")
    expect(nav).to_be_hidden()
    expect(menu).to_have_attribute("aria-expanded", "false")
    menu.click()
    expect(nav).to_be_visible()
    expect(menu).to_have_attribute("aria-expanded", "true")
    page.keyboard.press("Escape")
    expect(nav).to_be_hidden()
    expect(menu).to_be_focused()


def test_the_nav_shows_its_links_on_a_laptop(open_page, app_url):
    page = open_page(viewport={"width": 1280, "height": 900})
    page.goto(app_url + "/")
    expect(page.locator("#site-nav")).to_be_visible()
    expect(page.locator("#menu-button")).to_be_hidden()


TRANSITIONS = """() => ['nav a', 'button', 'select', '#map'].map(function (s) {
  return getComputedStyle(document.querySelector(s)).transitionDuration; })"""


def test_reduced_motion_sets_every_transition_to_0s(open_page, app_url):
    moving = open_page()
    moving.goto(app_url + "/")
    assert [d.split(", ")[0] for d in moving.evaluate(TRANSITIONS)] == ["0.12s", "0.12s", "0.12s", "0.2s"]

    still = open_page(reduced_motion="reduce")
    still.goto(app_url + "/")
    durations = still.evaluate(TRANSITIONS)
    assert durations == ["0s"] * 4
    details = still.evaluate("""() => { const d = document.createElement('details');
        d.innerHTML = '<summary>s</summary><p>p</p>'; d.open = true; document.querySelector('main').append(d);
        return getComputedStyle(d.querySelector('p')).animationDuration; }""")
    assert details == "0s"


def test_the_map_fades_while_a_new_measure_loads(open_page, app_url):
    page = open_page()
    page.goto(app_url + "/")
    canvas = page.locator("#map")
    expect(canvas).to_have_attribute("data-measure", "mfn")
    assert canvas.evaluate("c => getComputedStyle(c).transitionDuration") == "0.2s"
    # record each change of the canvas's class: the fade starts when the measure is picked and ends once it is drawn
    canvas.evaluate("""c => { window.classes = [];
        new MutationObserver(function () { window.classes.push(c.className); }).observe(c, { attributes: true,
            attributeFilter: ['class'] }); }""")
    page.select_option("#metric", "applied")
    expect(canvas).to_have_attribute("data-measure", "applied")
    expect(canvas).not_to_have_class("is-switching")
    assert page.evaluate("window.classes")[:2] == ["is-switching", ""]


def test_focus_rings_are_visible_in_both_themes(open_page, app_url):
    for scheme, ring in (("light", "rgb(180, 83, 9)"), ("dark", "rgb(245, 176, 65)")):
        page = open_page(color_scheme=scheme)
        page.goto(app_url + "/")
        page.keyboard.press("Tab")                                     # the skip link
        page.keyboard.press("Tab")                                     # the brand
        style = page.evaluate("(() => { const s = getComputedStyle(document.activeElement); "
                              "return [s.outlineStyle, s.outlineWidth, s.outlineColor]; })()")
        assert style == ["solid", "3px", ring]
