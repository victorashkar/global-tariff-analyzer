from urllib.parse import parse_qs, urlparse

from tariffatlas.sources import fedreg


def test_search_url_carries_the_query_and_start_date():
    params = parse_qs(urlparse(fedreg.search_url(fedreg.QUERIES["section 301"], page=2)).query)
    assert params["conditions[term]"] == ['"section 301"']
    assert params["conditions[publication_date][gte]"] == [fedreg.SINCE]
    assert params["page"] == ["2"]


def test_fixed_width_text_becomes_paragraphs():
    raw = "<html><pre>\n   Sec. 1. Duties\n   apply.\n\n   Sec. 2. Other &amp; more.\n</pre></html>"
    assert fedreg.clean_text(raw) == "Sec. 1. Duties apply.\nSec. 2. Other & more."


def test_a_sentence_split_by_a_page_break_is_rejoined():
    raw = "<pre>  a tariff of 10\n\n[[Page 12]]\n\n  percent on goods.</pre>"
    assert fedreg.clean_text(raw) == "a tariff of 10 percent on goods."


def test_paperwork_notices_are_skipped():
    assert not fedreg.keep({"title": "Agency Information Collection Activities; Comment Request"})
    assert fedreg.keep({"title": "Adjusting Imports of Copper Into the United States"})


def test_truncation_is_flagged_and_lands_on_a_paragraph_end():
    text = "first paragraph\nsecond paragraph"
    assert fedreg.truncate(text, limit=20) == ("first paragraph", True)
    assert fedreg.truncate(text, limit=100) == (text, False)
