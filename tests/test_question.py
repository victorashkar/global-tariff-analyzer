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


# Two countries in one question. Each country, its side (US duty on its goods, "us", or its duty on US goods,
# "theirs") and the order were read off the question by hand.
TWO_COUNTRIES = [
    ("US duty on Chinese and Indian electronics", [("CHN", "us"), ("IND", "us")]),
    ("What does Brazil charge on US goods versus Argentina?", [("BRA", "theirs"), ("ARG", "theirs")]),
    ("tariff on goods from Thailand vs goods from Vietnam", [("THA", "us"), ("VNM", "us")]),
    ("Do Canada and Mexico tax American steel?", [("CAN", "theirs"), ("MEX", "theirs")]),
    ("Is Japan's tariff on US food higher than Korea's?", [("JPN", "theirs"), ("KOR", "theirs")]),
    ("US tariff on Switzerland compared with the UK", [("CHE", "us"), ("GBR", "us")]),
    ("What does the US charge on Turkish goods and what does India charge on US goods?", [("TUR", "us"), ("IND", "theirs")]),
    ("India's duty on US machinery or the US duty on Vietnamese machinery", [("IND", "theirs"), ("VNM", "us")]),
    ("Trinidad and Tobago or Jamaica: US tariff", [("TTO", "us"), ("JAM", "us")]),      # "and" inside a name
    ("Hong Kong, China versus Taiwan: what is the US tariff?", [("HKG", "us"), ("TWN", "us")])]   # a comma too


@pytest.mark.parametrize("text,expected", TWO_COUNTRIES)
def test_two_countries_and_the_side_of_each(names, text, expected):
    found = names.find_all(text)
    assert [(iso, side) for (iso, *_), side in zip(found, question.sides(text, found, names))] == expected


def test_a_country_named_twice_is_one_country(names):
    assert [f[0] for f in names.find_all("Chinese steel: what does China charge on US steel?")] == ["CHN"]


def test_the_part_of_the_question_that_belongs_to_each_country(names):
    text = "What does Canada charge on US goods versus Mexico?"
    (_, canada, *span_c), (_, mexico, *span_m) = names.find_all(text)
    assert question.part_of(text, *span_c, names) == "What does Canada charge on US goods"
    assert question.part_of(text, *span_m, names) == "Mexico?"
    assert question.stated_side("Mexico?", mexico) is None              # so Mexico takes Canada's side


def test_three_countries_are_all_found(names):
    found = names.find_all("Compare US duty on steel from Japan, Korea and Germany")
    assert [f[0] for f in found] == ["JPN", "KOR", "DEU"] and len(found) > question.MOST_COUNTRIES
