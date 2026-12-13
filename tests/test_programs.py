import datetime

import pytest

from tariffatlas import programs

PROGRAMS = [{"id": "a", "ranges": [["9903.01.01", "9903.02.91"]], "evidence": [
                {"document": "1", "quote": "no longer"}]},
            {"id": "b", "ranges": [["9903.03.01", "9903.03.11"]], "evidence": [
                {"document": "2", "quote": "ten percent"}]}]


def test_a_heading_is_matched_to_its_range():
    assert programs.program_for("9903.01.25", PROGRAMS)["id"] == "a"
    assert programs.program_for("9903.03.11", PROGRAMS)["id"] == "b"


def test_a_heading_outside_every_range_is_not_reviewed():
    assert programs.program_for("9903.41.05", PROGRAMS)["status"] == "not reviewed"


def test_a_quote_must_be_in_the_document_word_for_word():
    documents = [{"document_number": "1", "text": "shall no longer apply"},
                 {"document_number": "2", "text": "10 percent"}]
    assert programs.missing_evidence(PROGRAMS, documents) == [("b", "2")]


def test_a_program_without_evidence_is_reported():
    assert programs.missing_evidence([{"id": "c", "ranges": [], "evidence": []}], []) == [("c", None)]


def test_stored_ranges_do_not_overlap():
    assert programs.overlapping_ranges(programs.load()) == []


@pytest.mark.parametrize("text,expected", [
    ("Articles the product of China [Compiler's note: provision suspended.]", "suspended"),
    ("Articles [Compiler’s note: This heading and its note have expired.]", "ended"),
    ("Effective with respect to entries on or after January 1, 2025, and before January 1, 2026, x", "ended"),
    ("Effective with respect to entries, on or after January 10, 2027, of chassis", "not started"),
    ("Effective with respect to entries on or after January 1, 2026, articles", "in force"),
    ("Except for goods loaded before 12:01 a.m. on August 7, 2025, articles the product of X", "in force")])
def test_a_headings_own_words_can_switch_it_off(text, expected):
    assert programs.heading_status(text, "in force", datetime.date(2026, 12, 1)) == expected


def test_an_ended_action_stays_ended_whatever_the_heading_says():
    text = "Effective with respect to entries on or after January 10, 2027"
    assert programs.heading_status(text, "ended", datetime.date(2026, 12, 1)) == "ended"


def test_a_new_start_date_counts_once_it_has_come():
    text = "Effective with respect to entries, on or after January 10, 2027, of chassis"
    assert programs.heading_status(text, "in force", datetime.date(2027, 1, 10)) == "in force"


def test_a_drawback_rule_must_quote_its_document_too():
    program = dict(PROGRAMS[0], drawback={"rule": "none", "document": "1", "quote": "No drawback"})
    documents = [{"document_number": "1", "text": "shall no longer apply"}]
    assert programs.missing_evidence([program], documents) == [("a", "1")]
    documents[0]["text"] += ". No drawback shall be available"
    assert programs.missing_evidence([program], documents) == []


def test_each_drawback_condition_must_quote_the_rule_document_too():
    rule = {"rule": "manufacturing", "document": "1", "quote": "Manufacturing drawback",
            "conditions": [{"paragraph": "(8)(c)", "test": "declared", "quote": "At least 85 percent"}]}
    program = dict(PROGRAMS[0], drawback=rule)
    documents = [{"document_number": "1", "text": "shall no longer apply. Manufacturing drawback claims"}]
    assert programs.missing_evidence([program], documents) == [("a", "1")]
    documents[0]["text"] += " (c) At least 85 percent of the content"
    assert programs.missing_evidence([program], documents) == []
