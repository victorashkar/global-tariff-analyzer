"""Measures the project and writes benchmarks/results.json and benchmarks/RESULTS.md.

    python benchmarks/run.py

Accuracy figures repeat exactly on the same data. Times depend on the computer.
"""
import datetime
import json
import platform
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

import numpy as np                                               # noqa: E402

from make_synthetic_returns import make                          # noqa: E402
from tariffatlas import analysis, events, question_sets, significance          # noqa: E402
from tariffatlas.chat import Chatbot                             # noqa: E402
from tariffatlas.store import US, WORLD, Store                   # noqa: E402
from tariffatlas.web import mapdata                              # noqa: E402

HERE = Path(__file__).resolve().parent


def timed(function):
    start = time.perf_counter()
    result = function()
    return result, (time.perf_counter() - start) * 1000


def chat_accuracy(bot, questions):
    """An answer is right when one of its lines comes from an expected source, or when it
    refuses a question that should be refused."""
    answered = first = refused = wrong_refusals = 0
    misses, times, uncited = [], [], 0
    should_refuse = [q for q in questions if q["expect"] == ["REFUSE"]]
    should_answer = [q for q in questions if q["expect"] != ["REFUSE"]]
    for item in questions:
        answer, ms = timed(lambda: bot.ask(item["q"]))
        times.append(ms)
        sources = [line["document"] for line in answer["lines"]]
        uncited += sum(not line["citation"]["url"] for line in answer["lines"])
        if item in should_refuse:
            refused += answer["refused"]
            if not answer["refused"]:
                misses.append({"q": item["q"], "expected": "refusal", "got": sources})
            continue
        wrong_refusals += answer["refused"]
        hit = any(s in item["expect"] for s in sources)
        answered += hit
        first += bool(sources) and sources[0] in item["expect"]
        if not hit:
            misses.append({"q": item["q"], "expected": item["expect"], "got": sources})
    return {"questions": len(questions), "answerable": len(should_answer), "answered_from_expected_source": answered,
            "expected_source_first": first, "refused_wrongly": wrong_refusals,
            "unanswerable": len(should_refuse), "refused_rightly": refused, "lines_without_citation": uncited,
            "median_ms": statistics.median(times), "p95_ms": sorted(times)[int(len(times) * 0.95) - 1],
            "passages": len(bot.items), "misses": misses}


def two_country_accuracy(bot, rows):
    """The new set of two-country questions (tests/data/questions_two_countries.csv), each checked by hand: are both
    countries read in the order named, and is every figure of the side-by-side answer the one checked?"""
    read = matched = 0
    misses = []
    for row in rows:
        now = question_sets.two_country_reading(bot, row["question"])
        read += (now["first"], now["second"]) == (row["first"], row["second"])
        same = all(now[k] == row[k] for k in now)
        matched += same
        if not same:
            misses.append({"q": row["question"], "expected": {k: row[k] for k in now if now[k] != row[k]},
                           "got": {k: now[k] for k in now if now[k] != row[k]}})
    return {"questions": len(rows), "both_countries_in_order": read, "every_figure_as_checked": matched,
            "with_a_missing_figure": sum(bool(row["missing"]) for row in rows), "misses": misses}


def event_study_recovery(trials=200, effect=-1.0):
    """SYNTHETIC returns with a known effect: is it found, and is the quiet industry left alone?"""
    estimates, found, false_alarms = [], 0, 0
    for seed in range(trials):
        dates, series, market, indices = make(seed=seed, effect=effect)
        days = ["%s-%s-%s" % (str(dates[i])[:4], str(dates[i])[4:6], str(dates[i])[6:]) for i in indices]
        result = events.study(dates, series, market, days)["industries"]
        estimates.append(result["Hit"]["mean_car"])
        found += abs(result["Hit"]["t"]) > 2.201           # 5% two-sided, 11 degrees of freedom
        false_alarms += abs(result["Quiet"]["t"]) > 2.201
    return {"trials": trials, "events_per_trial": 12, "planted_effect": effect,
            "mean_estimate": statistics.mean(estimates),
            "mean_absolute_error": statistics.mean(abs(e - effect) for e in estimates),
            "detected_share": found / trials, "false_alarm_share": false_alarms / trials}


def power_of_tests(trials=1000, events_per_trial=12, effect=0.8):
    """SYNTHETIC event returns, with and without an effect: how often does each test say "below 5%"?

    "normal" spreads have few extreme events. "heavy" ones (Student t with 2 degrees of
    freedom) have many, as market days around big news do.
    """
    rng = np.random.default_rng(20261201)
    spreads = {"normal": lambda: rng.normal(0, 1, events_per_trial),
               "heavy": lambda: rng.standard_t(2, events_per_trial)}
    out = {}
    for name, draw in spreads.items():
        for label, shift in (("false_alarms", 0.0), ("found", effect)):
            counts = {"t": 0, "rank": 0, "sign": 0}
            for _ in range(trials):
                values = draw() + shift
                t = values.mean() / (values.std(ddof=1) / len(values) ** 0.5)
                counts["t"] += significance.student_p(float(t), len(values) - 1) < 0.05
                counts["rank"] += significance.signed_rank(values.tolist()) < 0.05
                counts["sign"] += significance.sign_test(values.tolist()) < 0.05
            out["%s_%s" % (name, label)] = {test: n / trials for test, n in counts.items()}
    return dict(out, trials=trials, events_per_trial=events_per_trial, effect=effect)


