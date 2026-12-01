import json

import pytest

from tariffatlas.sources import hts

BASE = "The duty provided in the applicable subheading"
NAMES = {"Niger": "NER", "Nigeria": "NGA", "Canada": "CAN", "India": "IND", "Indonesia": "IDN",
         "Guinea": "GIN", "Japan": "JPN"}


@pytest.mark.parametrize("text,expected", [
    (BASE + " + 12.5%", ("additive", 12.5)),
    (BASE + " +10%", ("additive", 10.0)),
    (BASE + " plus 25%", ("additive", 25.0)),
    (BASE + " + 0%", ("none", 0.0)),
    (BASE, ("none", 0.0)),
    ("No change.", ("none", 0.0)),
    ("The duty provided inthe applicable subheading+ 25%", ("additive", 25.0)),   # typo in the schedule
    ("15%", ("total", 15.0)),
    (BASE + " + a duty of 25% upon the value of the non-U.S. content", ("partial", 25.0)),
    ("$50 per net ton", ("unread", None)),
    ("", ("unread", None)),
])
def test_rate_text(text, expected):
    assert hts.parse_rate(text) == expected


def countries(text):
    return hts.find_countries(text, dict(NAMES, **hts.ALIASES))


def test_one_country_among_exception_references():
    text = ("Except for products described in headings 9903.05.85–9903.05.93, articles the product "
            "of Canada, as provided for in U.S. note 52 to this subchapter")
    assert hts.product_of(text) and countries(text) == {"CAN"}


def test_names_inside_other_names_do_not_match():
    assert countries("articles the product of Nigeria, as provided for in U.S. note 2") == {"NGA"}
    assert countries("articles the product of Equatorial Guinea, as provided for") == {"GNQ"}
    assert countries("articles the product of South Korea, with an ad valorem rate") == {"KOR"}


def test_lists_union_and_any_country():
    assert countries("Articles that are the product of Japan, Taiwan or a member nation of the "
                     "European Union, as provided for in note 1") == {"JPN", "TWN", "EU"}
    assert countries("articles the product of any country, as provided for") == {"*"}
    assert countries("Semiconductor articles as provided for in subdivisions (a)") == set()


def test_both_apostrophes_are_understood():
    assert countries("articles the product of Côte d’Ivoire, as provided for") == {"CIV"}
    assert countries("articles the product of Côte d'Ivoire, as provided for") == {"CIV"}


def test_two_origins_joined_by_and():
    assert countries("articles the product of China and Hong Kong, as provided for") == {"CHN", "HKG"}


def test_only_full_headings_are_kept_and_markup_is_removed():
    items = [{"htsno": "", "description": "Blue-mold cheese:", "general": ""},
             {"htsno": "9903.01.78", "description": "<b></b>Articles the  product of Japan", "general": BASE}]
    rows = hts.parse(json.dumps(items), NAMES)
    assert [(r["htsno"], r["description"], r["countries"]) for r in rows] == [
        ("9903.01.78", "Articles the product of Japan", ["JPN"])]
