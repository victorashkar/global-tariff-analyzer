"""Partner measures against US goods as enacted (issue 186): the reader of the EU's implementing regulations on a
stored excerpt of one of them, the stored files against the acts' own text, the rule that says whether a line is
notified only, enacted and pending, or in force on a day, held to the dbt mart, and what the country page and the
question box answer.

The excerpt tests/data/enacted/eu_2025_1564_excerpt.xhtml is Commission Implementing Regulation (EU) 2025/1564 as the
Publications Office serves it, with the recitals and most annexes cut out and nothing else changed.
"""
import csv
import datetime
import json
import re
from pathlib import Path

import pytest

from tariffatlas import enacted
from tariffatlas.paths import DATA, ROOT
from tariffatlas.sources import eu_acts

EXCERPT = Path(__file__).parent / "data" / "enacted" / "eu_2025_1564_excerpt.xhtml"
STORED = DATA / "enacted"
DAY = datetime.date

ENACTED_NEW_LINES = ROOT / "warehouse" / "seeds" / "enacted_lines_new.csv"   # the seed scripts/refresh.py writes


def read(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


@pytest.fixture(scope="module")
def excerpt():
    return EXCERPT.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def measures():
    return enacted.Enacted(DATA, json.loads((DATA / "manifest.json").read_text()))


@pytest.fixture(scope="module")
def texts():
    return {r["act"]: r["text"] for r in map(json.loads, (STORED / enacted.TEXTS).read_text().splitlines())}


# 1. The reader, on the stored excerpt of 2025/1564.

def test_three_lines_of_the_excerpt_checked_by_hand(excerpt):
    """Read by eye from the excerpt (the Official Journal's tables and Article 2(1)):
    - Annex V prints "1201 90 00 | 25 %" (soya beans), and point (e) gives Annex V "25% ... from 1 December 2025";
    - Annex IX prints "0304 94 10 | 14.2 %" (frozen Alaska pollock fillets), point (i) gives Annex IX "0%, 7.5%,
      10 %, 14.2%, 15% or 30 % ... from 7 September 2025";
    - Annex XI prints TARIC code "8802 40 00 31" at "30 %" (aeroplanes over 15,000 kg), point (k) "30% ... from
      7 September 2025"; its CN code is the first eight digits, 8802 40 00."""
    text = eu_acts.flat(excerpt)
    dates = eu_acts.annex_dates(text)
    lines = {(annex, taric or code): (code, rate) for annex, code, taric, _, rate in eu_acts.annex_lines(excerpt)}
    assert lines[("V", "12019000")] == ("12019000", 25.0) and dates["V"][0] == DAY(2025, 12, 1)
    assert lines[("IX", "03049410")] == ("03049410", 14.2) and dates["IX"][0] == DAY(2025, 9, 7)
    assert lines[("XI", "8802400031")] == ("88024000", 30.0) and dates["XI"][0] == DAY(2025, 9, 7)
    assert dates["IX"][1] == [0.0, 7.5, 10.0, 14.2, 15.0, 30.0]
    assert dates["V"][2] == ("an additional ad valorem duty of a rate of 25% on imports of products listed in "
                             "Annex V, as specified therein, from 1 December 2025")


def test_the_excerpt_dates_the_act_and_leaves_the_export_ban_out(excerpt):
    """Published in the Official Journal of 24.7.2025, in force the day after (Article 5); Annex XIV is a list of
    codes whose export is banned (Article 3), not a duty, so it gives no line; Annexes XII and XIII apply from
    7 February 2026."""
    text = eu_acts.flat(excerpt)
    assert eu_acts.published(text, "2025/1564") == DAY(2025, 7, 24)
    assert eu_acts.in_force_from(text, "2025/1564") == DAY(2025, 7, 25)
    assert eu_acts.adopted(text, "2025/1564") == DAY(2025, 7, 24)
    dates = eu_acts.annex_dates(text)
    assert sorted(dates, key=eu_acts.roman) == ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI",
                                                "XII", "XIII"]
    assert dates["XII"][0] == dates["XIII"][0] == DAY(2026, 2, 7)
    assert "XIV" not in {line[0] for line in eu_acts.annex_lines(excerpt)}
    assert len(eu_acts.annex_lines(excerpt)) == 5 + 4 + 4


def test_a_date_that_does_not_read_is_refused():
    with pytest.raises(ValueError, match="not a date"):
        eu_acts.day("7 Augst 2025")
    assert eu_acts.day("1 December 2025") == DAY(2025, 12, 1)


# 2. The stored files, against the acts' own text.

