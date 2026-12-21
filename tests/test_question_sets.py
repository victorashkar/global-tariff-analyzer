"""The recorded question set: the reader must still read every question as it did when the set was frozen.

tests/data/questions_recorded.csv was written once, from the reader that read one country per question, and is
never rewritten. A row that fails here is a change to how an old question is read or answered: list it in the
CHANGELOG with the reason, and do not edit the row to make the test pass.
"""
import re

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


TWO = question_sets.load(question_sets.TWO_COUNTRIES)


def test_the_new_set_has_the_cases_the_roadmap_asks_for():
    assert len(TWO) == 13 and tuple(TWO[0]) == question_sets.TWO_COUNTRY_FIELDS
    assert any(row["missing"] for row in TWO)                                     # one country has no figure
    assert any({row["first_words"], row["second_words"]} == {"Swiss", "UK"} for row in TWO)   # demonym and code
    assert {row["direction"] for row in TWO} == {"us", "theirs"}
    assert all(row["checked_against"].startswith("data/") for row in TWO)
    assert not {row["question"] for row in TWO} & {row["question"] for row in RECORDED}


@pytest.mark.parametrize("row", TWO, ids=[row["question"] for row in TWO])
def test_every_two_country_question_is_read_and_answered_as_checked(bot, row):
    now = question_sets.two_country_reading(bot, row["question"])
    assert now == {k: v for k, v in row.items() if k != "checked_against"}


@pytest.mark.parametrize("row", TWO, ids=[row["question"] for row in TWO])
def test_every_average_in_the_new_set_is_a_figure_of_the_note_saying_where_it_was_checked(row):
    """Each cell's percentage (2.48%, 0.00%) is among the stored figures the note quotes (2.48, 0.0)."""
    noted = {float(n) for n in re.findall(r"(?<![\d.])\d+\.\d+(?![\d.])", row["checked_against"])}
    for figure in re.findall(r"(\d+\.\d+)%", row["first_figures"] + " " + row["second_figures"]):
        assert float(figure) in noted, figure
