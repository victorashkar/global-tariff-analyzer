"""Reading a question, without looking anything up. Each expected value is read off the question by hand."""
import pytest

from tariffatlas import question


@pytest.fixture(scope="module")
def names(store):
    return question.CountryNames(store.countries)


@pytest.mark.parametrize("text,iso,words", [
    ("What tariff do Italian goods face in America?", "ITA", "Italian"),
    ("US duty rate for Argentina", "ARG", "Argentina"),
    ("tariffs on the uk", "GBR", "uk"),
    ("What does the United States charge?", None, None),
    ("drawback for lumber duties", None, None)])
def test_the_country_and_the_words_used(names, text, iso, words):
    assert names.find(text) == (iso, words)


def test_a_name_inside_another_word_is_not_a_country(names):
    assert names.find("thailand") == ("THA", "thailand")
    assert names.find("ukulele exports") == (None, None)


def test_every_name_of_one_country_is_matched_for_proposals(names):
    pattern = names.pattern_for("CHN", "Chinese")
    assert pattern.search("Shipbuilding in China: request for comments")
    assert pattern.search("Notice on CHINESE vessels")
    assert not pattern.search("Notice on Indian vessels")


@pytest.mark.parametrize("text,group", [
    ("What does Korea charge on US food?", "Food Products"),
    ("tariff on Indian cars", "Transportation"),
    ("Canadian steel", "Metals"),
    ("Does the UK tax American goods?", None)])
def test_product_group(text, group):
    assert question.product_group(text) == group


@pytest.mark.parametrize("text,program", [
    ("Are the IEEPA tariffs still in effect?", "ieepa"),
    ("Is the section 122 surcharge still running?", "s122"),
    ("heavy-duty trucks from Mexico", "s232-trucks"),      # trucks are checked before cars
    ("What duty applies to drones?", "s232-uas"),
    ("Can I get a refund of semiconductor tariffs on export?", "s232-chips"),
    ("What is the US tariff on China?", None)])
def test_tariff_action_named(text, program):
    assert question.program_id(text) == program


def test_intent_patterns():
    assert question.ADVICE.search("Should I buy Ford stock?")
    assert not question.ADVICE.search("What is the duty on Ford parts?")
    assert question.PROPOSED.search("What is proposed for Brazil?")
    assert question.DRAWBACK.search("Can I get a refund?")
    assert question.RATE_QUESTION.search("tariff rate for Switzerland")
    assert not question.RATE_QUESTION.search("Who won the world cup?")


def test_direction_needs_the_other_country_doing_the_charging():
    assert question.partner_charges_us("Tariffs on US exports by Japan", "Japan")
    assert not question.partner_charges_us("What duty applies to goods from Vietnam?", "Vietnam")


@pytest.mark.parametrize("text,found", [
    # names as stored, as the schedule's aliases and as demonyms
    ("Is China's duty on machinery higher than Vietnam's?", [("CHN", "China"), ("VNM", "Vietnam")]),
    ("Compare Mexico and Canada on steel", [("MEX", "Mexico"), ("CAN", "Canada")]),
    ("South Korea or Türkiye for tires?", [("KOR", "South Korea"), ("TUR", "Türkiye")]),
    ("Chinese versus Vietnamese furniture", [("CHN", "Chinese"), ("VNM", "Vietnamese")]),
    ("Swiss watches or Japanese ones, what does the US charge?", [("CHE", "Swiss"), ("JPN", "Japanese")]),
    ("Hong Kong, China against Taiwan", [("HKG", "Hong Kong, China"), ("TWN", "Taiwan")]),
    # the same country twice, by two names, is one country
    ("Japan vs Japanese cars", [("JPN", "Japan")]),
    ("Is China's rate higher than Chinese rates last year?", [("CHN", "China")]),
    ("UK or Britain or the United Kingdom?", [("GBR", "UK")]),
    # three countries, in the order named
    ("China, Vietnam and Mexico on toys", [("CHN", "China"), ("VNM", "Vietnam"), ("MEX", "Mexico")]),
    # the United States is the other side, never one of the countries
    ("Does the US charge more on India than on America?", [("IND", "India")]),
    ("What does the United States charge?", [])])
def test_every_country_named_once_in_order(names, text, found):
    assert names.find_all(text) == found


def test_comparison_words():
    for text in ("Compare Mexico and Canada", "Is China higher than Vietnam?", "Japan vs Korea", "Chile versus Peru",
                 "difference between Brazil and Argentina"):
        assert question.COMPARE.search(text), text
    assert not question.COMPARE.search("Mexico and Canada")