def test_the_stored_lines_hold_the_three_hand_checked_rows():
    lines = {(r["act"], r["annex"], r["taric"] or r["code"]): r for r in read(STORED / enacted.LINES)}
    annexes = {(r["act"], r["annex"]): r for r in read(STORED / enacted.ANNEXES)}
    assert lines[("2025/1564", "V", "12019000")]["extra_rate"] == "25"
    assert lines[("2025/1564", "IX", "03049410")]["extra_rate"] == "14.2"
    assert lines[("2025/1564", "XI", "8802400031")]["code"] == "88024000"
    assert annexes[("2025/1564", "V")]["applies_from"] == "2025-12-01"
    assert annexes[("2025/1564", "IX")]["applies_from"] == annexes[("2025/1564", "XI")]["applies_from"] == "2025-09-07"


def test_every_stored_line_is_printed_in_its_act(texts):
    """Each line's code and duty, as the stored text of its act prints them one after the other."""
    found = 0
    for r in read(STORED / enacted.LINES):
        code = r["taric"] or r["code"]
        printed = " ".join([code[:4], code[4:6], code[6:8]] + ([code[8:]] if len(code) == 10 else []))
        assert re.search(r"%s (\( \d \) )?%s" % (re.escape(printed), re.escape(r["printed"])), texts[r["act"]]), r
        found += 1
    assert found == 8138
    counts = {}
    for r in read(STORED / enacted.LINES):
        counts[r["act"]] = counts.get(r["act"], 0) + 1
    assert counts == {"2025/778": 1677, "2025/1564": 6461}


def test_every_quote_is_in_the_stored_text_and_says_the_date_stored(texts):
    for a in read(STORED / enacted.ANNEXES):
        assert a["quote"] in texts[a["act"]]
        assert eu_acts.day(re.search(r"from (\d{1,2} \w+ \d{4})$", a["quote"]).group(1)).isoformat() == \
            a["applies_from"]
    for s in read(STORED / enacted.SUSPENSIONS):
        assert s["quote"] in texts[s["act"]] and s["until_quote"] in texts[s["until_act"]]
    for a in read(STORED / enacted.ACTS):
        assert eu_acts.ENTRY_INTO_FORCE in texts[a["act"]]
        if a["repeal_quote"]:
            assert a["repeal_quote"] in texts[a["repealed_by"]]


def test_the_suspensions_follow_one_another_without_a_gap():
    """2025/778: suspended from the day it entered into force (15 April 2025) to 14 July, then to 6 August 2025, and
    repealed from 25 July. 2025/1564: suspended from 6 August 2025, the day before its first duties were to apply,
    for six months, then 7 February to 6 August 2026, then from 7 August 2026 with no end named."""
    rows = [(s["act"], s["suspends"], s["suspended_from"], s["suspended_until"])
            for s in read(STORED / enacted.SUSPENSIONS)]
    assert rows == [("2025/786", "2025/778", "2025-04-15", "2025-07-14"),
                    ("2025/1446", "2025/778", "2025-07-15", "2025-08-06"),
                    ("2025/1727", "2025/1564", "2025-08-06", "2026-02-06"),
                    ("2026/295", "2025/1564", "2026-02-07", "2026-08-06"),
                    ("2026/1893", "2025/1564", "2026-08-07", "")]
    acts = {a["act"]: a for a in read(STORED / enacted.ACTS)}
    assert (acts["2025/778"]["in_force_from"], acts["2025/778"]["repealed_from"]) == ("2025-04-15", "2025-07-25")
    assert acts["2025/1564"]["in_force_from"] == "2025-07-25"


def test_the_rates_printed_that_article_2_does_not_name():
    """Two places where the annex and the article differ, as printed: Annex II of 2025/1564 prints playing cards
    (9504 40 00) at "4 %", where Article 2(1)(b) and recital 23 name 4.4%; Annex VI prints three computer lines at
    "0 %", where point (f) names only 25% or 30%. The file keeps what the annex prints."""
    annexes = {(a["act"], a["annex"]): {float(x) for x in a["rates_named"].split()}
               for a in read(STORED / enacted.ANNEXES)}
    odd = sorted((r["act"], r["annex"], r["code"], r["printed"]) for r in read(STORED / enacted.LINES)
                 if float(r["extra_rate"]) not in annexes[(r["act"], r["annex"])])
    assert odd == [("2025/1564", "II", "95044000", "4 %"), ("2025/1564", "VI", "84716060", "0 %"),
                   ("2025/1564", "VI", "84716070", "0 %"), ("2025/1564", "VI", "84719000", "0 %")]


