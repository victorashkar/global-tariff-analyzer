import math

import pytest

from tariffatlas import retrieval

ITEMS = [{"title": "Copper", "text": "a duty on copper pipes"},
         {"title": "Steel", "text": "a duty on steel beams and steel plate"},
         {"title": "Wood", "text": "timber and furniture"}]


def test_rare_words_decide_the_ranking():
    index = retrieval.Index(ITEMS)
    assert index.search("duty on steel")[0][2]["title"] == "Steel"
    assert index.search("lumber")[0][2]["title"] == "Wood"       # lumber = timber


def test_idf_by_hand():
    """'duty' is in 2 of 3 items: ln(1 + (3 - 2 + 0.5) / (2 + 0.5)) = ln 1.6."""
    assert retrieval.Index(ITEMS).idf("duty") == pytest.approx(math.log(1.6))


def test_score_by_hand():
    """One item, so length = average and the length term is 1. tf of 'copper' = 1 + 2 from the title."""
    index = retrieval.Index(ITEMS[:1])
    score, coverage, _ = index.search("copper")[0]
    idf = math.log(1 + 0.5 / 1.5)
    assert score == pytest.approx(idf * 3 * 2.4 / (3 + 1.4))
    assert coverage == pytest.approx(1.0)


def test_coverage_falls_when_question_words_are_unknown():
    _, coverage, _ = retrieval.Index(ITEMS).search("copper football")[0]
    assert coverage < 0.6


def test_nothing_matches_gives_nothing():
    assert retrieval.Index(ITEMS).search("the of and") == []
    assert retrieval.Index(ITEMS).search("penguin") == []


def test_sentences_do_not_break_at_abbreviations():
    text = "Goods entered at 12:01 a.m. eastern time pay. Products of the U.S. Virgin Islands do not."
    assert retrieval.sentences(text) == ["Goods entered at 12:01 a.m. eastern time pay.",
                                         "Products of the U.S. Virgin Islands do not."]


def test_passages_keep_all_words_and_respect_the_size():
    text = "\n".join("word%d " % i * 30 for i in range(9))
    chunks = retrieval.passages(text, size=100)
    assert sum(len(c.split()) for c in chunks) == 270
    assert max(len(c.split()) for c in chunks) <= 100


def test_best_sentences_stay_in_order():
    text = "Copper pays 50 percent. Wood is free. Copper wire is exempt."
    assert retrieval.best_sentences(text, "copper") == ["Copper pays 50 percent.", "Copper wire is exempt."]
