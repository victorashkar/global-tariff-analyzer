import re
from xml.etree import ElementTree

import pytest

from tariffatlas import charts


def parse(svg):
    return ElementTree.fromstring(svg)


@pytest.mark.parametrize("span,step", [(10, 2), (1, 0.2), (0.3, 0.1), (47, 10), (0, 1)])
def test_steps_are_round(span, step):
    assert charts.nice_step(span) == pytest.approx(step)


def test_ticks_stay_inside_the_range():
    assert charts.ticks(-1.2, 2.1) == [-1, 0, 1, 2]


def test_missing_value_is_words_not_a_bar():
    svg = charts.paired_bars("t", [("Wood", 4.0, None), ("Fuels", 0.0, 2.0)], ("Applied", "MFN"))
    parse(svg)
    assert svg.count("no data") == 1
    assert len(re.findall(r"<rect[^>]*height=\"12\"", svg)) == 3      # a true zero still gets a mark


def test_bar_length_is_proportional():
    svg = charts.paired_bars("t", [("a", 10.0, 5.0)], ("x", "y"))
    widths = [float(w) for w in re.findall(r'width="([\d.]+)" height="12"', svg)]
    assert widths[0] == pytest.approx(2 * widths[1], rel=0.01)


def test_labels_are_escaped():
    svg = charts.paired_bars("<t>", [("<script>", 1.0, 1.0)], ("x", "y"))
    parse(svg)
    assert "<script>" not in svg


def test_interval_dot_sits_between_its_ends():
    svg = charts.intervals("t", [("a", -2.0, 1.0, 3.0)])
    parse(svg)
    line = re.search(r'<g>.*?x1="([\d.]+)" x2="([\d.]+)".*?cx="([\d.]+)"', svg)
    x1, x2, cx = map(float, line.groups())
    assert x1 < cx < x2 and (cx - x1) / (x2 - x1) == pytest.approx(0.6, abs=0.01)


def test_nothing_to_draw_gives_nothing():
    assert charts.paired_bars("t", [], ("a", "b")) == ""
    assert charts.intervals("t", [("a", None, None, None)]) == ""


def test_bars_are_proportional_and_labelled():
    svg = charts.bars("t", [("Duty & fees", 50.0), ("Goods", 100.0)], "${:.0f}".format)
    parse(svg)
    widths = [float(w) for w in re.findall(r'<rect [^>]*width="([\d.]+)"', svg)]
    assert widths[1] == pytest.approx(2 * widths[0], abs=0.2)
    assert "Duty &amp; fees: $50" in svg and charts.bars("t", [], str) == ""


def test_bars_of_zero_do_not_divide_by_zero():
    parse(charts.bars("t", [("None", 0.0)], str))


def test_lines_leave_a_gap_for_a_missing_value_and_place_the_marker():
    """x from 0 to 100 over pixels 56 to 696 and y from 0 to 1 over 254 to 34: (50, 0.5) is at (376, 144)."""
    svg = charts.lines("t", [0, 50, 100], [("a", [0.2, 0.5, 0.4]), ("b", [None, 0.5, None])], "%",
                       band=(50, 100, "shaded"), marker=(50, [0.5, None]))
    assert svg.count("<polyline") == 2                       # "b" has one point only: a run of one, no zero
    assert 'points="56.0,210.0 376.0,144.0 696.0,166.0"' in svg
    assert 'style="transform: translate(376.0px, 0px)"' in svg
    assert 'id="chart-marker-0"' in svg and 'translate(0px, 144.0px)' in svg
    assert 'id="chart-marker-1"' in svg and 'visibility="hidden"' in svg
    assert 'data-plot="56 696 34 254 0 100 0 1"' in svg and ">shaded</text>" in svg
    assert charts.lines("t", [], []) == ""