def test_the_seed_of_new_lines_is_what_the_stored_files_give():
    assert read(ENACTED_NEW_LINES) == enacted.new_lines(read(STORED / enacted.LINES),
                                                        read(DATA / "wto" / "notice_lines.csv"))
    by_annex = {}
    for r in read(ENACTED_NEW_LINES):
        by_annex[(r["act"], r["annex"])] = by_annex.get((r["act"], r["annex"]), 0) + 1
    # The 2018 and 2020 lists (notified before the stored notices) and four live-horse lines of Annex IX that
    # G/L/1574's list, which starts at 0102 21 10, does not print.
    assert by_annex == {("2025/778", "I"): 350, ("2025/1564", "I"): 350, ("2025/1564", "II"): 3,
                        ("2025/1564", "IX"): 4}
    assert sorted(r["code"] for r in read(ENACTED_NEW_LINES) if r["annex"] == "IX") == [
        "01012910", "01012990", "01013000", "01019000"]


def test_a_line_on_no_notice_in_an_annex_with_no_reason_stops_the_refresh():
    line = {"member": eu_acts.MEMBER, "act": "2025/1564", "annex": "VIII", "code": "99999999"}
    with pytest.raises(ValueError, match="no reason"):
        enacted.new_lines([line], [])


def test_the_refresh_writes_the_files_from_what_it_fetches(tmp_path, excerpt):
    """With every act answered from stored text, the refresh reads them all; 2025/1564 from the excerpt, whose missing
    annexes stop it, so the reader does not write a partial list."""
    markups = {}
    for spec in eu_acts.ACTS:
        markups[spec["celex"]] = excerpt
    with pytest.raises(ValueError):
        enacted.refresh(tmp_path, fetch=lambda celex: markups[celex], log=lambda *_: None)
    assert not (tmp_path / "enacted" / enacted.LINES).exists()


# 3. The rule: notified only, enacted and pending, in force.

def test_soya_beans_worked_by_hand_through_every_act(measures):
    """1201 90 00 (soya beans), notified at 25% in G/L/1237/Suppl.2, circulated 16 April 2025:
    - 15 April 2025: 2025/778 is law (Annex IV, 25% from 1 December 2025) and 2025/786 suspends it; no notice yet;
    - 16 April: the same, and now notified;
    - 25 July: 2025/778 repealed; 2025/1564 Annex V (25% from 1 December 2025) is law and not suspended yet: pending
      until its date;
    - 1 December 2025, the date it was to apply: suspended by 2025/1727;
    - 19 December 2026: suspended by 2026/1893."""
    def brief(day):
        a = measures.code_status("12019000", day)
        return (a["status"], a["act"], a["annexes"], a["enacted_rate"], a["reason"], a["notices"], a["notified_rate"])
    assert brief(DAY(2025, 4, 15)) == ("enacted, pending", "2025/778", ["IV"], 25.0, "suspended by 2025/786", [], None)
    assert brief(DAY(2025, 4, 16))[5:] == (["G/L/1237/Suppl.2"], 25.0)
    assert brief(DAY(2025, 7, 25)) == ("enacted, pending", "2025/1564", ["V"], 25.0, "applies from 2025-12-01",
                                       ["G/L/1237/Suppl.2"], 25.0)
    assert brief(DAY(2025, 12, 1))[4] == "suspended by 2025/1727"
    assert brief(DAY(2026, 12, 19))[4] == "suspended by 2026/1893"
    assert measures.code_status("12019000", DAY(2025, 4, 14)) is None


def test_two_annexes_add_up_and_two_taric_lines_count_once(measures):
    """Playing cards are in Annex I (10%) and Annex II (4%) of 2025/1564: 14%. Aeroplanes of 8802 40 00 are printed
    as two TARIC lines at 30% each: 30%."""
    cards = measures.code_status("95044000", DAY(2026, 1, 1))
    assert (cards["annexes"], cards["enacted_rate"]) == (["I", "II"], 14.0)
    assert measures.code_status("88024000", DAY(2026, 1, 1))["enacted_rate"] == 30.0


def test_copper_ore_was_enacted_at_zero_where_it_was_notified_at_25(measures):
    ore = measures.code_status("26030000", DAY(2026, 12, 19))
    assert (ore["enacted_rate"], ore["notified_rate"], ore["notices"]) == (0.0, 25.0, ["G/L/1237/Suppl.1"])
    assert enacted.label(ore) == "Enacted rate"


def test_the_counts_on_the_day_the_acts_were_read(measures):
    """On 19 December 2026 no line is in force: 6,458 codes are enacted and suspended, 158 of G/L/1574 were never
    enacted, and 89 are enacted below the rate notified (88 lines of Annex IV and copper ore at 0%, where the
    supplements of G/L/1237 notified 25%)."""
    assert measures.summary(DAY(2026, 12, 19)) == {"enacted, pending": 6458, "notified only": 158}
    assert measures.below_notified(DAY(2026, 12, 19)) == 89
    # Never in force on any day of the periods recorded: the duties were suspended before each date came.
    days = {DAY.fromisoformat(r["period_from"]) for r in read(DATA / "powerbi" / "tableau_partner_measure_lines.csv")}
    assert all("in force" not in measures.summary(day) for day in sorted(days)[:40])


