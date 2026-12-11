"""The Airflow DAG airflow/dags/refresh_trade.py, parsed and run by Airflow itself (pip install -r
airflow/requirements.txt; skipped without it). Airflow keeps its settings and database in a temporary
AIRFLOW_HOME, never in ~/airflow.

The run uses tests/data/comtrade_answer.json (US imports from Canada, 2023: 010121 at $3,798,129 and 070999 at
$8,301,967) in place of Comtrade, with no wait between retries. Try counts are worked out by hand in each test.
"""
import csv
import datetime
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
DAGS = ROOT / "airflow" / "dags"
HOME = tempfile.mkdtemp(prefix="airflow-home-")
os.environ.update(AIRFLOW_HOME=HOME, AIRFLOW__CORE__LOAD_EXAMPLES="False", AIRFLOW__CORE__DAGS_FOLDER=str(DAGS),
                  AIRFLOW__CORE__UNIT_TEST_MODE="True")

pytest.importorskip("airflow.sdk")
from airflow.models.dagbag import DagBag                     # noqa: E402

from tariffatlas.sources import http                         # noqa: E402

ANSWER = (ROOT / "tests" / "data" / "comtrade_answer.json").read_text()
THROTTLED = "https://comtradeapi.un.org/... could not be read (HTTP 429)"


def load(monkeypatch=None, data=None):
    if monkeypatch is not None:
        monkeypatch.setenv("TRADE_DATA_DIR", str(data))
        monkeypatch.setenv("TRADE_CACHE_DIR", str(data.parent / "cache"))
    bag = DagBag(dag_folder=str(DAGS), include_examples=False)
    assert bag.import_errors == {}
    return bag.dags["refresh_trade"]


