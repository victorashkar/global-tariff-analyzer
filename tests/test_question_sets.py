"""The recorded question set: the reader must still read every question as it did when the set was frozen.

tests/data/questions_recorded.csv was written once, from the reader that read one country per question, and is
never rewritten. A row that fails here is a change to how an old question is read or answered: list it in the
CHANGELOG with the reason, and do not edit the row to make the test pass.
"""
import pytest

from tariffatlas import question_sets
from tariffatlas.chat import Chatbot

RECORDED = question_sets.load(question_sets.RECORDED)


@pytest.fixture(scope="module")
def bot(store):
    return Chatbot(store)


def test_the_recorded_set_is_the_fifty_scored_questions():
    assert len(RECORDED) == 50 and len({row["question"] for row in RECORDED}) == 50
    assert sum(row["expect"] == "REFUSE" for row in RECORDED) == 11
    assert tuple(RECORDED[0]) == question_sets.RECORDED_FIELDS


@pytest.mark.parametrize("row", RECORDED, ids=[row["question"] for row in RECORDED])
def test_every_recorded_question_is_read_and_answered_as_recorded(bot, row):
    now = question_sets.recorded_reading(bot, row["question"])
    assert now == {k: v for k, v in row.items() if k != "expect"}


def test_key_figures_are_rates_in_order_each_once():
    answer = {"lines": [{"text": "12.5 points under 9903.05.31; WITS 2.48%, MFN 2.48%."}, {"text": "15% in total"}]}
    assert question_sets.key_figures(answer) == "12.5 points; 2.48%; 15%"
