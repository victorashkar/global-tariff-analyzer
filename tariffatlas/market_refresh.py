"""The event study of US industries and its placebo study, step by step, for the 12- and the 49-industry sets.

    fetch          the Kenneth French files (the factors and both industry sets) into the answer cache
    run_events     data/markets/event_study.json (12 industries) and event_study_49.json from the cached returns;
                   each stops if the SQL query and numpy count shared days differently
    run_design     one placebo design (any day, matched to the market move, matched to each industry's own
                   volatility) for both windows of both sets, or one side of the fourth (the real set of pre-event
                   windows shifted together by one offset, back before the actions or on after them), or the fifth
                   (each group of pre-event windows that share days moved on by its own offset) for the pre-event
                   window of both sets, kept in the cache as a part
    check          shared days of every stored window of both sets counted again by sql/shared_event_days.sql and
                   by numpy; only when they agree are placebo.json and placebo_49.json written from the parts

airflow/dags/refresh_markets.py runs them as tasks (the six design tasks in parallel); `python scripts/refresh.py
events placebo` runs the same steps in order without Airflow. The steps know nothing of a scheduler: they take
the data folder and the cache folder, and write only there.

The 49 industries split the 12: steel, fabricated products and machinery are three industries instead of a part of
"Manufacturing", so a duty on steel is not averaged with goods it does not touch. The price is four times as many
averages, and the corrections for testing many (Holm, Benjamini-Hochberg) are run over all averages of the set
chosen, so each must clear a stricter line (market_tests.tabulate).
"""
import datetime
import json
from pathlib import Path

from . import events, placebo
from .sources import french, http

SIZES = tuple(french.SETS)
# The placebo designs, run apart (the Airflow DAG runs them as parallel tasks). The last three, the shifted set of
# windows moved back and moved on and the groups of windows moved on apart, are run on the pre-event window only.
DESIGNS = placebo.PRE_EVENT_KEYS
LICENCE = "Returns copyright E. F. Fama and K. R. French; only computed results are stored"


def settings(environ, root):
    """{"cache", "runs"} from MARKETS_CACHE_DIR (default .cache/french) and MARKETS_RUNS (default placebo.RUNS);
    unset or empty keeps the default."""
    return {"cache": Path(environ.get("MARKETS_CACHE_DIR") or root / ".cache" / "french"),
            "runs": int(environ.get("MARKETS_RUNS") or placebo.RUNS)}


def study_file(data, size):
    """The stored event study of a set: event_study.json for 12 industries (the file of before), else
    event_study_<size>.json."""
    return data / "markets" / ("event_study.json" if size == 12 else "event_study_%d.json" % size)


def placebo_file(data, size):
    return data / "markets" / ("placebo.json" if size == 12 else "placebo_%d.json" % size)


def part_file(cache, size, key):
    return cache / "parts" / ("placebo_%d_%s.json" % (size, key))


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=1, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def stored_documents(data):
    return {d["document_number"]: d for d in map(
        json.loads, (data / "federal_register" / "documents.jsonl").read_text(encoding="utf-8").splitlines())}


def anchor_date(item, document):
    """The day the pre-event window ends before: the first dated public announcement a stored document gives
    (events.json "announced"), otherwise the signing date."""
    return item["announced"]["date"] if item.get("announced") else document["signing_date"]


