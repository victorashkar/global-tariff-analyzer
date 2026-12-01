import json
import sys

from tariffatlas.paths import ROOT

sys.path.insert(0, str(ROOT))
from benchmarks import run                                  # noqa: E402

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
