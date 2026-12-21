"""The design system: every colour of the pages is a token of style.css, and each token pair is readable in both themes.

A token is written once as light-dark(light, dark). The contrast ratio is WCAG 2.2's: (L1 + 0.05) / (L2 + 0.05), L
the relative luminance of the lighter (L1) and the darker (L2) colour. Body text must reach 4.5:1 (success criterion
1.4.3), and the map's colours, the charts' bars and the focus ring 3:1 (1.4.11, non-text contrast).
"""
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "tariffatlas" / "web" / "static"
CSS = (STATIC / "style.css").read_text()
HEX = re.compile(r"#[0-9a-fA-F]{3,8}\b")
FUNCTION_COLOUR = re.compile(r"\b(?:rgba?|hsla?|hwb|lab|lch|oklab|oklch|color)\(", re.I)
NAMED_COLOUR = re.compile(r"(?<![\w-])(?:white|black|red|green|blue|gray|grey|orange|yellow|silver)(?![\w-])", re.I)
THEMES = ("light", "dark")


def token_block(css):
    """The text of the first `:root { ... }` rule: the only place a colour may be written."""
    start = css.index(":root {")
    return css[start:css.index("\n}", start) + 2]


def tokens(css=CSS):
    """{name: {"light": hex, "dark": hex}} for every colour token written as light-dark(light, dark)."""
    found = re.findall(r"--([\w-]+):\s*light-dark\(\s*(#[0-9a-fA-F]{6,8})\s*,\s*(#[0-9a-fA-F]{6,8})\s*\)",
                       token_block(css))
    return {name: {"light": light, "dark": dark} for name, light, dark in found}