def compute_events(returns, data):
    """The stored event study from one set's returns (dates, industries, market): the signing window, the pre-event
    window and every event's abnormal returns. Stops if the SQL query and numpy count shared days differently."""
    documents = stored_documents(data)
    listed = read_json(data / "events.json")["events"]
    dates, industries, market = returns
    out = {"data_through": int(dates[-1]), "window": list(events.WINDOW),
           "estimation_days": events.ESTIMATION_DAYS, "gap_days": events.GAP_DAYS,
           "directions": {}, "events": [],
           "pre_event": {"window": list(events.PRE_WINDOW), "directions": {}}}
    for direction in ("raise", "ease"):
        chosen = [e for e in listed if e["direction"] == direction]
        days = [documents[e["document"]]["signing_date"] for e in chosen]
        out["directions"][direction] = events.study(dates, industries, market, days)
        anchors = [anchor_date(e, documents[e["document"]]) for e in chosen]
        out["pre_event"]["directions"][direction] = events.study(dates, industries, market, anchors,
                                                                 events.PRE_WINDOW, keep_overlaps=True)
    events.check_overlap_sql({"signing": out["directions"], "pre": out["pre_event"]["directions"]})
    for item in listed:
        document = documents[item["document"]]
        index = events.event_index(dates, document["signing_date"])
        anchor = anchor_date(item, document)
        before = events.event_index(dates, anchor)
        cars, pre_cars = {}, {}
        for name, series in industries.items():
            if index is not None:
                result = events.abnormal(dates, series, market, index)
                cars[name] = result and {"car": round(result["car"], 3), "t": round(result["t"], 2)}
            if before is not None:
                result = events.abnormal(dates, series, market, before, events.PRE_WINDOW)
                pre_cars[name] = result and {"car": round(result["car"], 3), "t": round(result["t"], 2)}
        out["events"].append(dict(item, signed=document["signing_date"], url=document["html_url"],
                                  trading_day=None if index is None else int(dates[index]), cars=cars,
                                  pre={"anchor": anchor, "trading_day": None if before is None else int(dates[before]),
                                       "cars": pre_cars}))
    return out


def placebo_inputs(returns, data, study):
    """What the placebo study of one set needs from the stored files: (returns cut at the study's last day, the
    signing dates every candidate window must avoid, the positions no pre-event candidate window may touch, the
    pre-event study). Refuses returns that do not give the stored study's averages."""
    documents = stored_documents(data)
    listed = read_json(data / "events.json")
    blocked = [documents[e["document"]]["signing_date"] for e in listed["events"] + listed["left_out"]]
    by_direction = {d: [documents[e["document"]]["signing_date"] for e in listed["events"] if e["direction"] == d]
                    for d in study["directions"]}
    anchors = {d: [anchor_date(e, documents[e["document"]]) for e in listed["events"] if e["direction"] == d]
               for d in study["directions"]}
    returns = placebo.cut(*returns, study["data_through"])
    pre = dict(study["pre_event"], data_through=study["data_through"])
    if not (placebo.same_returns(*returns, study, by_direction)
            and placebo.same_returns(*returns, pre, anchors, keep_overlaps=True)):
        raise http.FetchError("the cached returns are not the ones the stored study used (the library revises "
                              "past returns); run: python scripts/refresh.py events placebo")
    # Pre-event placebo windows touch no day from ten days before any action's announcement or signing to the day
    # after its signing.
    dates = returns[0]
    taken = set()
    for item in listed["events"] + listed["left_out"]:
        document = documents[item["document"]]
        first = events.event_index(dates, anchor_date(item, document))
        last = events.event_index(dates, document["signing_date"])
        if first is not None and last is not None:
            taken.update(range(max(0, first + events.PRE_WINDOW[0]), min(len(dates), last + events.WINDOW[1] + 1)))
    return returns, blocked, sorted(taken), pre


def compute_design(returns, data, study, key, runs=placebo.RUNS, seed=placebo.SEED):
    """One placebo design for the windows it applies to of one set: {"signing": part, "pre": part} (the shifted and
    grouped designs only "pre"), each part holding the design's block, the days its runs shared, the candidate days and the days
    drawn per direction."""
    returns, blocked, taken, pre = placebo_inputs(returns, data, study)
    out = {}
    for name, market, blocked_days, separate in (("signing", study, None, True), ("pre", pre, taken, False)):
        if key not in placebo.keys_for(separate):
            continue
        prepared = placebo.prepare(*returns, market, blocked, blocked_days)
        found = placebo.run_design(key, *returns, market, prepared, runs, seed, separate)
        out[name] = dict(found, pool_days=[int(d) for d in returns[0][prepared["pool"]]], sizes=prepared["sizes"])
    return out


def assemble(study, parts, runs=placebo.RUNS, seed=placebo.SEED):
    """The stored placebo file of one set from its design parts (key -> compute_design result)."""
    pre = dict(study["pre_event"], data_through=study["data_through"])
    out = {}
    for name, market, separate in (("signing", study, True), ("pre", pre, False)):
        first = parts[DESIGNS[0]][name]
        out[name] = placebo.assemble(market, first["pool_days"], first["sizes"],
                                     {key: parts[key][name] for key in placebo.keys_for(separate)}, runs, seed,
                                     separate)
    return dict(out["signing"], pre_event=out["pre"])


