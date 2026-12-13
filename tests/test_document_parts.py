"""Federal Register documents stored whole, split into their body and annexes (data/federal_register/document_parts.jsonl).

Until December 2026 each text was cut at a paragraph end before 24,000 characters, and 21 of the 125 documents lost
their ends, most of them their annexes. The hand counts below were made against the Federal Register's own record of
each document (the API's start_page and end_page) and the printed PDF on govinfo.gov, page by page:

Proclamation 11021 of April 2026 (document 2026-06960, aluminum, steel and copper), 91 FR 18201:

    Federal Register pages                   18201 to 18266                              66 pages
    proclamation text, up to the signature   18201 to 18208                               8 pages
    annexes (I-A, I-B, II, III and IV),      18209 to 18266, one image a page            58 pages
    printed only as page images

    The stored text: the body runs to "Billing code 3395-F4-P" after the signature; then 58 lines
    "[GRAPHIC] [TIFF OMITTED] TD09AP26.020" to ".077" (77 - 20 + 1 = 58), one per annex page, kept as one part,
    "Annex (page images)". Its words exist only as images, at the Federal Register too, so they cannot be searched.

USTR notice 2026-14542 of July 2026 (section 301 action on Brazil), 91 FR 45516:

    Federal Register pages                   45516 to 45615                             100 pages
    notice text                              45516 to 45522 (Annex I's heading on 45522)
    Annex I, the new headings 9903.05.01-.09 and U.S. note 50, as text      to 45529
    Annex II's heading and notes                                            45529
    Annex II's product list, one image a page   45530 to 45615              86 pages

    The stored text: Annex I from character 50,211 (36,123 characters, no image), Annex II from 86,334 with 86
    page images.
"""
import json

import pytest

from tariffatlas import programs
from tariffatlas.chat import Chatbot
from tariffatlas.paths import DATA
from tariffatlas.sources import fedreg

FOLDER = DATA / "federal_register"
OLD_CUT = 24000


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


@pytest.fixture(scope="module")
def documents():
    return {d["document_number"]: d for d in read_jsonl(FOLDER / "documents.jsonl")}


@pytest.fixture(scope="module")
def parts():
    out = {}
    for part in read_jsonl(FOLDER / "document_parts.jsonl"):
        out.setdefault(part["document_number"], []).append(part)
    return out


def test_no_stored_document_is_cut(documents):
    """Each text is as long as it was when read, and ends with the document's own filing line."""
    assert len(documents) == 125
    for number, document in documents.items():
        assert "text_truncated" not in document, number
        assert len(document["text"]) == document["text_chars"], number
        assert "[FR Doc. %s Filed" % number in document["text"][-400:], number
    assert sum(d["text_chars"] > OLD_CUT for d in documents.values()) == 21
    assert max(d["text_chars"] for d in documents.values()) == 269510       # 2026-11158, its Annex 211,198 characters


def test_the_stored_parts_are_the_split_of_the_stored_text(documents, parts):
    assert set(parts) == set(documents)
    for number, document in documents.items():
        stored = [{k: p[k] for k in ("part", "heading", "char_start", "char_end", "page_images")}
                  for p in parts[number]]
        assert stored == fedreg.split_parts(document["text"], document["type"] == "Presidential Document"), number
        assert all(p["title"] == document["title"] and p["chars"] == p["char_end"] - p["char_start"]
                   for p in parts[number])
        assert parts[number][0]["char_start"] == 0 and parts[number][-1]["char_end"] == len(document["text"])
        assert all(a["char_end"] == b["char_start"] for a, b in zip(parts[number], parts[number][1:]))


def test_the_annexes_of_proclamation_11021_counted_by_hand(documents, parts):
    document = documents["2026-06960"]
    assert (document["proclamation_number"], document["citation"]) == ("11021", "91 FR 18201")
    body, annex = parts["2026-06960"]
    assert (body["part"], annex["part"], annex["page_images"]) == ("body", fedreg.IMAGE_ANNEX, 58)
    words = document["text"][body["char_start"]:body["char_end"]]
    assert words.rstrip().endswith("(Presidential Sig.)\nBilling code 3395-F4-P")
    assert all(name in words for name in ("Annex I-B", "Annex II", "Annex III", "Annex IV"))
    images = document["text"][annex["char_start"]:annex["char_end"]].splitlines()[:-1]
    assert images[0].endswith("TD09AP26.020") and images[-1].endswith("TD09AP26.077") and len(images) == 58


def test_the_annexes_of_the_brazil_notice_counted_by_hand(parts):
    found = [(p["part"], p["char_start"], p["chars"], p["page_images"]) for p in parts["2026-14542"]]
    assert found == [("body", 0, 50211, 0), ("Annex I", 50211, 36123, 0), ("Annex II", 86334, 4961, 86)]


def test_74_annexes_in_61_of_the_125_documents(parts):
    every = [p for ps in parts.values() for p in ps]
    annexes = [p for p in every if p["part"] != fedreg.BODY]
    assert len(every) == 199 and len(annexes) == 74 and len({p["document_number"] for p in annexes}) == 61
    assert sum(p["part"] == fedreg.IMAGE_ANNEX for p in every) == 38


ANNEX_QUOTE = "heading 9903.05.01 imposes an additional ad valorem rate of duty on imports of all products of Brazil"


def test_a_status_quotes_a_sentence_found_only_after_character_24000_and_names_its_annex(store, documents):
    """The section 301 action on Brazil quotes U.S. note 50 as Annex I of 2026-14542 inserts it; the sentence is at
    character 55,259, inside Annex I (50,211 to 86,334), and nowhere before the old cut."""
    text = documents["2026-14542"]["text"]
    assert text.find(ANNEX_QUOTE) == 55259 and ANNEX_QUOTE not in text[:OLD_CUT]
    brazil = next(p for p in store.programs if p["id"] == "s301-brazil")
    assert {"document": "2026-14542", "part": "Annex I", "quote": ANNEX_QUOTE} in brazil["evidence"]
    assert programs.missing_evidence(store.programs, list(store.documents.values())) == []
    # Named in the wrong part, the same words fail the check.
    wrong = dict(brazil, evidence=[{"document": "2026-14542", "part": "Annex II", "quote": ANNEX_QUOTE}])
    assert programs.missing_evidence([wrong], list(store.documents.values())) == [("s301-brazil", "2026-14542")]


def test_the_question_box_finds_the_annex_sentence_and_names_the_annex(store):
    answer = Chatbot(store).ask("products for personal use included in accompanied baggage Brazil note 50")
    first = answer["lines"][0]
    assert answer["intent"] == "search" and first["document"] == "2026-14542"
    assert ANNEX_QUOTE in first["text"]
    assert first["citation"]["source"].startswith("Federal Register 2026-14542, Notice of Action: Brazil's")
    assert first["citation"]["source"].endswith(", Annex I")


def test_the_program_answer_names_the_annex_of_its_second_quote(store):
    from tariffatlas import answers
    brazil = next(p for p in store.programs if p["id"] == "s301-brazil")
    lines = answers.program_lines(store, brazil)
    annex = [line for line in lines if "in Annex I" in line["text"]]
    assert annex and ANNEX_QUOTE in annex[0]["text"] and annex[0]["citation"]["source"].endswith(", Annex I")


def test_annexes_printed_as_page_images_are_not_searched(store):
    items = Chatbot(store).items
    assert not any(i.get("part") == fedreg.IMAGE_ANNEX for i in items)
    assert any(i.get("part") == "Annex I" and i["document"] == "2026-14542" for i in items)