def coverage(store):
    def share(pairs):
        return sum(1 for p in pairs if store.gap(*p) is None)
    places = list(store.countries)
    others = [p for p in places if p != US]
    return {"countries_on_map": len(places), "charges_all_partners": share([(p, WORLD) for p in places]),
            "charges_us_goods": share([(p, US) for p in others]), "us_charges": share([(US, p) for p in others]),
            "country_wide_heading": sum(1 for p in others if store.country_wide(p)),
            "headings": len(store.headings), "headings_with_unread_rate": sum(h["kind"] == "unread" for h in store.headings),
            "documents": len(store.documents), "gaps_without_reason": sum(
                1 for p in others for pair in ((p, WORLD), (p, US), (US, p))
                if (store.table(*pair) is None or not store.table(*pair).has_rates) and not store.gap(*pair))}


def speed(store):
    runnable = [p for p in store.countries if p != US and store.gap(US, p) is None]
    _, ms = timed(lambda: [analysis.analyse(store, p, points=25, retaliation=10) for p in runnable])
    _, load = timed(Store)
    _, build = timed(lambda: Chatbot(store))
    _, maps = timed(lambda: [mapdata.build(store, m) for m in mapdata.METRICS])
    return {"scenarios": len(runnable), "draws_per_side": 4000, "ms_per_scenario": ms / len(runnable),
            "load_data_ms": load, "build_search_index_ms": build, "ms_per_map_measure": maps / len(mapdata.METRICS)}


def markdown(r):
    c, e, d, s, p, t = r["chat"], r["event_study"], r["coverage"], r["speed"], r["power"], r["two_countries"]

    def three(name):
        return " / ".join("%.1f%%" % (100 * p[name][test]) for test in ("t", "rank", "sign"))
    rows = [
        ("Chatbot: answerable questions answered from an expected source", "%d of %d" % (c["answered_from_expected_source"], c["answerable"])),
        ("Chatbot: expected source is the first line", "%d of %d" % (c["expected_source_first"], c["answerable"])),
        ("Chatbot: questions outside the sources that were refused", "%d of %d" % (c["refused_rightly"], c["unanswerable"])),
        ("Chatbot: answer lines without a citation", "%d" % c["lines_without_citation"]),
        ("Chatbot, new set of two-country questions: both countries read in the order named", "%d of %d" % (t["both_countries_in_order"], t["questions"])),
        ("Chatbot, new set of two-country questions: every figure as checked by hand", "%d of %d" % (t["every_figure_as_checked"], t["questions"])),
        ("Chatbot: time per question, median / 95th percentile", "%.1f ms / %.1f ms" % (c["median_ms"], c["p95_ms"])),
        ("Event study on synthetic data: mean estimate of a planted %.1f" % e["planted_effect"], "%.3f" % e["mean_estimate"]),
        ("Event study on synthetic data: planted effect found", "%.1f%% of %d trials" % (100 * e["detected_share"], e["trials"])),
        ("Event study on synthetic data: false alarms (5% expected)", "%.1f%%" % (100 * e["false_alarm_share"])),
        ("Synthetic events, normal spread, t / rank / sign test: effect of %.1f found" % p["effect"], three("normal_found")),
        ("... false alarms (5% expected at most)", three("normal_false_alarms")),
        ("Synthetic events, heavy spread, t / rank / sign test: effect of %.1f found" % p["effect"], three("heavy_found")),
        ("... false alarms, heavy spread", three("heavy_false_alarms")),
        ("Scenario with both sides and 4,000 draws each", "%.1f ms" % s["ms_per_scenario"]),
        ("Map measure for all countries", "%.1f ms" % s["ms_per_map_measure"]),
        ("Load all stored data", "%.0f ms" % s["load_data_ms"]),
        ("Build the search index (%d passages)" % c["passages"], "%.0f ms" % s["build_search_index_ms"]),
        ("Countries and territories with rates charged on all partners", "%d of %d" % (d["charges_all_partners"], d["countries_on_map"])),
        ("... with rates charged on US goods", "%d of %d" % (d["charges_us_goods"], d["countries_on_map"] - 1)),
        ("... with ordinary US rates on them", "%d of %d" % (d["us_charges"], d["countries_on_map"] - 1)),
        ("... under a live country-wide US heading", "%d" % d["country_wide_heading"]),
        ("Missing figures without a stated reason", "%d" % d["gaps_without_reason"]),
        ("HTS chapter 99 headings whose rate text was not read", "%d of %d" % (d["headings_with_unread_rate"], d["headings"]))]
    lines = ["| Measure | Result |", "|---|---|"] + ["| %s | %s |" % row for row in rows]
    return "\n".join(lines) + "\n"


def main():
    store = Store()
    bot = Chatbot(store)
    questions = [{"q": row["question"], "expect": row["expect"].split("|")} for row in question_sets.load(question_sets.RECORDED)]
    results = {"chat": chat_accuracy(bot, questions),
               "two_countries": two_country_accuracy(bot, question_sets.load(question_sets.TWO_COUNTRIES)), "event_study": event_study_recovery(), "power": power_of_tests(),
               "coverage": coverage(store), "speed": speed(store),
               "machine": {"python": platform.python_version(), "system": platform.system(),
                           "processor": platform.machine(), "date": datetime.date.today().isoformat()}}
    (HERE / "results.json").write_text(json.dumps(results, indent=1) + "\n")
    (HERE / "RESULTS.md").write_text("# Benchmark results\n\nWritten by `python benchmarks/run.py` on %s (Python %s, %s %s).\n\n%s"
                                     % (results["machine"]["date"], results["machine"]["python"],
                                        results["machine"]["system"], results["machine"]["processor"], markdown(results)))
    print(markdown(results))
    for miss in results["chat"]["misses"] + results["two_countries"]["misses"]:
        print("MISS", miss)


if __name__ == "__main__":
    main()
