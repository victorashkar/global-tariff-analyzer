"""The Airflow DAG airflow/dags/refresh_markets.py, parsed and run by Airflow itself (pip install -r
airflow/requirements.txt; skipped without it).

The run uses a fake fetcher in place of the French library: made-up daily returns, written in the library's own
CSV layout and zipped, for the factors file and the 12- and 49-industry files, on every weekday of 2015 to October
2026. The made-up figures only have to flow through the steps; the stored results are checked against real
returns in test_stored_events.py.
"""
import datetime
import io
import json
import os
import shutil
import subprocess
import sys
import zipfile

import numpy as np
import pytest

from airflow_home import DAGS, ROOT

pytest.importorskip("airflow.sdk")
from airflow.models.dagbag import DagBag                     # noqa: E402

from tariffatlas import events, market_refresh               # noqa: E402
from tariffatlas.sources import french, http                 # noqa: E402

RUNS = 20


def weekdays(first, last):
    day, out = first, []
    while day <= last:
        if day.weekday() < 5:
            out.append(int(day.strftime("%Y%m%d")))
        day += datetime.timedelta(days=1)
    return out


DAYS = weekdays(datetime.date(2015, 1, 2), datetime.date(2026, 10, 30))


def library_file(header, values, title="Average Value Weighted Returns -- Daily"):
    """A zip holding one CSV in the library's layout: notes, a title, the header row, the daily rows and a second
    table that the reader must ignore."""
    lines = ["This file was made up for a test.", "", "  " + title, "," + ",".join(header)]
    lines += ["%d,%s" % (day, ",".join("%7.2f" % v for v in row)) for day, row in zip(DAYS, values)]
    lines += ["", "  Average Equal Weighted Returns -- Daily", "," + ",".join(header),
              "%d,%s" % (DAYS[0], ",".join("9.99" for _ in header))]
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("file.CSV", "\n".join(lines) + "\n")
    return buffer.getvalue()


def fake_library(seed=5):
    """{url: zip bytes}: market excess return and risk-free rate, and industries that follow the market with a beta
    between 0.6 and 1.4 plus noise."""
    rng = np.random.default_rng(seed)
    market = rng.normal(0.04, 1.0, len(DAYS))
    files = {french.FACTORS_URL: library_file(["Mkt-RF", "SMB", "HML", "RF"],
                                              np.column_stack([market - 0.02, np.zeros((len(DAYS), 2)),
                                                               np.full(len(DAYS), 0.02)]),
                                              title="Fama/French 3 Factors")}
    for size, url in french.SETS.items():
        names = list(french.NAMES_BY_SET[size])
        betas = rng.uniform(0.6, 1.4, len(names))
        files[url] = library_file(names, market[:, None] * betas + rng.normal(0, 1.2, (len(DAYS), len(names))))
    return files


def load(monkeypatch=None, data=None, cache=None):
    if monkeypatch is not None:
        monkeypatch.setenv("MARKETS_DATA_DIR", str(data))
        monkeypatch.setenv("MARKETS_CACHE_DIR", str(cache))
        monkeypatch.setenv("MARKETS_RUNS", str(RUNS))
    bag = DagBag(dag_folder=str(DAGS), include_examples=False)
    assert bag.import_errors == {}
    return bag.dags["refresh_markets"]


def test_fetch_then_events_then_six_parallel_placebo_tasks_then_the_check():
    dag = load()
    task = dag.get_task
    assert {t.task_id for t in dag.tasks} == {"fetch", "events", "placebo_any", "placebo_matched",
                                              "placebo_volatility_matched", "placebo_shifted",
                                              "placebo_shifted_forward", "placebo_grouped_forward", "check"}
    assert task("fetch").upstream_task_ids == set()
    assert task("fetch").downstream_task_ids == {"events"}
    designs = {"placebo_any", "placebo_matched", "placebo_volatility_matched", "placebo_shifted",
               "placebo_shifted_forward", "placebo_grouped_forward"}
    assert task("events").downstream_task_ids == designs
    # Parallel: each design waits only for the events, and none waits for another.
    for name in designs:
        assert task(name).upstream_task_ids == {"events"} and task(name).downstream_task_ids == {"check"}
    assert task("check").upstream_task_ids == designs and task("check").downstream_task_ids == set()
    assert dag.max_active_tasks == 6 and dag.max_active_runs == 1
    # The shifted design runs as two tasks, one per side, with the keys the placebo module knows.
    assert task("placebo_shifted").op_kwargs == {"key": "shifted"}
    assert task("placebo_shifted_forward").op_kwargs == {"key": "shifted_forward"}
    # The groups of windows moved on apart: one more parallel task, with the key the placebo module knows.
    assert task("placebo_grouped_forward").op_kwargs == {"key": "grouped_forward"}


