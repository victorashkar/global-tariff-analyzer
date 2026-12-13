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


NOTICE = "\n".join(["Sec. 1. Duties apply.", "Jane Doe, General Counsel.", "Annex I", "A. Heading 9903.05.01 is added.",
                    "Annex III, paragraph (d), defines a vessel.", "Annex V.A: Tariffs on Cranes", "[GRAPHIC] [TIFF OMITTED] TN1",
                    "[FR Doc. 2026-1 Filed 7-1-26; 8:45 am]"])


def test_a_notice_is_cut_at_its_annex_headings_only():
    parts = fedreg.split_parts(NOTICE)
    assert [(p["part"], p["heading"], p["page_images"]) for p in parts] == [
        ("body", "", 0), ("Annex I", "Annex I", 0), ("Annex V.A", "Annex V.A: Tariffs on Cranes", 1)]
    # A sentence about an annex ("Annex III, paragraph (d), ...") stays inside the part it is printed in.
    assert NOTICE[parts[1]["char_start"]:parts[1]["char_end"]] == (
        "Annex I\nA. Heading 9903.05.01 is added.\nAnnex III, paragraph (d), defines a vessel.\n")


def test_the_parts_cover_the_text_end_to_end():
    parts = fedreg.split_parts(NOTICE)
    assert parts[0]["char_start"] == 0 and parts[-1]["char_end"] == len(NOTICE)
    assert all(a["char_end"] == b["char_start"] for a, b in zip(parts, parts[1:]))
    assert "".join(NOTICE[p["char_start"]:p["char_end"]] for p in parts) == NOTICE
    assert fedreg.part_of(parts, NOTICE.index("9903.05.01"))["part"] == "Annex I"


def test_a_proclamations_page_images_after_its_signature_are_its_annex():
    text = "\n".join(["(1) Annex I lists the articles.", "(Presidential Sig.)", "Billing code 3395-F4-P",
                     "[GRAPHIC] [TIFF OMITTED] TD1", "[GRAPHIC] [TIFF OMITTED] TD2", "[FR Doc. 2026-2 Filed 4-8-26]"])
    parts = fedreg.split_parts(text, presidential=True)
    assert [(p["part"], p["page_images"]) for p in parts] == [("body", 0), (fedreg.IMAGE_ANNEX, 2)]
    assert text[parts[1]["char_start"]:].startswith("[GRAPHIC]")
    # A notice's images are not taken for an annex: they stay in the part they are printed in.
    assert [p["part"] for p in fedreg.split_parts(text)] == ["body"]


def test_a_document_without_annexes_is_one_part():
    assert fedreg.split_parts("Sec. 1. Duties apply.") == [
        {"part": "body", "heading": "", "char_start": 0, "char_end": 21, "page_images": 0}]


def test_only_texts_cut_by_an_earlier_collection_are_read_again(monkeypatch):
    stored = [{"document_number": "1", "raw_text_url": "u1", "text": "Sec. 1.", "text_truncated": True},
              {"document_number": "2", "raw_text_url": "u2", "text": "Whole.", "text_truncated": False}]
    asked = []
    monkeypatch.setattr(fedreg.http, "get_text", lambda url, **kw: asked.append(url) or "<pre>Sec. 1.\n\nSec. 2.</pre>")
    documents, failures = fedreg.complete_texts(stored, log=lambda *a: None)
    assert asked == ["u1"] and failures == []
    assert [(d["text"], d["text_chars"], "text_truncated" in d) for d in documents] == [
        ("Sec. 1.\nSec. 2.", 15, False), ("Whole.", 6, False)]
