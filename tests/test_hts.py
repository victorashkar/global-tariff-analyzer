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


def test_chapter_rows_keep_unnumbered_headings_and_drop_chapters_98_and_99():
    text = json.dumps([
        {"htsno": "0101", "indent": "0", "description": "Live horses:", "units": [], "general": "", "special": "",
         "other": "", "footnotes": []},
        {"htsno": "", "indent": "1", "description": "Horses:", "units": [], "general": "", "special": "", "other": ""},
        {"htsno": "0101.30.00.00", "indent": "1", "description": "Asses", "units": ["No."], "general": "6.8% ",
         "special": "Free (A+,AU)", "other": "15%"},
        {"htsno": "9802.00.40", "indent": "1", "description": "Repairs", "units": [], "general": "x", "special": "",
         "other": ""}])
    rows = hts.parse_chapters(text)
    assert [r["htsno"] for r in rows] == ["0101", "", "0101.30.00.00"]
    assert rows[2] == {"htsno": "0101.30.00.00", "indent": 1, "description": "Asses", "units": ["No."],
                       "general": "6.8%", "special": "Free (A+,AU)", "other": "15%"}


def test_the_current_release_and_its_start_date():
    text = json.dumps([{"name": "2026HTSRev23", "description": "2026 HTS Revision 23", "title": "Revision 23 (2026)",
                        "status": "archived", "releaseStartDate": "11/20/2026"},
                       {"name": "2026HTSRev24", "description": "2026 HTS Revision 24", "title": "Revision 24 (2026)",
                        "status": "current", "releaseStartDate": "12/07/2026"}])
    assert hts.current_release(text) == {"name": "2026HTSRev24", "description": "2026 HTS Revision 24",
                                         "title": "Revision 24 (2026)", "start": "2026-12-07"}
