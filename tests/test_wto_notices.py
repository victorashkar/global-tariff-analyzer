"""The WTO notices of proposed suspension of concessions against US goods (tariffatlas/sources/wto.py), on the texts
stored in data/wto/notices.jsonl as pypdf read them from docs.wto.org."""
import csv
import json
import re
from collections import Counter

import pytest

from tariffatlas import wto_refresh
from tariffatlas.paths import DATA, ROOT
from tariffatlas.sources import wto

STORED = [json.loads(line) for line in (DATA / "wto" / "notices.jsonl").read_text(encoding="utf-8").splitlines()]
BY_SYMBOL = {r["symbol"]: r for r in STORED}
AGAINST = [r for r in STORED if r["against_us"]]


def read_csv(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def test_every_notice_of_the_list_is_stored_whole_with_its_symbol_in_its_head():
    assert [r["symbol"] for r in STORED] == list(wto.SYMBOLS)
    for r in STORED:
        assert r["symbols"][0] == r["symbol"], r["symbol"]
        assert r["text"].lstrip().startswith(r["symbol"])
        assert r["url"] == wto.page(r["symbol"])


@pytest.mark.parametrize("record", AGAINST, ids=lambda r: r["symbol"])
def test_each_status_quote_is_the_notices_own_sentence_word_for_word(record):
    """The status and the sentences quoted with it are found, word for word, in the stored text of the notice (white
    space as one space, the only change from pypdf's lines). Every notice stored so far is a proposal."""
    text = wto.flat(record["text"])
    assert record["status_quote"] in text
    assert record["form_quote"] in text and record["measure_quote"] in text
    assert record["status"] == "proposed"
    assert re.search(r"reserves (?:the|its) rights?|before the suspension of concessions is actually applied",
                     record["status_quote"])


def test_the_status_quotes_as_stored():
    """Three of the quotes in full: the EU's first list, India's steel and aluminium and Japan's notice."""
    assert BY_SYMBOL["G/L/1237/Suppl.2"]["status_quote"] == (
        "Without prejudice to the effective exercise of its right to suspend substantially equivalent obligations "
        "referred to in Article 8.2, the European Union hereby reserves its right to apply the proposed suspension "
        "from 16 May 2025, accounting for the expirati on of 30 days after this notification is received by the "
        "Council for Trade in Goods.")
    assert BY_SYMBOL["G/L/1571"]["status_quote"] == (
        "Without prejudice to the effective exercise of its right to suspend substantially equivalent obligations "
        "referred to in Article 8.2, AoS, India reserves its right to suspend concessions or other obligations after "
        "the expiration of thirty days from the date of this notification.")
    assert BY_SYMBOL["G/L/1572"]["status_quote"] == (
        "Details of the said suspension of concessions based on an equivalent increase in duties based on the most "
        "recent export data, including the proposed date from which it will come into effect, will be provided to "
        "the Council for Trade in Goods before the suspension of concessions is actually applied.")


def test_eighteen_notices_answer_the_united_states_and_five_do_not():
    """Of the 23 Article 12.5 notices circulated from January 2025, 18 propose a suspension against the US: 10 from
    the United Kingdom, 4 from India (one an addendum), 3 from the EU and 1 from Japan. The other five answer Türkiye
    (GBR/5), Canada (GBR/8, GBR/11) and the EU (BRA/6), or report consultations with the EU (IND/4)."""
    assert Counter(r["member"] for r in AGAINST) == {"the United Kingdom": 10, "India": 4, "the European Union": 3,
                                                     "Japan": 1}
    others = {r["symbol"]: r for r in STORED if not r["against_us"]}
    assert set(others) == {"G/L/1565", "G/L/1583", "G/L/1586", "G/L/1623", "G/L/1624"}
    assert "dialogue with Türkiye" in wto.flat(others["G/L/1583"]["text"])
    assert "dialogue with Canada" in wto.flat(others["G/L/1586"]["text"])
    assert "dialogue with the European Union" in wto.flat(others["G/L/1623"]["text"])
    assert "RESULTS OF THE CONSULTATIONS" in others["G/L/1565"]["text"]
    assert all(r["circulated"] >= "2025-01-01" for r in STORED)


def test_only_three_eu_notices_list_products_and_two_of_them_name_a_rate():
    """G/L/1237/Suppl.1 (108 CN lines, steel and aluminium) and Suppl.2 (1,221 lines) at 25% each, printed on every
    row; G/L/1574 lists 4,931 CN codes "from among" which the EU may choose, at no stated rate."""
    lines = read_csv(DATA / "wto" / "notice_lines.csv")
    counts = Counter(r["symbol"] for r in lines)
    assert counts == {"G/L/1237/Suppl.1": 108, "G/L/1237/Suppl.2": 1221, "G/L/1574": 4931}
    assert {r["extra_rate"] for r in lines if r["symbol"] != "G/L/1574"} == {"25.0"}
    assert {r["extra_rate"] for r in lines if r["symbol"] == "G/L/1574"} == {""}
    assert BY_SYMBOL["G/L/1237/Suppl.1"]["rate"] == 25.0 and BY_SYMBOL["G/L/1574"]["rate"] is None
    assert "an additional ad valorem import duty of 25% on selected products originating in the United States" in \
        BY_SYMBOL["G/L/1237/Suppl.2"]["form_quote"]
    assert Counter(r["annex"] for r in lines if r["symbol"] == "G/L/1237/Suppl.2") == {"I": 1216, "II": 5}


def test_every_product_line_is_printed_in_its_notice():
    """Each code as printed (Suppl.2 prints "0105 11 11", the others eight digits) opens a line of its notice's text,
    or stands in a line of codes (G/L/1574's grid), and its 6-digit code is its first six digits."""
    for symbol in ("G/L/1237/Suppl.1", "G/L/1237/Suppl.2", "G/L/1574"):
        printed = {raw.strip() for raw in BY_SYMBOL[symbol]["text"].splitlines()}
        starts = {line[:10] for line in printed} | {line[:8] for line in printed}
        grid = {code for line in printed if re.fullmatch(r"(\d{8}\s+)*\d{8}", line) for code in line.split()}
        for item in BY_SYMBOL[symbol]["lines"]:
            assert item["line"] in starts or item["line"] in grid, (symbol, item)
            assert item["code"] == item["line"].replace(" ", "") and item["hs6"] == item["code"][:6]


def test_a_row_broken_over_lines_takes_the_rate_that_closes_it_and_a_percentage_in_its_text_does_not_count():
    text = ("Annex I \nProducts are determined by CN codes only \n2025 CN \ncode2 Product description Additional duty \n"
            "0207 11 30 \nfresh or chilled fowls, known \nas \"70% chickens\"  \n25% \n"
            "0402 21 18 milk of a fat content by weight of > 27%  25% \n"
            "0402 21 19 \ncream of a fat content by weight of > 30% \n10% \nAnnex II \n"
            "The substantially equivalent obligations were calculated as follows: \n7307211000 flanges 3.59 million \n")
    assert [(i["code"], i["rate"]) for i in wto.product_lines(text)] == [
        ("02071130", 25.0), ("04022118", 25.0), ("04022119", 10.0)]


def test_reading_the_stored_text_again_gives_the_stored_record():
    for r in STORED:
        again = wto.read(r["symbol"], r["text"], r["retrieved"])
        assert again == r, r["symbol"]


@pytest.mark.parametrize("sentence, status", [
    ("The European Union hereby withdraws its notification G/L/1574.", "withdrawn"),
    ("The European Union has suspended the application of the measures until 7 February 2026.", "suspended"),
    ("The United Kingdom applies the suspension from 1 July 2026.", "in force"),
    ("India reserves its right to suspend concessions or other obligations after the expiration of thirty days.",
     "proposed"),
])
def test_the_status_rules_on_hand_made_sentences(sentence, status):
    """No stored notice is yet in force, suspended or withdrawn; these hand-made section 3 texts (not WTO text) show
    that a later notice saying so would be read as such."""
    text = ("2. Specify the measure ... referred to in Article 8.2. The United States imposed duties. "
            "3. Describe the proposed suspension of concessions and other obligations referred to in Article 8.2 and "
            "the proposed date from which it will come into effect. " + sentence)
    assert wto.status(text) == (status, sentence)


def test_file_names_of_symbols_on_docs_wto_org():
    assert wto.file_name("G/L/1571") == "1571"
    assert wto.file_name("G/L/1571/Add.1") == "1571A1"
    assert wto.file_name("G/L/1237/Suppl.2") == "1237S2"
    assert wto.url("G/L/1237/Suppl.2") == ("https://docs.wto.org/dol2fe/Pages/SS/directdoc2.aspx?"
                                           "filename=q%3a%2fG%2fL%2f1237S2.pdf&Open=True")
    with pytest.raises(ValueError):
        wto.file_name("G/SG/N/12/EU/3")


def test_the_search_page_gives_new_symbols_from_2025_only():
    """A hand-made slice in the layout of the WTO's search results (tags as on the page, symbols invented)."""
    html = ("<td>G/L/1999 ; G/SG/N/12/GBR/99</td><td>Council for Trade in Goods - proposed suspension</td>"
            "<span>Access: Unrestricted | 02/12/2026 | more</span>"
            "<td>G/L/1998 ; G/SG/N/12/EU/9</td><td>Council for Trade in Goods</td>"
            "<span>Access: Unrestricted | 03/05/2024 | more</span>"
            "<td>G/L/1570 ; G/SG/N/12/GBR/1</td><td>Council for Trade in Goods</td>"
            "<span>Access: Unrestricted | 09/05/2025 | more</span>")
    assert wto.new_symbols([html]) == ["G/L/1999"]


def test_the_members_are_the_seed_of_the_dbt_project():
    seed = read_csv(ROOT / "warehouse" / "seeds" / "notifying_members.csv")
    assert sorted((r["member"], r["iso3"]) for r in seed) == sorted(
        (member, iso3) for member, places in wto.MEMBERS.items() for iso3 in places)
    assert len(wto.MEMBERS["the European Union"]) == 27


def test_the_refresh_step_writes_the_stored_files_again_from_the_stored_texts(tmp_path):
    """wto_refresh.notices with the stored texts in place of docs.wto.org writes the three files as stored."""
    texts = {r["symbol"]: r["text"] for r in STORED}
    records, missing = wto_refresh.notices(tmp_path, STORED[0]["retrieved"], fetch_text=texts.__getitem__,
                                           log=lambda *a: None)
    assert missing == []
    for name in ("notices.jsonl", "notices.csv", "notice_lines.csv"):
        assert (tmp_path / "wto" / name).read_bytes() == (DATA / "wto" / name).read_bytes(), name


def test_a_notice_that_cannot_be_read_keeps_its_stored_record(tmp_path):
    from tariffatlas.sources import http
    (tmp_path / "wto").mkdir()
    (tmp_path / "wto" / "notices.jsonl").write_text((DATA / "wto" / "notices.jsonl").read_text(encoding="utf-8"),
                                                    encoding="utf-8")
    texts = {r["symbol"]: r["text"] for r in STORED}

    def fetch(symbol):
        if symbol == "G/L/1574":
            raise http.FetchError("docs.wto.org did not answer")
        return texts[symbol]
    records, missing = wto_refresh.notices(tmp_path, STORED[0]["retrieved"], fetch_text=fetch, log=lambda *a: None)
    assert missing == ["G/L/1574"]
    assert (tmp_path / "wto" / "notice_lines.csv").read_bytes() == (DATA / "wto" / "notice_lines.csv").read_bytes()
