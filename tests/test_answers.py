"""The answer lines, built straight from the store. Expected texts are read off data/ by hand."""
import re

from tariffatlas import answers


def program(store, program_id):
    return next(p for p in store.programs if p["id"] == program_id)


def test_every_line_has_the_four_fields_and_a_link(store):
    lines = (answers.us_rates(store, "CHN", None) + answers.their_rates(store, "IND", "Transportation")
             + answers.program_lines(store, program(store, "s232-metals"))
             + [answers.drawback_line(store, program(store, "ieepa"))])
    for line in lines:
        assert set(line) == {"text", "citation", "stage", "document"}
        assert line["citation"]["url"].startswith("https://")


def test_wits_line_prints_both_averages_with_two_decimals(store):
    # data/wits/tariffs.csv: India on US goods, Transportation, 2023: applied 8.8, MFN 8.8
    line = answers.wits_line(store, "IND", "USA", "Transportation")
    assert "Transportation, 2023: applied (trade-weighted) 8.80%, MFN (trade-weighted) 8.80%." in line["text"]
    assert line["stage"] == "statistics" and "retaliation" in line["text"]


def test_wits_line_without_a_figure_gives_the_reason(store):
    line = answers.wits_line(store, "USA", "TWN", None)
    assert line["text"].endswith("All Products: no figure. WITS publishes trade values but no tariff averages.")
    assert line["stage"] == "gap"


def test_us_rates_start_with_the_country_wide_heading_and_count_the_rest(store):
    lines = answers.us_rates(store, "CHN", None)
    assert lines[0]["document"] == "9903.05.31" and "12.5 points on top of the ordinary rate" in lines[0]["text"]
    assert lines[-1]["text"].startswith("13 more live headings name China")
    assert lines[-2]["document"] == "wits" and "Ordinary rates only" in lines[-2]["text"]


def test_their_rates_are_on_us_goods_then_on_the_world(store):
    first, second = answers.their_rates(store, "IND", None)
    assert "goods from United States" in first["text"] and "goods from World" in second["text"]


def test_program_lines_quote_the_status_then_cut_long_headings(store):
    lines = answers.program_lines(store, program(store, "s232-metals"))
    assert lines[0]["text"].startswith("Aluminum, steel, copper and derivatives (Section 232")
    assert 'The document says: "shall be set at an ad valorem rate of duty of 50 percent"' in lines[0]["text"]
    assert 1 < len(lines) <= 1 + answers.MOST_HEADINGS
    for line in lines[1:]:
        description = re.match(r"Heading \S+: (.*)\. Rate: ", line["text"]).group(1)
        assert len(description) <= answers.HEADING_TEXT_LIMIT + 3


def test_program_lines_for_one_country_leave_out_the_status(store):
    lines = answers.program_lines(store, program(store, "s232-metals"), "CHN")
    assert all(line["text"].startswith("Heading ") for line in lines)


def test_drawback_rules(store):
    assert answers.drawback_line(store, program(store, "s232-autos"))["text"].startswith("No drawback is available")
    assert answers.drawback_line(store, program(store, "s232-uas"))["text"].startswith(
        "Only manufacturing drawback is available")
    unstated = answers.drawback_line(store, program(store, "ieepa"))
    assert "state no drawback rule" in unstated["text"] and unstated["citation"] is answers.DRAWBACK_LAW


def test_proposals_are_newest_first_and_at_most_four(store):
    lines = answers.proposals(store, re.compile(r"\b(china|chinese)\b", re.I))
    dates = [line["text"][:10] for line in lines]
    assert lines and dates == sorted(dates, reverse=True) and len(lines) <= answers.MOST_PROPOSALS
    assert {line["stage"] for line in lines} == {"proposed or under review"}
