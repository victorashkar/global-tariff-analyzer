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


@pytest.mark.parametrize("text,pair", [
    ("Is the US tariff on steel higher for China or Vietnam?", [("CHN", "China"), ("VNM", "Vietnam")]),
    ("Compare Canadian and Mexican autos", [("CAN", "Canadian"), ("MEX", "Mexican")]),
    ("Compare Mexican and Canadian autos", [("MEX", "Mexican"), ("CAN", "Canadian")]),     # the order is kept
    ("Swiss and UK machinery", [("CHE", "Swiss"), ("GBR", "UK")]),                        # a demonym and a code
    ("South Korea or North Korea", [("KOR", "South Korea"), ("PRK", "North Korea")]),
    ("China, Vietnam and Thailand", [("CHN", "China"), ("VNM", "Vietnam")])])             # the first two only
def test_two_countries_in_the_order_named(names, text, pair):
    assert names.two(text) == pair


@pytest.mark.parametrize("text", ["US tariff on the UK and Britain",     # one country under two names
                                  "What is the US tariff on China?", "What duty applies to steel?",
                                  "What does the United States charge on Turkish goods?"])
def test_one_country_or_none_is_not_a_pair(names, text):
    assert names.two(text) is None


def test_every_country_named_each_once(names):
    assert names.find_all("UK, Britain, Swiss, Switzerland and the UK") == [("GBR", "UK"), ("CHE", "Swiss")]


def test_compare_words():
    for text in ("Compare Canadian and Mexican autos", "Is it higher for China or Vietnam?", "Vietnam versus Bangladesh",
                 "difference between Swiss and UK tariffs", "Which is lower?"):
        assert question.COMPARE.search(text), text
    assert not question.COMPARE.search("What is the US tariff on China?")