def test_only_the_download_retries_and_it_runs_in_the_one_slot_french_pool():
    """3 retries waiting 1, 2 and then 4 minutes (doubling, under the cap of 10); the steps that only read the cache
    fail at once, since waiting would not change their answer."""
    dag = load()
    fetch = dag.get_task("fetch")
    assert (fetch.retries, fetch.retry_delay, fetch.retry_exponential_backoff, fetch.max_retry_delay) == \
        (3, datetime.timedelta(minutes=1), True, datetime.timedelta(minutes=10))
    assert fetch.pool == "french"
    for task in dag.tasks:
        if task.task_id != "fetch":
            assert task.retries == 0 and task.pool == "default_pool"


def test_the_cache_the_data_and_the_runs_come_from_the_environment(monkeypatch, tmp_path):
    dag = load(monkeypatch, tmp_path / "data", tmp_path / "answers")
    module = dag.get_task("fetch").python_callable.__globals__
    assert (module["DATA"], module["CACHE"], module["RUNS"]) == (tmp_path / "data", tmp_path / "answers", RUNS)
    for name in ("MARKETS_DATA_DIR", "MARKETS_CACHE_DIR", "MARKETS_RUNS"):
        monkeypatch.setenv(name, "")
    module = load().get_task("fetch").python_callable.__globals__
    assert (module["DATA"], module["CACHE"], module["RUNS"]) == (ROOT / "data", ROOT / ".cache" / "french", 2000)


def test_the_docker_image_creates_the_pool_and_compose_keeps_the_cache_in_a_volume():
    dockerfile = (ROOT / "airflow" / "Dockerfile").read_text()
    assert "airflow pools set french 1" in dockerfile
    compose = (ROOT / "docker-compose.yml").read_text()
    assert "french-cache:/opt/tariffatlas/.cache/french" in compose
    assert "MARKETS_CACHE_DIR: /opt/tariffatlas/.cache/french" in compose


@pytest.fixture(scope="module")
def database():
    subprocess.run([sys.executable, "-m", "airflow", "db", "migrate"], check=True, capture_output=True,
                   env=dict(os.environ))


def copy_of_data(tmp_path):
    """The two stored files the steps read: the event list and the Federal Register documents with their dates."""
    data = tmp_path / "data"
    (data / "federal_register").mkdir(parents=True)
    shutil.copy(ROOT / "data" / "events.json", data / "events.json")
    shutil.copy(ROOT / "data" / "federal_register" / "documents.jsonl", data / "federal_register" / "documents.jsonl")
    return data


