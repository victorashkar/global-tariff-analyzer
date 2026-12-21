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


def texts(table, column):
    return [row["cells"][column]["text"] for row in table["rows"]]


def test_comparison_of_us_duty_puts_both_countries_side_by_side_in_order(store):
    # data/wits/tariffs.csv: USA on CHN, Metals, 2023: 2.48 and 2.48; on VNM: 2.08 and 2.08.
    # data/hts/chapter99.json: 9903.05.31 (China) and 9903.05.84 (Vietnam), each "+ 12.5%".
    lines, table = answers.comparison(store, [("CHN", "China"), ("VNM", "Vietnam")], "Metals",
                                      program(store, "s232-metals"))
    assert [c["iso"] for c in table["countries"]] == ["CHN", "VNM"] and table["direction"] == "us"
    assert [row["measure"] for row in table["rows"]] == [
        "US country-wide chapter 99 duty", "US Aluminum, steel, copper and derivatives",
        "US ordinary rate, Metals, applied (trade-weighted)", "US ordinary rate, Metals, MFN (trade-weighted)"]
    assert texts(table, 0)[0] == "+12.5 points (9903.05.31)" and texts(table, 1)[0] == "+12.5 points (9903.05.84)"
    assert texts(table, 0)[2:] == ["2.48%", "2.48%"] and texts(table, 1)[2:] == ["2.08%", "2.08%"]
    assert [row["higher"] for row in table["rows"]] == ["same", "same", "China", "China"]
    assert "none names China" in texts(table, 0)[1] and table["missing"] == []
    # The answer lines are the two one-country answers, China's first, each with its citation.
    china = answers.us_rates(store, "CHN", "Metals") + answers.program_lines(store, program(store, "s232-metals"), "CHN")
    assert lines[:len(china)] == china and lines[len(china)]["document"] == "9903.05.84"
    for row in table["rows"]:
        assert all(c["citation"]["url"].startswith("https://") for c in row["cells"])


def test_a_duty_on_top_and_a_duty_in_total_are_not_one_measure(store):
    # 9903.05.74: Switzerland "12.5%" in total; 9903.05.81: the United Kingdom "+ 10%" on top.
    _, table = answers.comparison(store, [("CHE", "Swiss"), ("GBR", "UK")], "Mach and Elec")
    assert texts(table, 0)[0] == "12.5% in total (9903.05.74)" and texts(table, 1)[0] == "+10 points (9903.05.81)"
    assert table["rows"][0]["higher"] is None
    assert table["rows"][1]["higher"] == "Switzerland"      # 1.32% against 0.62%


def test_a_missing_figure_is_named_not_filled_in(store):
    # data/wits/gaps.csv: USA,TWN "WITS publishes trade values but no tariff averages"; USA,JPN 1.57 and 1.71.
    _, table = answers.comparison(store, [("TWN", "Taiwan"), ("JPN", "Japan")], None)
    assert table["missing"] == ["Taiwan"]
    assert texts(table, 0)[1:] == ["No figure: WITS publishes trade values but no tariff averages."] * 2
    assert texts(table, 1)[1:] == ["1.57%", "1.71%"]
    assert [row["higher"] for row in table["rows"]] == ["Japan", None, None]     # 12.5% and 10%, both in total
    assert [row["missing"] for row in table["rows"]] == [[], ["Taiwan"], ["Taiwan"]]


def test_comparison_of_their_tariffs_on_us_goods(store):
    # data/wits/tariffs.csv: KOR on USA, Food Products: applied 4.98, MFN 48.07; JPN 10.01 and 10.01;
    # on the world: JPN 9.39, KOR 13.65.
    lines, table = answers.comparison(store, [("JPN", "Japanese"), ("KOR", "Korean")], "Food Products", theirs=True)
    assert table["direction"] == "theirs"
    assert texts(table, 0) == ["10.01%", "10.01%", "9.39%"] and texts(table, 1) == ["4.98%", "48.07%", "13.65%"]
    assert [row["higher"] for row in table["rows"]] == ["Japan", "South Korea", "South Korea"]
    assert lines == answers.their_rates(store, "JPN", "Food Products") + answers.their_rates(store, "KOR", "Food Products")


def test_headings_of_its_own_are_not_compared_with_headings_for_any_origin(store):
    # 9903.04.62 "15%" names Switzerland; India gets 9903.04.60 "100%" and 9903.04.64 "+ 20%", which name no country.
    _, table = answers.comparison(store, [("CHE", "Switzerland"), ("IND", "India")], None, program(store, "s232-pharma"))
    row = table["rows"][1]
    assert row["cells"][0]["text"] == "9903.04.62 15% (headings naming Switzerland)"
    assert row["cells"][1]["text"] == "9903.04.60 100%, 9903.04.64 +20 (headings for any origin; none names India)"
    assert row["higher"] is None