def compute_placebo(returns, data, runs=placebo.RUNS, seed=placebo.SEED):
    """The five placebo designs on one set's returns (the fourth, both sides, and the fifth on the pre-event window only), against
    the set's stored study."""
    study = read_json(study_file(data, len(returns[1])))
    return assemble(study, {key: compute_design(returns, data, study, key, runs, seed) for key in DESIGNS}, runs, seed)


def record(data, name, today=None, **entry):
    path = data / "manifest.json"
    manifest = read_json(path) if path.exists() else {}
    manifest[name] = dict(entry, retrieved=today or datetime.date.today().isoformat())
    write_json(path, manifest)
    return manifest[name]


def source(sizes=SIZES):
    return "Computed from the Kenneth R. French data library (%s industry portfolios, daily)" % \
        " and ".join(str(s) for s in sizes)


# The steps.

def fetch(cache, **kwargs):
    """Download the factors file and both industry files into the cache. Returns the trading days of each set."""
    found = french.fetch(cache=cache, **kwargs)
    return {str(size): {"days": len(r[0]), "industries": len(r[1]), "through": int(r[0][-1])}
            for size, r in found.items()}


def cached_returns(cache):
    found = french.cached(cache)
    if found is None:
        raise http.FetchError("the French returns are not in %s; run the fetch step first" % cache)
    return found


def run_events(data, cache, today=None):
    """Both event studies from the cached returns, written to data/markets/. Returns {set: events in the data}."""
    found = cached_returns(cache)
    listed = read_json(data / "events.json")["events"]
    out = {}
    for size, returns in found.items():
        study = compute_events(returns, data)
        write_json(study_file(data, size), study)
        out[str(size)] = sum(e["trading_day"] is not None for e in study["events"])
    record(data, "events", today, source=source(), url=french.LIBRARY_URL,
           files=["data/markets/%s" % study_file(data, s).name for s in found], records=len(listed),
           gaps=len(listed) - min(out.values()), licence=LICENCE)
    return out


def run_design(data, cache, key, runs=placebo.RUNS, seed=placebo.SEED):
    """One placebo design for both sets, each kept in the cache (parts/) for `check`. Returns {set: real averages
    below 5% by the t test, in the first window the design runs on, or None where it has no runs}."""
    found = cached_returns(cache)
    out = {}
    for size, returns in found.items():
        study = read_json(study_file(data, size))
        part = compute_design(returns, data, study, key, runs, seed)
        write_json(part_file(cache, size, key), part)
        # A side of the shifted design no offset fits has no runs, hence no count: None.
        out[str(size)] = (part.get("signing") or part["pre"])["block"].get("passed", {}).get("real")
    return out


def check_shared_days(data, sizes=SIZES):
    """Shared days of every stored window of each set, counted by sql/shared_event_days.sql and by numpy; raises
    ValueError unless they agree exactly. Returns {set: {(window, direction): counts}}."""
    out = {}
    for size in sizes:
        study = read_json(study_file(data, size))
        out[size] = events.check_overlap_sql({"signing": study["directions"], "pre": study["pre_event"]["directions"]})
    return out


def check(data, cache, runs=placebo.RUNS, seed=placebo.SEED, today=None):
    """Check shared days in SQL and numpy over both sets' stored windows, then write each set's placebo file from
    the six parts. Nothing is written if the counts disagree or a part is missing."""
    counted = check_shared_days(data)
    files = {}
    for size in SIZES:
        missing = [key for key in DESIGNS if not part_file(cache, size, key).exists()]
        if missing:
            raise http.FetchError("the placebo parts %s of the %d-industry set are not in %s"
                                  % (", ".join(missing), size, cache / "parts"))
        study = read_json(study_file(data, size))
        files[size] = assemble(study, {key: read_json(part_file(cache, size, key)) for key in DESIGNS}, runs, seed)
    for size, out in files.items():
        write_json(placebo_file(data, size), out)
    record(data, "placebo", today, source=source(), url=french.LIBRARY_URL,
           files=["data/markets/%s" % placebo_file(data, s).name for s in SIZES], records=runs, gaps=0,
           licence=LICENCE)
    return {str(size): {"shared_days": sum(c["shared_days"] for c in counted[size].values()),
                        "passed": out["passed"]["real"], "tested": out["passed"]["tested"]}
            for size, out in files.items()}