def channel(value):
    """One sRGB channel (0 to 255) as linear light (WCAG 2.2's definition, threshold 0.04045)."""
    c = value / 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def luminance(colour):
    r, g, b = (int(colour[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)


def contrast(a, b):
    high, low = sorted((luminance(a), luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


T = tokens()
TEXT = ["ink", "muted", "accent"]
BACKGROUNDS = ["bg", "surface", "surface-sunken", "warn-bg", "error-bg", "missing-bg"]
MAP_COLOURS = ["ramp-%d" % i for i in range(1, 7)] + ["flow-%d" % i for i in range(1, 6)] + ["flow-none", "map-chosen"]


def test_body_text_on_the_page_worked_by_hand():
    # --ink on --bg, light theme: #17212b on #f7f9fb.
    # #17212b is (23, 33, 43); 23/255 = 0.0902 is above 0.04045, so ((0.0902 + 0.055) / 1.055) ** 2.4 = 0.00857;
    # likewise 33 gives 0.01521 and 43 gives 0.02416. L = 0.2126 * 0.00857 + 0.7152 * 0.01521 + 0.0722 * 0.02416
    # = 0.00182 + 0.01088 + 0.00174 = 0.01444.
    # #f7f9fb is (247, 249, 251): 0.93011, 0.94731, 0.96469, so L = 0.19774 + 0.67752 + 0.06965 = 0.94491.
    # Ratio (0.94491 + 0.05) / (0.01444 + 0.05) = 0.99491 / 0.06444 = 15.44, well over 4.5.
    assert T["ink"]["light"] == "#17212b" and T["bg"]["light"] == "#f7f9fb"
    assert luminance("#17212b") == pytest.approx(0.01444, abs=5e-5)
    assert luminance("#f7f9fb") == pytest.approx(0.94491, abs=5e-5)
    assert contrast("#17212b", "#f7f9fb") == pytest.approx(15.44, abs=0.01)


def test_the_palest_map_step_on_the_sea_worked_by_hand():
    # --ramp-1 on --map-sea, light theme: #5d8fc4 on #f2f6fa, the closest pair of the light map.
    # #5d8fc4 is (93, 143, 196): 0.10946, 0.27468, 0.55201, so L = 0.02327 + 0.19645 + 0.03986 = 0.25958.
    # #f2f6fa is (242, 246, 250): 0.88792, 0.92158, 0.95597, so L = 0.18877 + 0.65911 + 0.06902 = 0.91691.
    # Ratio (0.91691 + 0.05) / (0.25958 + 0.05) = 0.96691 / 0.30958 = 3.12, just over 3. (The old palest step,
    # #dbe9f6 on #eef4fa, was 1.12: a country in the lowest band barely showed against the sea.)
    assert T["ramp-1"]["light"] == "#5d8fc4" and T["map-sea"]["light"] == "#f2f6fa"
    assert luminance("#5d8fc4") == pytest.approx(0.25958, abs=5e-5)
    assert contrast("#5d8fc4", "#f2f6fa") == pytest.approx(3.12, abs=0.01)
    assert contrast("#dbe9f6", "#eef4fa") == pytest.approx(1.12, abs=0.01)


def test_every_token_has_a_light_and_a_dark_value():
    assert len(T) >= 40
    needed = TEXT + BACKGROUNDS + MAP_COLOURS + ["on-accent", "focus", "map-sea", "chart-1", "chart-2", "line"]
    assert set(needed) <= set(T)
    assert all(T[name]["light"] != T[name]["dark"] for name in TEXT + BACKGROUNDS + ["map-sea"])


@pytest.mark.parametrize("theme", THEMES)
@pytest.mark.parametrize("text", TEXT)
@pytest.mark.parametrize("background", BACKGROUNDS)
def test_text_reaches_4_5_to_1_on_every_background(theme, text, background):
    assert contrast(T[text][theme], T[background][theme]) >= 4.5


@pytest.mark.parametrize("theme", THEMES)
def test_pressed_buttons_and_dark_text_on_the_accent(theme):
    assert contrast(T["on-accent"][theme], T["accent"][theme]) >= 4.5


@pytest.mark.parametrize("theme", THEMES)
@pytest.mark.parametrize("colour", MAP_COLOURS)
def test_each_map_colour_keeps_3_to_1_against_the_sea(theme, colour):
    assert contrast(T[colour][theme], T["map-sea"][theme]) >= 3


@pytest.mark.parametrize("theme", THEMES)
def test_each_ramp_runs_one_way_so_more_reads_as_further_from_the_sea(theme):
    ratios = [contrast(T["ramp-%d" % i][theme], T["map-sea"][theme]) for i in range(1, 7)]
    assert ratios == sorted(ratios) and len(set(ratios)) == 6


@pytest.mark.parametrize("theme", THEMES)
@pytest.mark.parametrize("colour", ["focus", "chart-1", "chart-2"])
@pytest.mark.parametrize("background", ["bg", "surface"])
def test_focus_ring_and_chart_marks_reach_3_to_1(theme, colour, background):
    assert contrast(T[colour][theme], T[background][theme]) >= 3


def test_no_colour_is_written_outside_the_token_block():
    rest = CSS.replace(token_block(CSS), "")
    rest = re.sub(r"/\*.*?\*/", "", rest, flags=re.S)
    assert HEX.findall(rest) == []
    assert FUNCTION_COLOUR.findall(rest) == []
    assert NAMED_COLOUR.findall(rest) == []
    # inside the block, every hex colour belongs to a light-dark() token or the shadow token
    block = re.sub(r"/\*.*?\*/", "", token_block(CSS), flags=re.S)
    assert len(HEX.findall(block)) == 2 * len(T)


@pytest.mark.parametrize("path", sorted((ROOT / "tariffatlas" / "web" / "templates").glob("*.html")),
                         ids=lambda p: p.name)
def test_no_template_writes_a_colour(path):
    html = path.read_text()
    assert HEX.findall(html) == []
    assert re.findall(r"style=\"[^\"]*(?:colou?r|background)", html) == []
    assert FUNCTION_COLOUR.findall(html) == []


@pytest.mark.parametrize("name", ["map.js", "theme.js", "news.js", "punishment.js"])
def test_the_scripts_read_colours_from_the_tokens(name):
    script = (STATIC / name).read_text()
    assert HEX.findall(script) == []
    assert re.findall(r"[\"']rgba?\(", script) == []


def test_the_map_reads_every_ramp_and_flow_token_it_draws():
    script = (STATIC / "map.js").read_text()
    assert '"--ramp-" + i' in script and '"--flow-" + i' in script and '"--flow-none"' in script
    for key in ("sea", "sea-glow", "graticule", "border", "land", "dot-edge", "chosen", "us", "hatch-bg", "hatch-line"):
        assert '"%s"' % key in script and "map-" + key in T


def test_reduced_motion_turns_every_transition_off():
    reduced = CSS[CSS.index("@media (prefers-reduced-motion: reduce)"):]
    assert "--duration-fast: 0s; --duration: 0s;" in reduced
    assert "transition-duration: 0s !important" in reduced and "animation-duration: 0s !important" in reduced


def test_the_theme_is_set_before_the_stylesheet_and_without_inline_script():
    # The app's Content-Security-Policy allows scripts only from 'self', so the theme is a file, loaded without
    # defer before the stylesheet, which sets data-theme before the first paint.
    base = (ROOT / "tariffatlas" / "web" / "templates" / "base.html").read_text()
    script, sheet = base.index("filename='theme.js'"), base.index("filename='style.css'")
    assert script < sheet and "defer" not in base[base.rfind("<script", 0, script):script]
    assert re.findall(r"<script>", base) == []
    theme = (STATIC / "theme.js").read_text()
    assert 'localStorage.getItem(KEY)' in theme and 'const KEY = "theme"' in theme


def test_the_charts_name_a_token_for_every_colour_they_draw():
    from tariffatlas import charts
    svg = charts.paired_bars("t", [("Wood", 4.0, 2.0)], ("Applied", "MFN")) + charts.intervals("t", [("a", -1, 0, 1)])
    svg += charts.lines("t", [0, 1], [("a", [0.5, 0.4]), ("b", [0.6, None])], band=(0, 1, "x"), marker=(0, [0.5, 0.6]))
    for colour in set(re.findall(r'(?:fill|stroke)="(#\w+)"', svg)):
        assert colour in charts.TOKEN
    painted = set(re.findall(r'class="([fs]-[\w-]+)', svg) + re.findall(r'class="[fs]-[\w-]+ ([fs]-[\w-]+)', svg))
    assert painted >= {"f-ink", "f-muted", "f-series-1", "f-series-2", "s-grid", "s-muted", "s-series-1", "s-surface",
                       "s-series-2", "s-ink", "f-grid"}
    for name in painted:
        assert re.search(r"\.chart \.%s \{ (?:fill|stroke): var\(--[\w-]+\); \}" % name, CSS), name


def test_the_lowest_text_pair_is_the_one_the_readme_quotes():
    pairs = [(contrast(T[text][theme], T[background][theme]), theme, text, background)
             for theme in THEMES for text in TEXT for background in BACKGROUNDS]
    lowest = min(pairs)
    assert lowest[1:] == ("light", "accent", "error-bg") and round(lowest[0], 2) == 5.49
