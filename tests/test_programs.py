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