def test_the_dbt_mart_gives_the_apps_answer_on_the_first_and_last_day_of_every_period(measures):
    rows = read(DATA / "powerbi" / "tableau_partner_measure_lines.csv")
    assert len(rows) == 35446
    for r in rows:
        days = [DAY.fromisoformat(r["period_from"])] + ([DAY.fromisoformat(r["period_until"])]
                                                        if r["period_until"] else [])
        for day in days:
            a = measures.code_status(r["code"], day, r["member"])
            assert (a["status"], a["act"] or "", " ".join(a["annexes"]), a["reason"],
                    " ".join(a["notices"])) == (r["status"], r["act"], r["annexes"], r["reason"], r["notices"]), r
            assert a["enacted_rate"] == (float(r["enacted_rate"]) if r["enacted_rate"] else None), r
            assert a["notified_rate"] == (float(r["notified_rate"]) if r["notified_rate"] else None), r
            assert (a["applies_from"].isoformat() if a["applies_from"] else "") == r["applies_from"], r


def test_the_history_holds_the_status_on_the_day_the_acts_were_read(measures):
    history = read(DATA / "history" / "partner_measure_lines.csv")
    as_of = measures.as_of
    assert {r["valid_from"] for r in history} == {as_of.isoformat()} and as_of == DAY(2026, 12, 19)
    for r in history:
        assert measures.code_status(r["code"], as_of)["status"] == r["status"]


# 4. The country page and the question box.

def test_the_country_page_answers_with_the_enacted_rate_and_says_so(client):
    html = client.get("/country/DEU?measure_code=1201+90+00&measures_on=2026-12-19").get_data(as_text=True)
    answer = re.search(r'<p id="measure-answer">(.*?)</p>', html, re.S).group(1)
    assert '<strong class="tag measure-label">Enacted rate</strong>' in answer
    assert ("CN 1201 90 00, 25% under Implementing Regulation (EU) 2025/1564, Annex V, from 2025-12-01; on 2026-12-19 "
            "pending (suspended by 2026/1893); notified at 25% in G/L/1237/Suppl.2.") in answer
    counts = re.search(r'<table id="enacted-counts">(.*?)</table>', html, re.S).group(1)
    assert "<td>in force</td><td>0</td>" in counts and "<td>enacted, pending</td><td>6458</td>" in counts


def test_the_country_page_answers_with_the_notified_rate_where_nothing_is_enacted(client, measures):
    never = sorted(code for code in measures.notified if code not in measures.lines)[0]
    html = client.get("/country/FRA?measure_code=%s" % never).get_data(as_text=True)
    assert '<strong class="tag measure-label">Notified rate</strong>' in html
    assert "in G/L/1574; no enacted line on 2026-12-19." in html


def test_the_country_page_says_when_nothing_is_enacted_and_reads_bad_input(client):
    assert "No enacted list is stored for the United Kingdom" in client.get("/country/GBR").get_data(as_text=True)
    for iso3 in ("BRA", "MEX"):
        assert 'id="enacted"' not in client.get("/country/%s" % iso3).get_data(as_text=True)
    assert "Enter a CN code of 8 digits" in client.get("/country/DEU?measure_code=12").get_data(as_text=True)
    assert "Enter the date as YYYY-MM-DD" in client.get("/country/DEU?measures_on=soon").get_data(as_text=True)


@pytest.mark.parametrize("question, label, stage", [
    ("What duty does Germany charge on US goods under 1201 90 00?", "Enacted rate", "enacted, pending"),
    ("EU duty on 0304.94.10 on 2025-08-01", "Enacted rate", "enacted, pending"),
])
def test_the_question_box_answers_with_the_enacted_rate_and_its_date(client, question, label, stage):
    html = client.get("/ask", query_string={"q": question}).get_data(as_text=True)
    first = re.search(r"<ol><li><p>(.*?)</p>", html, re.S).group(1)
    assert first.startswith(label + ": CN ") and '<span class="tag">%s</span>' % stage in first
    assert "Implementing Regulation (EU) 2025/1564" in first


def test_the_question_box_gives_the_date_an_annex_applies_from_before_it_comes(client):
    html = client.get("/ask", query_string={"q": "EU duty on 0304.94.10 on 2025-08-01"}).get_data(as_text=True)
    assert ("CN 0304 94 10, 14.2% under Implementing Regulation (EU) 2025/1564, Annex IX, from 2025-09-07; on "
            "2025-08-01 pending (applies from 2025-09-07); notified in G/L/1574, which names no rate.") in html


def test_the_question_box_says_when_a_code_is_on_no_list(client):
    html = client.get("/ask", query_string={"q": "EU tariff on 0101 21 00"}).get_data(as_text=True)
    assert "CN 0101 21 00: neither notified to the WTO nor enacted by the European Union against US goods" in html
