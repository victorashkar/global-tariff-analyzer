import pytest

from tariffatlas.chat import Chatbot


@pytest.fixture(scope="module")
def bot(store):
    return Chatbot(store)


def documents(answer):
    return [line["document"] for line in answer["lines"]]


@pytest.mark.parametrize("question,theirs", [
    ("What tariff does India charge on US vehicles?", True),
    ("What does China charge on American goods?", True),
    ("What is the Canadian tariff on American steel?", True),
    ("Does the UK tax American goods?", True),
    ("Tariffs on US exports by Japan", True),
    ("What is the US tariff on China?", False),
    ("What duty applies to goods from Vietnam?", False),
    ("How much does the United States charge on imports from Mexico?", False),
    ("tariff rate for Switzerland", False)])
def test_direction_of_the_question(bot, question, theirs):
    iso, name = bot.country(question)
    assert iso and bot.partner_charges_us(question, name) is theirs


def test_the_united_states_is_never_the_partner(bot):
    assert bot.country("What does the United States charge?") == (None, None)


def test_us_rate_comes_from_the_live_heading_with_its_link(bot):
    line = bot.ask("What is the US tariff on China?")["lines"][0]
    assert line["document"] == "9903.05.31" and "12.5 points" in line["text"]
    assert line["citation"]["url"].endswith("9903.05.31")


def test_partner_rate_uses_the_product_group(bot, store):
    line = bot.ask("What tariff does India charge on US vehicles?")["lines"][0]
    value = store.table("IND", "USA").rows["Transportation"]["ahs_weighted"]
    assert "Transportation" in line["text"] and "%.2f%%" % value in line["text"]
    assert "retaliation, are not in it" in line["text"]


def test_a_missing_rate_is_said_not_guessed(bot):
    text = " ".join(line["text"] for line in bot.ask("US tariff on Taiwan")["lines"])
    assert "no figure" in text and "no tariff averages" in text


def test_ended_duties_are_reported_as_ended(bot):
    answer = bot.ask("Are the IEEPA tariffs still in effect?")
    assert answer["lines"][0]["stage"] == "ended"
    assert "shall no longer be in effect" in answer["lines"][0]["text"]
    assert len(answer["lines"]) == 1                      # no rate of an ended duty is listed


def test_lapsed_surcharge(bot):
    assert bot.ask("Is the section 122 surcharge still running?")["lines"][0]["stage"] == "lapsed"


def test_proposals_are_labelled_and_newest_first(bot):
    answer = bot.ask("What is proposed for Brazil?")
    assert documents(answer)[0] == "2026-24231"
    assert {line["stage"] for line in answer["lines"]} == {"proposed or under review"}


@pytest.mark.parametrize("question", ["Should I buy Ford stock?", "Which stocks win from tariffs?",
                                      "Will the stock market fall after this?"])
def test_investment_questions_are_refused(bot, question):
    answer = bot.ask(question)
    assert answer["refused"] and "investment advice" in answer["message"]


@pytest.mark.parametrize("question", ["Who won the world cup?", "best pizza in Chicago", "", "   ",
                                      "Write me a poem about the sea", "asdf qwer"])
def test_questions_outside_the_sources_are_refused(bot, question):
    assert bot.ask(question)["refused"]


def test_every_line_of_every_answer_has_a_citation(bot):
    for question in ("US tariff on Japan", "What duty applies to drones?", "investigation of coal",
                     "What does Korea charge on US food?", "shipbuilding action on China"):
        answer = bot.ask(question)
        assert answer["lines"], question
        for line in answer["lines"]:
            assert line["citation"]["url"].startswith("https://") and line["citation"]["retrieved"]


def test_searched_answers_are_word_for_word_from_the_document(bot, store):
    for line in bot.ask("investigation of anthracite coal")["lines"]:
        document = store.documents.get(line["document"])
        if document:
            source = " ".join(document["text"].split())
            for sentence in line["text"].split(". ")[:1]:
                assert sentence in source


@pytest.mark.parametrize("question,words", [
    ("Is drawback available on steel duties?", "Only manufacturing drawback is available"),
    ("Can I get a refund of semiconductor tariffs on export?", "No drawback is available"),
    ("drawback for lumber duties", "Drawback is available for the duties of Timber"),
    ("Drawback on duties on Brazilian goods?", "state no drawback rule")])
def test_drawback_questions_quote_the_rule_of_the_action(bot, question, words):
    answer = bot.ask(question)
    assert answer["intent"] == "drawback" and words in answer["lines"][0]["text"]
    assert all(line["citation"]["url"] for line in answer["lines"])


def test_drawback_with_no_action_on_the_country_falls_through_to_its_rates(bot):
    # No country-wide chapter 99 heading names Aruba, so there is no action whose drawback rule to quote.
    answer = bot.ask("Drawback on duties on goods from Aruba?")
    assert answer["intent"] == "rates" and documents(answer) == ["hts", "wits"]


def test_proposed_with_no_titled_proposal_searches_proposals_only(bot):
    # No proposal title names Switzerland; the rate rule must not answer a question about proposals.
    answer = bot.ask("What tariff is proposed for Switzerland?")
    assert answer["intent"] == "search"
    assert {line["stage"] for line in answer["lines"]} == {"proposed or under review"}


def rows(answer, column):
    return [row["cells"][column]["text"] for row in answer["comparison"]["rows"]]


def test_two_countries_are_answered_side_by_side(bot):
    answer = bot.ask("Is the US tariff on steel higher for China or Vietnam?")
    assert answer["intent"] == "compare" and not answer["refused"]
    table = answer["comparison"]
    assert [c["name"] for c in table["countries"]] == ["China", "Vietnam"] and table["group"] == "Metals"
    assert rows(answer, 0)[2] == "2.48%" and rows(answer, 1)[2] == "2.08%"   # data/wits/tariffs.csv, Metals 2023
    assert {"9903.05.31", "9903.05.84", "9903.82.02"} <= set(documents(answer))


def test_a_comparison_needs_no_rate_word(bot):
    # "Compare Canadian and Mexican autos" names no rate; one country and these words went to the autos action.
    answer = bot.ask("Compare Canadian and Mexican autos")
    assert answer["intent"] == "compare"
    assert answer["comparison"]["rows"][1]["measure"] == "US Passenger vehicles, light trucks and parts"
    assert rows(answer, 0)[3] == "4.32%" and rows(answer, 1)[3] == "8.06%"     # USA,CAN and USA,MEX MFN, 2023


def test_their_tariffs_when_either_country_does_the_charging(bot):
    answer = bot.ask("What do Canada and Mexico charge on US goods?")
    assert answer["comparison"]["direction"] == "theirs"
    assert rows(answer, 0)[0] == "3.10%" and rows(answer, 1)[0] == "0.01%"     # CAN,USA and MEX,USA applied


def test_the_country_with_no_stored_figure_is_named(bot):
    answer = bot.ask("US tariff on Taiwan or Japan")
    assert answer["comparison"]["missing"] == ["Taiwan"]
    assert "no figure" in " ".join(line["text"] for line in answer["lines"])


def test_one_country_under_two_names_is_answered_as_one(bot):
    assert bot.ask("US tariff on the UK and Britain")["intent"] == "rates"


def test_proposals_and_drawback_with_two_countries_keep_to_the_first(bot):
    assert bot.ask("What is proposed for Brazil and India?")["intent"] == "proposals"
    answer = bot.ask("Drawback on duties on Brazilian or Indian goods?")
    assert answer["intent"] == "drawback" and "comparison" not in answer
