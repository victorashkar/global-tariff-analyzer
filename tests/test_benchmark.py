import hashlib
import json

import pytest

from benchmarks import run
from tariffatlas.paths import ROOT

QUESTIONS = json.loads(run.FROZEN.read_text())
TWO = json.loads(run.TWO_COUNTRIES.read_text())


def test_the_frozen_set_is_unchanged_byte_for_byte():
    """The 50 questions of the first run, moved from benchmarks/questions.json on 20 December 2026 (git shows the
    move with no change). Its SHA-256 and size were taken then; any edit, even of a space, fails here."""
    data = run.FROZEN.read_bytes()
    assert len(data) == 3702
    assert hashlib.sha256(data).hexdigest() == "3f16a21ef5db8cd979e3f34e20b9fee9d655f9ac0ef53083890556ed05eb616c"
    assert len(QUESTIONS) == 50


def test_expected_sources_exist(store):
    known = set(store.documents) | {h["htsno"] for h in store.headings} | {p["id"] for p in store.programs}
    for item in QUESTIONS + TWO:
        for source in item.get("expect", []) + [s for side in item.get("sides", []) for s in side["expect"]]:
            assert source in known | {"wits", "hts", "REFUSE"}, item
        for side in item.get("sides", []):
            assert side["iso"] in store.countries and side["side"] in ("us", "theirs"), item


def test_the_two_sets_share_no_question():
    assert not {q["q"] for q in QUESTIONS} & {q["q"] for q in TWO}


def test_two_country_scoring_by_hand():
    def side(iso, kind, *docs):
        return {"iso": iso, "side": kind, "lines": [{"document": d} for d in docs]}

    class Bot:
        def ask(self, q):
            got = {"both": [side("JPN", "us", "h1", "wits"), side("KOR", "us", "h2")],
                   "one": [side("JPN", "us", "h1"), side("KOR", "theirs", "wits")],   # Korea on the wrong side
                   "three": []}[q]
            return {"refused": not got, "sides": got, "lines": []}
    want = [{"iso": "JPN", "side": "us", "expect": ["h1"]}, {"iso": "KOR", "side": "us", "expect": ["h2"]}]
    score = run.two_country_accuracy(Bot(), [{"q": "both", "sides": want}, {"q": "one", "sides": want},
                                             {"q": "three", "expect": ["REFUSE"]}])
    assert (score["both_sides_right"], score["two_country"], score["sides_right"], score["sides"]) == (1, 2, 3, 4)
    assert (score["refused_rightly"], score["three_countries"], score["refused_wrongly"]) == (1, 1, 0)
    assert [m["q"] for m in score["misses"]] == ["one"]


def test_the_frozen_set_scores_what_results_json_records(store):
    """The recorded score of the old questions is the score of today's code: one-country questions are answered as
    before the two-country reading was added (37, 36 and 9, with the same four misses; the code of the commit before
    it scores the same on the same data)."""
    from tariffatlas.chat import Chatbot
    saved = json.loads((ROOT / "benchmarks" / "results.json").read_text())
    now = run.chat_accuracy(Chatbot(store), QUESTIONS)
    for key in ("answered_from_expected_source", "expected_source_first", "refused_rightly", "refused_wrongly",
                "lines_without_citation", "misses"):
        assert now[key] == saved["chat"][key], key
    two = run.two_country_accuracy(Chatbot(store), TWO)
    assert {k: v for k, v in two.items()} == saved["chat_two_countries"]


def test_scoring_by_hand():
    class Bot:
        items = []

        def ask(self, q):
            if q == "right":
                docs = ["a"]
            elif q == "second":
                docs = ["x", "a"]
            else:
                docs = []
            return {"refused": not docs, "lines": [{"document": d, "citation": {"url": "u"}} for d in docs]}
    score = run.chat_accuracy(Bot(), [{"q": "right", "expect": ["a"]}, {"q": "second", "expect": ["a"]},
                                      {"q": "none", "expect": ["a"]}, {"q": "off topic", "expect": ["REFUSE"]}])
    assert (score["answered_from_expected_source"], score["expected_source_first"]) == (2, 1)
    assert (score["refused_wrongly"], score["refused_rightly"], len(score["misses"])) == (1, 1, 1)


def test_results_file_matches_the_code_for_everything_but_time(store):
    saved = json.loads((ROOT / "benchmarks" / "results.json").read_text())
    assert saved["coverage"] == run.coverage(store)


def test_readme_table_is_the_saved_benchmark():
    """No number in the README table may differ from the last benchmark run."""
    saved = json.loads((ROOT / "benchmarks" / "results.json").read_text())
    assert run.markdown(saved) in (ROOT / "README.md").read_text()


def test_readme_event_count_and_largest_t_match_the_stored_study():
    readme = " ".join((ROOT / "README.md").read_text().split())
    study = json.loads((ROOT / "data" / "markets" / "event_study.json").read_text())
    blocks = list(study["directions"].values()) + list(study["pre_event"]["directions"].values())
    ts = [abs(r["t"]) for b in blocks for r in b["industries"].values()]
    assert "around %d signed tariff actions" % len(study["events"]) in readme
    assert "Of %d averages (12 industries, two directions, two windows), the largest t was %.2f" % (len(ts), max(ts)) \
        in readme


def test_the_comparison_of_tests_repeats_and_supports_what_the_docs_say():
    """No test raises too many false alarms. The t test is best on normal spreads, the rank test on heavy ones."""
    power = run.power_of_tests(trials=1000)
    saved = json.loads((ROOT / "benchmarks" / "results.json").read_text())["power"]
    for name in ("normal_found", "normal_false_alarms", "heavy_found", "heavy_false_alarms"):
        assert power[name] == pytest.approx(saved[name], abs=0.003)     # the random draws use each platform's math library
    for spread in ("normal", "heavy"):
        assert max(power[spread + "_false_alarms"].values()) < 0.07
    assert power["normal_found"]["t"] >= power["normal_found"]["rank"] > power["normal_found"]["sign"]
    assert power["heavy_found"]["rank"] > power["heavy_found"]["t"]