def test_a_run_over_a_fake_fetcher_retries_the_download_and_writes_both_sets(database, tmp_path, monkeypatch):
    """The factors file is refused once (HTTP 503), so the fetch task takes 2 tries: 1 refused call, then the
    factors, the 12- and the 49-industry files, 4 calls. Every other task runs once."""
    data, cache = copy_of_data(tmp_path), tmp_path / "cache"
    files, calls, refusals = fake_library(), [], [french.FACTORS_URL]

    def library(url, **kwargs):
        calls.append(url)
        if url in refusals:
            refusals.remove(url)
            raise http.FetchError("%s could not be read (HTTP 503)" % url)
        return files[url]

    monkeypatch.setattr(http, "get", library)
    dag = load(monkeypatch, data, cache)
    for task in dag.tasks:
        task.retry_delay = task.max_retry_delay = datetime.timedelta(0)
    run = dag.test()
    tries = {ti.task_id: (ti.state, ti.try_number) for ti in run.get_task_instances()}
    assert tries == {"fetch": ("success", 2), "events": ("success", 1), "placebo_any": ("success", 1),
                     "placebo_matched": ("success", 1), "placebo_volatility_matched": ("success", 1),
                     "placebo_shifted": ("success", 1), "placebo_shifted_forward": ("success", 1),
                     "placebo_grouped_forward": ("success", 1), "check": ("success", 1)}
    assert calls == [french.FACTORS_URL, french.FACTORS_URL, french.INDUSTRIES_URL, french.INDUSTRIES_49_URL]
    # The raw files stay in the cache, with the six placebo parts of each set.
    assert sorted(p.name for p in cache.iterdir()) == ["12_Industry_Portfolios_daily_CSV.zip",
                                                       "49_Industry_Portfolios_daily_CSV.zip",
                                                       "F-F_Research_Data_Factors_daily_CSV.zip", "parts"]
    assert len(list((cache / "parts").iterdir())) == 12
    for key in ("shifted", "shifted_forward", "grouped_forward"):
        assert set(json.loads(market_refresh.part_file(cache, 12, key).read_text())) == {"pre"}
    listed = json.loads((data / "events.json").read_text())["events"]
    for size in (12, 49):
        study = json.loads(market_refresh.study_file(data, size).read_text())
        placebo = json.loads(market_refresh.placebo_file(data, size).read_text())
        assert len(study["events"]) == len(listed) and study["data_through"] == 20261030
        assert len(study["directions"]["raise"]["industries"]) == size
        assert all(len(e["cars"]) == size for e in study["events"])
        assert placebo["runs"] == RUNS and placebo["pre_event"]["runs"] == RUNS
        assert set(placebo["directions"]["raise"]) == set(french.NAMES_BY_SET[size])
        assert placebo["passed"]["tested"] == 2 * size
        assert set(placebo["volatility_matched"]["industries"]) == set(french.NAMES_BY_SET[size])
        assert sum(placebo["matched"]["passed"]["runs_by_count"].values()) == RUNS
        shifted = placebo["pre_event"]["shifted"]
        assert "shifted" not in placebo and sum(shifted["passed"]["runs_by_count"].values()) == RUNS
        assert shifted["shared_days_every_draw"] == {d: b["overlap"]["shared_days"]
                                                     for d, b in study["pre_event"]["directions"].items()}
        # The real actions' windows end in August 2026 and the made-up returns in October: the set cannot move on.
        forward = placebo["pre_event"]["shifted_forward"]
        grouped = placebo["pre_event"]["grouped_forward"]
        assert placebo["pre_event"]["shifted_draws"] == {"before": RUNS, "after": forward["draws"],
                                                         "after_by_group": grouped["draws"]}
        assert grouped["side"] == "after" and grouped["groups"] == 14 and grouped["draws"] in (0, RUNS)
        assert grouped["moved_days_checked_sql_and_numpy"] == sum(grouped["offsets_by_group"])
        assert forward["side"] == "after" and shifted["side"] == "before" and shifted["offset_range"][1] < 0
    manifest = json.loads((data / "manifest.json").read_text())
    assert manifest["events"]["files"] == ["data/markets/event_study.json", "data/markets/event_study_49.json"]
    assert manifest["placebo"]["files"] == ["data/markets/placebo.json", "data/markets/placebo_49.json"]
    assert manifest["placebo"]["records"] == RUNS
    assert manifest["events"]["source"].endswith("(12 and 49 industry portfolios, daily)")

    # The designs run apart give the figures one loop gives (scripts/refresh.py without Airflow).
    returns = french.cached(cache)[49]
    assert json.loads(json.dumps(market_refresh.compute_placebo(returns, data, runs=RUNS))) == \
        json.loads(market_refresh.placebo_file(data, 49).read_text())

    # A disagreement between the SQL query and numpy fails the check and writes nothing.
    written = market_refresh.placebo_file(data, 49).read_text()
    market_refresh.placebo_file(data, 49).unlink()
    real = events.overlap_sql
    monkeypatch.setattr(events, "overlap_sql", lambda rows: {k: dict(v, shared_days=v["shared_days"] + 1)
                                                            for k, v in real(rows).items()})
    with pytest.raises(ValueError, match="disagree on shared days"):
        market_refresh.check(data, cache, runs=RUNS)
    assert not market_refresh.placebo_file(data, 49).exists() and written