def rows(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def test_the_dag_imports_without_errors():
    bag = DagBag(dag_folder=str(DAGS), include_examples=False)
    assert bag.import_errors == {} and list(bag.dags) == ["refresh_trade"]


def test_every_partner_is_one_fetch_task_before_merge_manifest_history_and_shares():
    dag = load()
    stored = rows(ROOT / "data" / "comtrade" / "partner_codes.csv")
    fetches = {t.task_id for t in dag.tasks if t.task_id.startswith("fetch_")}
    assert fetches == {"fetch_%s" % r["iso3"] for r in stored} and len(fetches) == 234
    assert all(not dag.get_task(t).upstream_task_ids for t in fetches)
    assert dag.get_task("merge").upstream_task_ids == fetches
    assert dag.get_task("merge").downstream_task_ids == {"manifest"}
    assert dag.get_task("manifest").downstream_task_ids == {"history"}
    assert dag.get_task("history").downstream_task_ids == {"shares"}
    assert dag.get_task("shares").downstream_task_ids == set()
    # The merge runs even when a partner failed every retry; one task at a time, since the throttle is per caller.
    assert dag.get_task("merge").trigger_rule == "all_done" and dag.max_active_tasks == 1


TRADE_VARIABLES = ("TRADE_PAUSE", "TRADE_RETRIES", "TRADE_RETRY_DELAY", "TRADE_MAX_RETRY_DELAY", "TRADE_CACHE_DIR")


def test_a_fetch_task_retries_six_times_with_a_doubling_wait(monkeypatch):
    # Unset (or empty, as docker compose passes a variable it was given blank) keeps the values of before.
    for name in TRADE_VARIABLES:
        monkeypatch.setenv(name, "")
    task = load().get_task("fetch_FRA")
    assert task.op_kwargs == {"iso3": "FRA", "code": 251, "pause": 5.0}
    assert (task.retries, task.retry_delay, task.retry_exponential_backoff, task.max_retry_delay) == \
        (6, datetime.timedelta(minutes=2), True, datetime.timedelta(minutes=30))
    for name in TRADE_VARIABLES:
        monkeypatch.delenv(name)
    # The fetch task's own module: where its answers are kept.
    assert load().get_task("fetch_FRA").python_callable.__globals__["CACHE"] == ROOT / ".cache" / "comtrade"


def test_the_pause_the_retries_and_the_cache_come_from_the_environment(monkeypatch, tmp_path):
    """The Docker image sets these; 0.5 s between calls, 3 retries waiting 60, 120 and then the cap of 200 s."""
    monkeypatch.setenv("TRADE_PAUSE", "0.5")
    monkeypatch.setenv("TRADE_RETRIES", "3")
    monkeypatch.setenv("TRADE_RETRY_DELAY", "60")
    monkeypatch.setenv("TRADE_MAX_RETRY_DELAY", "200")
    monkeypatch.setenv("TRADE_CACHE_DIR", str(tmp_path / "answers"))
    dag = load()
    task = dag.get_task("fetch_FRA")
    assert task.op_kwargs == {"iso3": "FRA", "code": 251, "pause": 0.5}
    assert (task.retries, task.retry_delay, task.retry_exponential_backoff, task.max_retry_delay) == \
        (3, datetime.timedelta(seconds=60), True, datetime.timedelta(seconds=200))
    assert task.python_callable.__globals__["CACHE"] == tmp_path / "answers"


@pytest.fixture(scope="module")
def database():
    subprocess.run([sys.executable, "-m", "airflow", "db", "migrate"], check=True, capture_output=True,
                   env=dict(os.environ))


def test_a_run_retries_a_refused_partner_and_lists_one_that_never_came_as_a_gap(database, tmp_path, monkeypatch):
    """CAN: refused once (HTTP 429), then answered: 2 tries, 2 calls. MEX: refused every time: 1 try + 6 retries
    = 7 tries, 7 calls. VIR: no Comtrade code, so it fails at once without a retry and makes no call. 9 calls."""
    data = tmp_path / "data"
    (data / "hts").mkdir(parents=True)
    (data / "comtrade").mkdir()
    (data / "hts" / "chapters.jsonl").write_text('{"htsno": "0101.21.00"}\n{"htsno": "0709.99.10"}\n')
    (data / "comtrade" / "partner_codes.csv").write_text(
        "iso3,partner_code,comtrade_name\nCAN,124,Canada\nMEX,484,Mexico\nVIR,,\n")
    calls, refusals = [], {"124": 1, "484": 99}

    def comtrade(address, **kwargs):
        calls.append(address)
        code = address.split("partnerCode=")[1].split("&")[0]
        if refusals[code]:
            refusals[code] -= 1
            raise http.FetchError(THROTTLED)
        return ANSWER

    monkeypatch.setattr(http, "get_text", comtrade)
    dag = load(monkeypatch, data)
    histories = []
    for task in dag.tasks:
        task.retry_delay = task.max_retry_delay = datetime.timedelta(0)
        if task.task_id.startswith("fetch_"):
            task.op_kwargs = dict(task.op_kwargs, pause=0)
    # The dbt step is tested in test_history.py; here it only has to come last.
    dag.get_task("history").python_callable = lambda: histories.append("ran")

    run = dag.test()
    tries = {ti.task_id: (ti.state, ti.try_number) for ti in run.get_task_instances()}
    assert tries == {"fetch_CAN": ("success", 2), "fetch_MEX": ("failed", 7), "fetch_VIR": ("failed", 1),
                     "merge": ("success", 1), "manifest": ("success", 1), "history": ("success", 1),
                     # The Spark job reads the repository's data/, never a TRADE_DATA_DIR copy, so it steps aside.
                     "shares": ("skipped", 1)}
    assert len(calls) == 9 and histories == ["ran"]
    # From tests/data/comtrade_answer.json: 797 purebred breeding horses (unit code 5, a count) weighing
    # 48,389.854 kg, and 4,157,228 kg of other vegetables (unit code 8, kilograms, so quantity equals weight).
    assert rows(data / "comtrade" / "us_imports_hs6.csv") == [
        {"partner": "CAN", "year": "2023", "hs6": "010121", "value_usd": "3798129",
         "net_wgt_kg": "48389.854", "qty": "797", "qty_unit_code": "5"},
        {"partner": "CAN", "year": "2023", "hs6": "070999", "value_usd": "8301967",
         "net_wgt_kg": "4157228", "qty": "4157228", "qty_unit_code": "8"}]
    assert rows(data / "comtrade" / "gaps.csv") == [
        {"partner": "MEX", "partner_code": "484", "reason": THROTTLED},
        {"partner": "VIR", "partner_code": "", "reason": "Comtrade's reference list has no current partner code for VIR"}]
