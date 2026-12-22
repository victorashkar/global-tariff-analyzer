"""Two countries in one question.

Every rate below was read by hand from data/wits/tariffs.csv (column ahs_weighted, year 2023), and every heading from
data/hts/chapter99.json (its countries and its "general" rate text), not from the code under test.
"""
import pytest

from tariffatlas.chat import Chatbot


@pytest.fixture(scope="module")
def bot(store):
    return Chatbot(store)


US, THEIRS = "us", "theirs"
# question, direction, product group, (country, rate, headings), (country, rate, headings), the summary's verdict
TABLE = [
    ("Is China's duty on machinery higher than Vietnam's?", US, "Mach and Elec",
     ("China", "1.05%", ["9903.05.31"]), ("Vietnam", "0.45%", ["9903.05.84"]), "China's is 0.60 points higher"),
    ("Compare Mexico and Canada on steel", US, "Metals",
     ("Mexico", "0.00%", ["9903.05.55"]), ("Canada", "0.00%", ["9903.05.29"]), "the same"),
    ("What do Mexico and Canada charge on US steel?", THEIRS, "Metals",
     ("Mexico", "0.00%", []), ("Canada", "0.73%", []), "Canada's is 0.73 points higher"),
    ("Germany versus Italy: US duty on footwear", US, "Footwear",
     ("Germany", "12.11%", ["9903.05.39"]), ("Italy", "9.68%", ["9903.05.39"]), "Germany's is 2.43 points higher"),
    ("India or Brazil, which pays less US tariff on textiles?", US, "Textiles and Clothing",
     ("India", "9.21%", ["9903.05.44"]), ("Brazil", "6.38%", ["9903.05.01", "9903.05.27"]),
     "India's is 2.83 points higher"),
    ("Japanese and Korean cars: what does the US charge?", US, "Transportation",
     ("Japan", "2.40%", ["9903.05.49"]), ("South Korea", "0.01%", ["9903.05.71"]), "Japan's is 2.39 points higher"),
    ("What tariffs do India and Brazil charge on American food?", THEIRS, "Food Products",
     ("India", "46.92%", []), ("Brazil", "13.94%", []), "India's is 32.98 points higher"),
    ("Switzerland vs Vietnam, US tariff on all goods", US, "All Products",
     ("Switzerland", "2.51%", ["9903.05.74"]), ("Vietnam", "3.84%", ["9903.05.84"]), "Vietnam's is 1.33 points higher"),
    ("Is the US duty on Thai machinery lower than on Indonesian?", US, "Mach and Elec",
     ("Thailand", "0.03%", ["9903.05.77"]), ("Indonesia", "0.01%", ["9903.05.45"]), "Thailand's is 0.02 points higher"),
    ("Japan and South Korea: who charges more on US machinery?", THEIRS, "Mach and Elec",
     ("Japan", "0.00%", []), ("South Korea", "0.00%", []), "the same")]


@pytest.mark.parametrize("question,direction,group,first,second,verdict", TABLE)
def test_two_countries_side_by_side(bot, question, direction, group, first, second, verdict):
    answer = bot.ask(question)
    assert answer["intent"] == "compare" and not answer["refused"]
    assert [c["name"] for c in answer["columns"]] == [first[0], second[0]]
    assert verdict in answer["summary"] and group in answer["summary"]
    for column, (name, rate, headings) in zip(answer["columns"], (first, second)):
        wits = [line for line in column["lines"] if line["document"] == "wits"]
        if direction == US:
            assert wits[0]["text"].startswith("Ordinary US rate on goods of %s, %s, 2023: %s" % (name, group, rate))
            assert [line["document"] for line in column["lines"][:len(headings)]] == headings
        else:
            assert wits[0]["text"].startswith("%s tariff on goods from United States of America, %s, 2023: %s"
                                              % (name, group, rate))
            assert "tariff on goods from World" in wits[1]["text"] and len(column["lines"]) == 2
        assert wits[0]["citation"]["period"] == "2023"
        for line in column["lines"]:
            assert line["citation"]["url"].startswith("https://") and line["citation"]["retrieved"]
    assert answer["lines"] == answer["columns"][0]["lines"] + answer["columns"][1]["lines"]


def test_a_named_action_adds_its_headings_under_both(bot):
    answer = bot.ask("Compare Mexico and Canada on steel")
    for column in answer["columns"]:
        assert "9903.82.02" in [line["document"] for line in column["lines"]]


def test_a_missing_rate_is_said_and_not_compared(bot):
    answer = bot.ask("US tariff on Japan and Taiwan")
    assert "only Japan has a figure" in answer["summary"]
    assert "no figure" in answer["columns"][1]["lines"][-1]["text"]


@pytest.mark.parametrize("question", ["China, Vietnam and Mexico on toys",
                                      "Compare tariffs on Japan, Korea, Taiwan and India"])
def test_more_than_two_countries_are_refused_politely(bot, question):
    answer = bot.ask(question)
    assert answer["refused"] and "at most two countries" in answer["message"]
    assert "China, Vietnam and Mexico" in answer["message"] or "names 4" in answer["message"]


def test_the_same_country_twice_is_answered_as_one(bot):
    answer = bot.ask("Is the US tariff on China higher than on Chinese goods last year?")
    assert answer["intent"] == "rates" and "columns" not in answer
    assert answer["lines"][0]["document"] == "9903.05.31"


def test_proposals_for_two_countries_come_in_two_columns(bot):
    answer = bot.ask("What is proposed for Vietnam and Switzerland?")
    vietnam, switzerland = answer["columns"]
    assert answer["intent"] == "proposals" and vietnam["lines"][0]["document"] == "2026-11043"
    assert not switzerland["lines"] and "names Switzerland" in switzerland["note"]


def test_drawback_covers_the_actions_of_both_countries(bot):
    # India's only country-wide heading (9903.05.44) is under the forced-labor action; Brazil has its own action too.
    one = bot.ask("Drawback on duties on Indian goods?")
    both = bot.ask("Drawback on duties on Indian and Brazilian goods?")
    assert [line["document"] for line in one["lines"]] == ["s301-forced-labor"]
    assert both["intent"] == "drawback"
    assert sorted(line["document"] for line in both["lines"]) == ["s301-brazil", "s301-forced-labor"]
