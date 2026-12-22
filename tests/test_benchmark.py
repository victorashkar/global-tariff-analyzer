import json

import pytest

from benchmarks import run
from tariffatlas.paths import ROOT

QUESTIONS = json.loads((ROOT / "benchmarks" / "questions.json").read_text())


def test_expected_sources_exist(store):
    known = set(store.documents) | {h["htsno"] for h in store.headings} | {p["id"] for p in store.programs}
    for item in QUESTIONS:
        for source in item["expect"]:
            assert source in known | {"wits", "REFUSE"}, item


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


def test_the_frozen_question_set_scores_as_recorded(store):
    """The first question set keeps its questions and its score: a change to the question box may add questions
    to benchmarks/questions.json, but must not move a figure of the frozen set without anyone seeing it."""
    from tariffatlas.chat import Chatbot
    frozen = json.loads(run.FROZEN.read_text())
    assert len(frozen["questions"]) == frozen["recorded"]["questions"] == 50
    assert all(item in QUESTIONS for item in frozen["questions"])        # the new set starts from the old one
    result = run.frozen_score(Chatbot(store))
    assert result["now"] == result["recorded"]
    assert (result["recorded"]["answered_from_expected_source"], result["recorded"]["answerable"]) == (37, 39)
