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


# The first source of each side, written by hand: the live country-wide chapter 99 heading naming the country
# (USITC HTS 2026 as stored) for the US side, the WITS average for the other. Jamaica has no such heading, so its
# first line says so ("hts").
TWO_COUNTRY_ANSWERS = [
    ("US duty on Chinese and Indian electronics", [("CHN", "us", "9903.05.31"), ("IND", "us", "9903.05.44")]),
    ("What does Brazil charge on US goods versus Argentina?", [("BRA", "theirs", "wits"), ("ARG", "theirs", "wits")]),
    ("tariff on goods from Thailand vs goods from Vietnam", [("THA", "us", "9903.05.77"), ("VNM", "us", "9903.05.84")]),
    ("Do Canada and Mexico tax American steel?", [("CAN", "theirs", "wits"), ("MEX", "theirs", "wits")]),
    ("Is Japan's tariff on US food higher than Korea's?", [("JPN", "theirs", "wits"), ("KOR", "theirs", "wits")]),
    ("US tariff on Switzerland compared with the UK", [("CHE", "us", "9903.05.74"), ("GBR", "us", "9903.05.81")]),
    ("What does the US charge on Turkish goods and what does India charge on US goods?",
     [("TUR", "us", "9903.05.79"), ("IND", "theirs", "wits")]),
    ("India's duty on US machinery or the US duty on Vietnamese machinery",
     [("IND", "theirs", "wits"), ("VNM", "us", "9903.05.84")]),
    ("Trinidad and Tobago or Jamaica: US tariff", [("TTO", "us", "9903.05.78"), ("JAM", "us", "hts")]),
    ("Hong Kong, China versus Taiwan: what is the US tariff?", [("HKG", "us", "9903.05.43"), ("TWN", "us", "9903.05.76")])]


@pytest.mark.parametrize("question,expected", TWO_COUNTRY_ANSWERS)
def test_two_countries_are_answered_side_by_side(bot, question, expected):
    answer = bot.ask(question)
    assert answer["intent"] == "compare" and not answer["refused"]
    assert [(s["iso"], s["side"], s["lines"][0]["document"]) for s in answer["sides"]] == expected
    assert answer["lines"] == answer["sides"][0]["lines"] + answer["sides"][1]["lines"]
    for side in answer["sides"]:
        assert all(line["citation"]["url"] for line in side["lines"])


def test_each_side_is_built_from_its_own_country(bot, store):
    canada, mexico = bot.ask("Do Canada and Mexico tax American steel?")["sides"]
    assert canada["title"] == "Canada's duty on US goods" and mexico["title"] == "Mexico's duty on US goods"
    value = store.table("MEX", "USA").rows["Metals"]["ahs_weighted"]
    assert mexico["lines"][0]["text"].startswith("Mexico tariff on goods from") and "%.2f%%" % value in mexico["lines"][0]["text"]
    assert not any("Mexico" in line["text"] for line in canada["lines"])
    japan, korea = bot.ask("Compare US duty on steel from Japan and Korea")["sides"]
    assert (japan["title"], korea["title"]) == ("US duty on goods of Japan", "US duty on goods of South Korea")
    assert "12.5% in total" in japan["lines"][0]["text"]                 # 9903.05.49 sets a 12.5% total


@pytest.mark.parametrize("question", ["What is the US tariff on China?", "What does Mexico charge on US goods?",
                                      "What is proposed for Vietnam?", "copper duty"])
def test_a_question_naming_one_country_or_none_has_no_sides(bot, question):
    assert "sides" not in bot.ask(question)


def test_three_countries_are_refused_with_a_plain_message(bot):
    answer = bot.ask("Compare US duty on steel from Japan, Korea and Germany")
    assert answer["refused"] and answer["message"] == (
        "This question names 3 countries: Japan, South Korea and Germany. The question box compares two countries "
        "at most. Ask about two of them, or one at a time.")


def test_two_countries_with_no_rule_for_them_go_on_to_the_search(bot):
    # "agreement" is neither a rate, a proposal nor drawback, so neither side has a lookup; the stored texts are searched.
    assert bot.ask("agreement with Japan and the UK")["intent"] == "search"
