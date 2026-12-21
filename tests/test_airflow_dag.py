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

import pytest

from airflow_home import DAGS, ROOT

pytest.importorskip("airflow.sdk")
from airflow.models.dagbag import DagBag                     # noqa: E402

from tariffatlas import trade_refresh                         # noqa: E402
from tariffatlas.sources import http                         # noqa: E402

ANSWER = (ROOT / "tests" / "data" / "comtrade_answer.json").read_text()
# A real chapter 99 answer: US imports from Singapore in 2023 under "commodities not specified", $6,702,042,016.
CHAPTER99 = (ROOT / "tests" / "data" / "comtrade_chapter99_answer.json").read_text()
# A real answer for every partner's total (cmdCode=TOTAL), cut to the world, Canada, Fiji, Panama and Serbia: Canada
# $429,604,898,391 at CIF and $419,506,270,922 at FOB in 2023.
TOTALS = (ROOT / "tests" / "data" / "comtrade_totals_answer.json").read_text()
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
    assert bag.import_errors == {} and sorted(bag.dags) == ["refresh_markets", "refresh_trade"]


def test_every_partner_is_one_fetch_task_before_merge_manifest_history_shares_chapter_99_and_report(monkeypatch):
    for name in ("TRADE_PARTNERS", "TRADE_TOP_N"):
        monkeypatch.delenv(name, raising=False)
    dag = load()
    stored = rows(ROOT / "data" / "comtrade" / "partner_codes.csv")
    fetches = {t.task_id for t in dag.tasks if t.task_id.startswith("fetch_")}
    assert fetches == {"fetch_%s" % r["iso3"] for r in stored} and len(fetches) == 234
    assert all(not dag.get_task(t).upstream_task_ids for t in fetches)
    assert dag.get_task("merge").upstream_task_ids == fetches
    assert dag.get_task("merge").downstream_task_ids == {"manifest", "chapter_99", "totals"}
    assert dag.get_task("manifest").downstream_task_ids == {"history"}
    # The Census 10-digit lines of chapters 44, 87 and 94 come in on their own branch, before the history.
    assert dag.get_task("census_hts10").upstream_task_ids == set()
    assert dag.get_task("history").upstream_task_ids == {"manifest", "census_hts10", "census_claims",
                                                         "census_claims_all", "census_charges", "census_quota_monthly",
                                                         "census_quota_year", "wto_notifications", "eurostat_cn8", "census_exports_sb8",
                                                         "bound_lines"}
    # Census's import charges by 10-digit line too, outside the Comtrade pool: the history, then the Spark jobs
    # (freight_by_code among them) and the report all come after it.
    assert dag.get_task("census_charges").upstream_task_ids == set()
    assert dag.get_task("census_charges").pool != "comtrade" and dag.get_task("census_charges").priority_weight == 0
    # And the UK's cars under the quota month by month, which the quota's fill reads: outside the pool, before history.
    assert dag.get_task("census_quota_monthly").upstream_task_ids == set()
    assert dag.get_task("census_quota_monthly").pool != "comtrade"
    assert dag.get_task("census_quota_monthly").priority_weight == 0
    # So does 2026, the quota's own year, which the fill takes first and 2025 only for months not yet published.
    assert dag.get_task("census_quota_year").upstream_task_ids == set()
    assert dag.get_task("census_quota_year").pool != "comtrade"
    assert dag.get_task("census_quota_year").priority_weight == 0
    assert dag.get_task("history").trigger_rule == "none_failed" and dag.get_task("census_hts10").pool != "comtrade"
    # So do the monthly USMCA claims, by 6-digit code and by 10-digit number, outside the Comtrade pool.
    assert dag.get_task("census_claims").upstream_task_ids == set()
    assert dag.get_task("census_claims").pool != "comtrade" and dag.get_task("census_claims").priority_weight == 0
    # And the latest 12 months by 10-digit number in every chapter, for note 52's covered shares by line.
    assert dag.get_task("census_hts10_all").upstream_task_ids == set()
    assert dag.get_task("census_hts10_all").downstream_task_ids == {"census_claims_all"}
    # Then the claims of those lines, summed in Spark and in dbt and held together, once the 6-digit months are in too.
    assert dag.get_task("census_claims_all").upstream_task_ids == {"census_hts10_all", "census_claims"}
    assert dag.get_task("census_claims_all").downstream_task_ids == {"history"}
    assert dag.get_task("census_hts10_all").pool != "comtrade" and dag.get_task("census_hts10_all").priority_weight == 0
    # The WTO notices and US exports by code, on their own branch in the Comtrade pool (the exports call it).
    assert dag.get_task("wto_notifications").upstream_task_ids == set()
    assert dag.get_task("wto_notifications").pool == "comtrade" and dag.get_task("wto_notifications").retries >= 1
    # Eurostat's CN lines come from ec.europa.eu, not Comtrade: their own branch outside the pool, before the history.
    assert dag.get_task("eurostat_cn8").upstream_task_ids == set()
    assert dag.get_task("eurostat_cn8").downstream_task_ids == {"history", "census_exports_sb8"}
    assert dag.get_task("eurostat_cn8").pool != "comtrade" and dag.get_task("eurostat_cn8").priority_weight == 0
    assert dag.get_task("eurostat_cn8").retries == 2
    # Census's export file comes from census.gov: outside the pool, after the notice lines and CN lines its seed is
    # built from, whether those fetches succeeded or not, and before the history.
    sb_lines = dag.get_task("census_exports_sb8")
    assert sb_lines.upstream_task_ids == {"wto_notifications", "eurostat_cn8"}
    assert sb_lines.downstream_task_ids == {"history"} and sb_lines.trigger_rule == "all_done"
    assert sb_lines.pool != "comtrade" and sb_lines.priority_weight == 0 and sb_lines.retries == 2
    # The bound lines come from ttd.wto.org, one mapped task per Schedule, merged, then weighted by Comtrade's
    # exports in the comtrade pool, before the history.
    assert dag.get_task("bound_schedule").upstream_task_ids == set()
    assert dag.get_task("bound_schedule").downstream_task_ids == {"bound_merge"}
    assert dag.get_task("bound_merge").downstream_task_ids == {"bound_unit_aves"}
    # The ad valorem equivalents of the duties per 100 kg come right after the merge and before the bound rates'
    # mart, which counts them; the weights come from Comtrade, so the task is in the comtrade pool.
    assert dag.get_task("bound_unit_aves").upstream_task_ids == {"bound_merge"}
    assert dag.get_task("bound_unit_aves").downstream_task_ids == {"bound_lines"}
    assert dag.get_task("bound_unit_aves").pool == "comtrade" and dag.get_task("bound_unit_aves").retries >= 1
    assert dag.get_task("bound_lines").upstream_task_ids == {"bound_unit_aves"}
    assert dag.get_task("bound_lines").downstream_task_ids == {"history"}
    assert dag.get_task("bound_lines").pool == "comtrade" and dag.get_task("bound_lines").retries >= 1
    assert dag.get_task("history").downstream_task_ids == {"shares"}
    assert dag.get_task("shares").downstream_task_ids == {"report"}
    # Chapter 99 asks only for the partners the merge found, so it comes after every fetch task, through the merge.
    assert dag.get_task("chapter_99").upstream_task_ids == {"merge"}
    # The reconciliation of Comtrade with the IMF needs chapter 99, Comtrade's totals at CIF and FOB (one call after
    # the merge, in the pool) and Census's totals on every basis (their own branch), and comes before the report.
    assert dag.get_task("chapter_99").downstream_task_ids == {"reconcile"}
    assert dag.get_task("totals").upstream_task_ids == {"merge"} and dag.get_task("totals").pool == "comtrade"
    assert dag.get_task("census_totals").upstream_task_ids == set()
    assert dag.get_task("census_totals").pool != "comtrade"
    assert dag.get_task("reconcile").upstream_task_ids == {"chapter_99", "totals", "census_totals"}
    assert dag.get_task("reconcile").downstream_task_ids == {"report"}
    assert dag.get_task("reconcile").trigger_rule == "all_done"
    assert dag.get_task("report").upstream_task_ids == {"shares", "reconcile"}
    assert dag.get_task("report").downstream_task_ids == set()
    # In a run's order: every fetch, the merge, chapter 99 and the totals, the reconciliation, then the report.
    order = [t.task_id for t in dag.topological_sort()]
    assert order.index("merge") < order.index("chapter_99") < order.index("reconcile") < order.index("report")
    assert order.index("merge") < order.index("totals") < order.index("reconcile")
    assert order.index("census_totals") < order.index("reconcile")
    # The merge runs even when a partner failed every retry; one task at a time, since the throttle is per caller.
    assert dag.get_task("merge").trigger_rule == "all_done" and dag.max_active_tasks == 1
    # The report reads only stored files, so it runs whatever happened to the Spark step and to chapter 99.
    assert dag.get_task("report").trigger_rule == "all_done"


def test_the_census_claims_task_fetches_both_monthly_files_then_builds_the_claims_marts(monkeypatch):
    """census_claims runs the 6-digit monthly step, then the 10-digit one, then a dbt build of the two USMCA claims
    marts with everything upstream (which takes in both incremental models and the test that holds the lines to the
    codes); the three are replaced by recorders here, as the dbt build is tested in test_usmca_claims_hts10.py."""
    import refresh
    import warehouse
    monkeypatch.delenv("TRADE_DATA_DIR", raising=False)
    dag = load()
    done = []
    monkeypatch.setattr(refresh, "refresh_census", lambda: done.append("census"))
    monkeypatch.setattr(refresh, "refresh_census_monthly_hts10",
                        lambda: done.append("census_monthly_hts10") or ["a.csv", "b.csv"])
    monkeypatch.setattr(warehouse, "build_models", lambda selector: done.append(selector) or 7)
    chapters = ["40", "44", "70", "72", "73", "74", "76", "83", "84", "85", "87", "90", "94"]
    assert dag.get_task("census_claims").python_callable() == {"months": 2, "chapters": chapters, "built": 7}
    assert done == ["census", "census_monthly_hts10", "+usmca_claimed_share +usmca_claimed_share_recent"]


def test_the_census_hts10_all_task_reads_every_chapter_then_builds_the_covered_shares_mart(monkeypatch):
    """census_hts10_all runs the step of every chapter, then a dbt build of note52_covered_shares with everything
    upstream and the test that holds every chapter's lines to the 6-digit files (both replaced by recorders here; the
    dbt build is run in full by scripts/warehouse.py and tests/test_note52_lines_all_chapters.py)."""
    import refresh
    import warehouse
    monkeypatch.delenv("TRADE_DATA_DIR", raising=False)
    dag = load()
    done = []
    monkeypatch.setattr(refresh, "refresh_census_hts10_all",
                        lambda: done.append("census_hts10_all") or ["m%d.csv" % n for n in range(12)])
    monkeypatch.setattr(warehouse, "build_models", lambda selector: done.append(selector) or 9)
    assert dag.get_task("census_hts10_all").python_callable() == {"months": 12, "built": 9}
    assert done == ["census_hts10_all", "+note52_covered_shares hts10_all_lines_add_up_to_census_hs6"]


def test_the_census_claims_all_task_runs_the_spark_job_then_builds_the_claims_with_both_checks(monkeypatch):
    """census_claims_all runs the Spark job usmca_claims_hts10 on data/, then a dbt build of the claims marts with
    everything upstream and the Spark file's staging model, so that the tests holding the lines to the 6-digit claims
    and to the Spark sums run (Spark and dbt replaced by recorders here; both run in full in
    tests/test_usmca_claims_all_chapters.py)."""
    import warehouse
    from tariffatlas.spark import covered_shares, usmca_claims_hts10
    monkeypatch.delenv("TRADE_DATA_DIR", raising=False)
    dag = load()
    done = []

    class Session:
        def stop(self):
            done.append("stopped")
    monkeypatch.setattr(covered_shares, "session", lambda app: done.append(app) or Session())
    monkeypatch.setattr(usmca_claims_hts10, "run", lambda spark, store, base: done.append(str(base)) or "summed")
    monkeypatch.setattr(warehouse, "build_models", lambda selector: done.append(selector) or 11)
    assert dag.get_task("census_claims_all").python_callable() == {"spark": "summed", "built": 11}
    assert done == ["usmca_claims_hts10", str(ROOT / "data"), "stopped",
                    "+usmca_claimed_share +usmca_claimed_share_recent stg_usmca_claims_hts10_spark"]


def test_the_census_claims_task_stops_before_reading_when_a_list_reaches_another_chapter(monkeypatch, tmp_path):
    """A list amended to name a 10-digit line in chapter 39 (outside census.CLAIM_CHAPTERS) stops the task before
    any Census file is read: that chapter's codes would otherwise be split evenly over their subheadings."""
    import shutil

    import refresh
    from tariffatlas.paths import DATA
    monkeypatch.delenv("TRADE_DATA_DIR", raising=False)
    dag = load()
    (tmp_path / "hts").mkdir()
    codes = (DATA / "hts" / "list_codes.csv").read_text(encoding="utf-8")
    (tmp_path / "hts" / "list_codes.csv").write_text(
        codes + "38i,9903.74.08,Parts of medium- and heavy-duty vehicles,3926.90.9985,3926909985\n", encoding="utf-8")
    monkeypatch.setattr(refresh, "DATA", tmp_path)
    monkeypatch.setattr(refresh, "refresh_census", lambda: pytest.fail("a Census file was read"))
    with pytest.raises(refresh.http.FetchError, match="chapters 39, 40, 44"):
        dag.get_task("census_claims").python_callable()
    shutil.rmtree(tmp_path / "hts")


def test_the_census_charges_task_reads_the_charges_then_builds_freight_by_code(monkeypatch):
    """census_charges runs the refresh step (both December files), then a dbt build of freight_by_code with everything
    upstream (with the test that holds the codes to each country's Census total); both are replaced by recorders
    here, as the build is tested in test_freight_by_code.py."""
    import refresh
    import warehouse
    monkeypatch.delenv("TRADE_DATA_DIR", raising=False)
    dag = load()
    done = []
    monkeypatch.setattr(refresh, "refresh_census_charges", lambda: done.append("census_charges") or [{}, {}, {}])
    monkeypatch.setattr(warehouse, "build_models", lambda selector: done.append(selector) or 11)
    assert dag.get_task("census_charges").python_callable() == {"lines": 3, "built": 11}
    assert done == ["census_charges", "+freight_by_code census_charges_add_up_to_country_totals"]
    from test_freight_by_code import SELECTOR
    assert done[1] == SELECTOR


def test_the_census_quota_monthly_task_reads_the_months_then_builds_the_quota_fill(monkeypatch):
    """census_quota_monthly runs the refresh step (every monthly file of 2025), then a dbt build of quota_fill_monthly
    and int_list_quotas with everything upstream and the test that holds the months to the December year; both are
    replaced by recorders here, as the build is tested in test_quota_fill.py."""
    import refresh
    import warehouse
    monkeypatch.delenv("TRADE_DATA_DIR", raising=False)
    dag = load()
    done = []
    monkeypatch.setattr(refresh, "refresh_census_quota_monthly", lambda: done.append("census_quota_monthly") or [{}] * 4)
    monkeypatch.setattr(warehouse, "build_models", lambda selector: done.append(selector) or 9)
    assert dag.get_task("census_quota_monthly").python_callable() == {"rows": 4, "built": 9}
    from test_quota_fill import SELECTOR
    assert done == ["census_quota_monthly", SELECTOR]


def test_the_census_quota_year_task_reads_2026_then_builds_the_fill_with_the_hs6_test(monkeypatch):
    """census_quota_year runs the refresh step (every month of 2026 Census has published), then a dbt build of
    quota_fill_monthly and int_list_quotas with everything upstream and the test that holds the year's 10-digit lines
    to the 6-digit totals; both are replaced by recorders here, as the build is tested in test_quota_fill.py."""
    import refresh
    import warehouse
    monkeypatch.delenv("TRADE_DATA_DIR", raising=False)
    dag = load()
    done = []
    monkeypatch.setattr(refresh, "refresh_census_quota_year", lambda: done.append("census_quota_year") or [{}] * 168)
    monkeypatch.setattr(warehouse, "build_models", lambda selector: done.append(selector) or 11)
    assert dag.get_task("census_quota_year").python_callable() == {"rows": 168, "built": 11}
    assert done == ["census_quota_year",
                    "+quota_fill_monthly +int_list_quotas quota_year_lines_add_up_to_census_hs6"]


def test_the_wto_notifications_task_reads_the_notices_then_builds_the_measures_mart(monkeypatch):
    """wto_notifications runs the refresh step (notices and US exports), then a dbt build of partner_measures_on_us
    with everything upstream; both are replaced by recorders here, as the build is tested in
    test_partner_measures.py."""
    import refresh
    import warehouse
    monkeypatch.delenv("TRADE_DATA_DIR", raising=False)
    dag = load()
    done = []
    monkeypatch.setattr(refresh, "refresh_wto_notifications", lambda: done.append("wto_notifications"))
    monkeypatch.setattr(warehouse, "build_models", lambda selector: done.append(selector) or 9)
    assert dag.get_task("wto_notifications").python_callable() == {"built": 9}
    assert done == ["wto_notifications", "+partner_measures_on_us"]


def test_the_bound_lines_task_weights_the_merged_schedules_then_builds_the_bound_rates_mart(monkeypatch):
    """bound_lines runs the step after the merge (the US exports and the Spark job bound_rates), then a dbt build of
    bound_rates_by_group with everything upstream; both are replaced by recorders here, as the parser is tested in
    test_bound_rates.py on stored pages and the build there too."""
    import refresh
    import warehouse
    monkeypatch.delenv("TRADE_DATA_DIR", raising=False)
    dag = load()
    done = []
    monkeypatch.setattr(refresh, "refresh_bound_rates", lambda: done.append("bound_rates"))
    monkeypatch.setattr(warehouse, "build_models", lambda selector: done.append(selector) or 7)
    assert dag.get_task("bound_lines").python_callable() == {"built": 7}
    assert done == ["bound_rates", "+bound_rates_by_group"]


def test_the_bound_unit_aves_task_converts_the_duties_per_100kg_then_builds_and_tests_the_model(monkeypatch):
    """bound_unit_aves runs the step after the merge (the weights, the exchange rate and the Spark job
    bound_unit_aves), then a dbt build of int_bound_unit_aves with everything upstream and the Spark file's staging
    model, so the tests that hold the two together and to the stored CTS rows run; both are recorders here (the
    rules are tested in test_bound_unit_aves.py), and the task comes in order: after bound_merge, before bound_lines
    and the history."""
    import refresh
    import warehouse
    monkeypatch.delenv("TRADE_DATA_DIR", raising=False)
    dag = load()
    done = []
    monkeypatch.setattr(refresh, "refresh_bound_unit_aves", lambda: done.append("bound_unit_aves"))
    monkeypatch.setattr(warehouse, "build_models", lambda selector: done.append(selector) or 11)
    assert dag.get_task("bound_unit_aves").python_callable() == {"built": 11}
    assert done == ["bound_unit_aves", "+int_bound_unit_aves stg_bound_unit_aves_spark"]
    order = [t.task_id for t in dag.topological_sort()]
    assert order.index("bound_merge") < order.index("bound_unit_aves") < order.index("bound_lines") < \
        order.index("history")


def test_each_schedule_is_one_mapped_task_with_its_own_pause_and_the_doubling_retries(monkeypatch):
    """bound_schedule is expanded over the twelve Schedules of bound_refresh.SCHEDULES, one task instance each,
    labelled by the member's name; each pauses CTS_PAUSE seconds between its own calls (1 unless set), retries six
    times waiting 2, 4, 8, 16, 30 and 30 minutes as the fetch tasks do, and all go through the one-slot pool cts, so
    ttd.wto.org has one caller at a time. bound_merge runs whatever became of them; bound_lines, which asks Comtrade,
    stays in the comtrade pool."""
    from tariffatlas import bound_refresh
    for name in TRADE_VARIABLES + ("CTS_PAUSE",):
        monkeypatch.setenv(name, "")
    dag = load()
    task = dag.get_task("bound_schedule")
    assert type(task).__name__ == "MappedOperator"
    expanded = task.expand_input.value["op_kwargs"]
    assert [kwargs["member"] for kwargs in expanded] == list(bound_refresh.SCHEDULES) and len(expanded) == 12
    assert {"switzerland", "australia", "viet-nam", "chinese-taipei"} <= {k["member"] for k in expanded}
    assert "united-kingdom" not in {k["member"] for k in expanded}
    assert all(kwargs["pause"] == 1.0 for kwargs in expanded)
    assert task.map_index_template == "{{ task.op_kwargs['member'] }}"
    assert (task.retries, task.retry_delay, task.retry_exponential_backoff, task.max_retry_delay) == \
        (6, datetime.timedelta(minutes=2), True, datetime.timedelta(minutes=30))
    assert trade_refresh.waits() == [120, 240, 480, 960, 1800, 1800]
    assert task.pool == "cts" and task.priority_weight == 0
    assert dag.get_task("bound_merge").trigger_rule == "all_done"
    assert dag.get_task("bound_lines").pool == "comtrade"
    monkeypatch.setenv("CTS_PAUSE", "3")
    assert all(k["pause"] == 3.0 for k in load().get_task("bound_schedule").expand_input.value["op_kwargs"])
    # The Docker image creates the pool before Airflow starts.
    assert "airflow pools set cts 1" in (ROOT / "airflow" / "Dockerfile").read_text()


# A Schedule's lines as the fake CTS gives them: one line of 10% for each part.
def fake_part(member, code, part, pause=1.0, log=print, cache=None):
    return [{"schedule": code, "part": part, "line": "84011000", "hs6": "840110", "description": member,
             "bound_text": "10%", "kind": "ad valorem", "bound_rate": 10.0}]


def fake_edition(member, code, pause=1.0):
    return {"schedule": code, "hs_edition": "HS2017", "quote": "Harmonized System version HS 2017",
            "url": "https://ttd.wto.org/en/data/cts/%s/part1-section2" % member}


def fake_cts(monkeypatch, refused=None, empty=()):
    """The CTS replaced by fake_part and fake_edition: a member in `refused` is refused (HTTP 429) that many times
    (99: every time), one in `empty` answers with no line. Returns the members asked, call by call."""
    from tariffatlas.sources import cts
    asked, refused = [], dict(refused or {})

    def part(member, code, part, pause=1.0, log=print, cache=None):
        asked.append(member)
        if refused.get(member):
            refused[member] -= 1
            raise http.FetchError("https://ttd.wto.org/en/livewire/update could not be read (HTTPError: HTTP Error "
                                  "429: Too Many Requests)")
        return [] if member in empty else fake_part(member, code, part)
    monkeypatch.setattr(cts, "fetch_part", part)
    monkeypatch.setattr(cts, "fetch_edition", fake_edition)
    return asked


def run_schedules(monkeypatch, tmp_path, data):
    """The DAG cut to bound_schedule and bound_merge, run by Airflow on a copy of data/ with no wait between retries;
    {(task, member or None): (state, tries)}."""
    monkeypatch.setenv("TRADE_RETRY_DELAY", "0")
    monkeypatch.setenv("TRADE_MAX_RETRY_DELAY", "0")
    monkeypatch.setenv("CTS_PAUSE", "0")
    monkeypatch.setenv("BOUND_CACHE_DIR", str(tmp_path / "cache"))
    dag = load(monkeypatch, data).partial_subset(["bound_schedule", "bound_merge"], include_upstream=True,
                                                  include_downstream=False)
    members = list(__import__("tariffatlas.bound_refresh", fromlist=["SCHEDULES"]).SCHEDULES)
    run = dag.test()
    return {(ti.task_id, members[ti.map_index] if ti.map_index >= 0 else None): (ti.state, ti.try_number)
            for ti in run.get_task_instances()}


def schedule_data(tmp_path):
    data = tmp_path / "data"
    (data / "wto").mkdir(parents=True)
    (data / "comtrade").mkdir()
    (data / "comtrade" / "partner_codes.csv").write_text("iso3,partner_code,comtrade_name\nCAN,124,Canada\n")
    for name in ("bound_lines.csv", "bound_editions.csv", "bound_places.csv"):
        (data / "wto" / name).write_text("the stored %s\n" % name)
    return data


def test_a_failed_schedule_leaves_bound_lines_untouched_and_is_listed_with_its_reason(database, tmp_path,
                                                                                       monkeypatch):
    """Australia refused once, then answered: 2 tries. Viet Nam refused every time: 1 try + 6 retries = 7 tries. The
    CTS gives Taiwan's pages with no line: it fails at once, 1 try, since waiting will not change that. The other
    nine come in at the first try. bound_merge then runs (all_done), lists Viet Nam and Taiwan in bound_gaps.csv
    with their reasons, fails without a retry, and leaves the three stored files exactly as they were."""
    data = schedule_data(tmp_path)
    asked = fake_cts(monkeypatch, refused={"australia": 1, "viet-nam": 99}, empty=("chinese-taipei",))
    tries = run_schedules(monkeypatch, tmp_path, data)
    assert tries.pop(("bound_schedule", "australia")) == ("success", 2)
    assert tries.pop(("bound_schedule", "viet-nam")) == ("failed", 7)
    assert tries.pop(("bound_schedule", "chinese-taipei")) == ("failed", 1)
    assert tries.pop(("bound_merge", None)) == ("failed", 1)
    assert set(tries.values()) == {("success", 1)} and len(tries) == 9
    # Australia: one refused call, then its two parts; Viet Nam: one refused call a try; Taiwan: its two empty parts.
    assert asked.count("australia") == 3 and asked.count("viet-nam") == 7 and asked.count("chinese-taipei") == 2
    for name in ("bound_lines.csv", "bound_editions.csv", "bound_places.csv"):
        assert (data / "wto" / name).read_text() == "the stored %s\n" % name
    assert rows(data / "wto" / "bound_gaps.csv") == [
        {"schedule": "VNM", "member": "viet-nam", "reason": "https://ttd.wto.org/en/livewire/update could not be read "
                                                            "(HTTPError: HTTP Error 429: Too Many Requests)"},
        {"schedule": "TWN", "member": "chinese-taipei", "reason": "no tariff lines read from the CTS of chinese-taipei"}]
    # A rerun asks only for the two Schedules missing; with both answering now, the merge writes all twelve.
    asked = fake_cts(monkeypatch)
    tries = run_schedules(monkeypatch, tmp_path, data)
    assert set(tries.values()) == {("success", 1)} and len(tries) == 13
    assert sorted(asked) == ["chinese-taipei", "chinese-taipei", "viet-nam", "viet-nam"]
    merged = rows(data / "wto" / "bound_lines.csv")
    assert len(merged) == 24 and [r["schedule"] for r in merged[::2]] == [
        code for code, _ in __import__("tariffatlas.bound_refresh", fromlist=["SCHEDULES"]).SCHEDULES.values()]
    assert rows(data / "wto" / "bound_gaps.csv") == []
    assert {r["schedule"]: r["hs_edition"] for r in rows(data / "wto" / "bound_editions.csv")}["TWN"] == "HS2017"


def test_the_eurostat_task_reads_the_cn_lines_then_builds_the_measures_mart(monkeypatch):
    """eurostat_cn8 runs the refresh step (each EU member's imports from the US by CN line), then a dbt build of
    partner_measures_on_us with everything upstream; both are replaced by recorders here, as the fetch is tested in
    test_eurostat.py and the build in test_eu_listed_lines.py."""
    import refresh
    import warehouse
    monkeypatch.delenv("TRADE_DATA_DIR", raising=False)
    dag = load()
    done = []
    monkeypatch.setattr(refresh, "refresh_eurostat_cn8", lambda: done.append("eurostat_cn8"))
    monkeypatch.setattr(warehouse, "build_models", lambda selector: done.append(selector) or 9)
    assert dag.get_task("eurostat_cn8").python_callable() == {"built": 9}
    assert done == ["eurostat_cn8", "+partner_measures_on_us"]


def test_the_census_exports_task_reads_the_schedule_b_lines_then_builds_the_mart_and_the_six_digit_totals(monkeypatch):
    """census_exports_sb8 runs the refresh step (US exports by Schedule B line and the seed schedule_b_cn_lines), then
    a dbt build of partner_measures_on_us with everything upstream and stg_census_exports_hs6, so the test that holds
    the lines to the 6-digit totals runs too; both replaced by recorders here (tested in test_census_exports.py and
    test_schedule_b.py)."""
    import refresh
    import warehouse
    monkeypatch.delenv("TRADE_DATA_DIR", raising=False)
    dag = load()
    done = []
    monkeypatch.setattr(refresh, "refresh_census_exports_sb8", lambda: done.append("census_exports_sb8"))
    monkeypatch.setattr(warehouse, "build_models", lambda selector: done.append(selector) or 11)
    assert dag.get_task("census_exports_sb8").python_callable() == {"built": 11}
    assert done == ["census_exports_sb8", "+partner_measures_on_us stg_census_exports_hs6"]


def test_the_chapter_99_task_asks_comtrade_through_the_pool_with_the_fetch_tasks_retries(monkeypatch):
    """Same pool (one caller of the address), same pause, retries and waits as a fetch task: here the values of
    docker-compose.yml, 8 s between calls and 10 retries from 300 s doubling to 3,600 s."""
    for name, value in (("TRADE_PAUSE", "8"), ("TRADE_RETRIES", "10"), ("TRADE_RETRY_DELAY", "300"),
                        ("TRADE_MAX_RETRY_DELAY", "3600")):
        monkeypatch.setenv(name, value)
    dag = load()
    task, fetch = dag.get_task("chapter_99"), dag.get_task("fetch_FRA")
    assert task.pool == fetch.pool == "comtrade" and task.op_kwargs == {"pause": 8.0}
    assert (task.retries, task.retry_delay, task.retry_exponential_backoff, task.max_retry_delay) == \
        (fetch.retries, fetch.retry_delay, True, fetch.max_retry_delay) == \
        (10, datetime.timedelta(minutes=5), True, datetime.timedelta(hours=1))


def imf_order():
    """Partners of data/imf/us_imports.csv by their 2025 US imports, largest first, read here without the DAG."""
    figures = [r for r in rows(ROOT / "data" / "imf" / "us_imports.csv") if r["year"] == "2025" and r["partner"] != "WLD"]
    return [r["partner"] for r in sorted(figures, key=lambda r: -int(r["imports_usd"]))]


def test_the_fetch_tasks_go_largest_partner_first_through_the_comtrade_pool(monkeypatch):
    """Mexico ($534.9 billion in 2025), Canada ($383.0 billion), China ($308.4 billion), Taiwan, Vietnam, Germany,
    Japan, Ireland, Korea, Switzerland: the first ten of the IMF's 2025 figures (data/imf/us_imports.csv)."""
    for name in ("TRADE_PARTNERS", "TRADE_TOP_N"):
        monkeypatch.delenv(name, raising=False)
    dag = load()
    fetches = sorted((t for t in dag.tasks if t.task_id.startswith("fetch_")), key=lambda t: -t.priority_weight)
    order = [t.task_id[6:] for t in fetches]
    assert order[:10] == ["MEX", "CAN", "CHN", "TWN", "VNM", "DEU", "JPN", "IRL", "KOR", "CHE"]
    ranked = [p for p in imf_order() if p in order]
    assert order[:len(ranked)] == ranked
    # 234 distinct weights, 234 for Mexico down to 1; the partners without an IMF figure come last.
    assert [t.priority_weight for t in fetches] == list(range(234, 0, -1))
    assert {type(t.weight_rule).__name__ for t in fetches} == {"_AbsolutePriorityWeightStrategy"}
    assert {t.pool for t in fetches} == {"comtrade"} and dag.get_task("merge").pool != "comtrade"


def test_trade_top_n_and_trade_partners_choose_the_partners_fetched(monkeypatch):
    monkeypatch.setenv("TRADE_TOP_N", "40")
    monkeypatch.delenv("TRADE_PARTNERS", raising=False)
    dag = load()
    fetches = sorted((t for t in dag.tasks if t.task_id.startswith("fetch_")), key=lambda t: -t.priority_weight)
    assert [t.task_id[6:] for t in fetches] == imf_order()[:40]
    assert fetches[-1].task_id == "fetch_ECU" and fetches[0].priority_weight == 40
    # Both: the top three and Ireland (8th), still in import order.
    monkeypatch.setenv("TRADE_TOP_N", "3")
    monkeypatch.setenv("TRADE_PARTNERS", "irl")
    dag = load()
    fetches = sorted((t for t in dag.tasks if t.task_id.startswith("fetch_")), key=lambda t: -t.priority_weight)
    assert [t.task_id for t in fetches] == ["fetch_MEX", "fetch_CAN", "fetch_CHN", "fetch_IRL"]
    # Every partner is still merged, so the stored files of the others are kept.
    assert dag.get_task("merge").python_callable.__globals__["PARTNERS"][0] == ("ABW", 533)


TRADE_VARIABLES = ("TRADE_PAUSE", "TRADE_RETRIES", "TRADE_RETRY_DELAY", "TRADE_MAX_RETRY_DELAY", "TRADE_CACHE_DIR",
                   "TRADE_PARTNERS", "TRADE_TOP_N")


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
    = 7 tries, 7 calls. VIR: no Comtrade code, so it fails at once without a retry and makes no call. Then
    chapter_99 for CAN, the one partner in: refused once, answered at the second try, 2 calls; and the totals of
    every partner, answered at once, 1 call. 12 calls. The Census totals step aside for this copy of data/, so
    the reconciliation has no Census file and steps aside too, and the report runs without it."""
    data = tmp_path / "data"
    (data / "hts").mkdir(parents=True)
    (data / "comtrade").mkdir()
    (data / "hts" / "chapters.jsonl").write_text('{"htsno": "0101.21.00"}\n{"htsno": "0709.99.10"}\n')
    (data / "comtrade" / "partner_codes.csv").write_text(
        "iso3,partner_code,comtrade_name\nCAN,124,Canada\nMEX,484,Mexico\nVIR,,\n")
    calls, refusals = [], {"124": 1, "484": 99, "99": 1}

    def comtrade(address, **kwargs):
        calls.append(address)
        if address.endswith("cmdCode=TOTAL"):
            return TOTALS
        code = "99" if address.endswith("cmdCode=99") else address.split("partnerCode=")[1].split("&")[0]
        if refusals[code]:
            refusals[code] -= 1
            raise http.FetchError(THROTTLED)
        return CHAPTER99 if code == "99" else ANSWER

    monkeypatch.setattr(http, "get_text", comtrade)
    # The twelve Schedules from the fake CTS, staged in this test's own folder; the merge writes the copy's files.
    fake_cts(monkeypatch)
    monkeypatch.setenv("BOUND_CACHE_DIR", str(tmp_path / "bound_cache"))
    monkeypatch.setenv("CTS_PAUSE", "0")
    dag = load(monkeypatch, data)
    histories = []
    for task in dag.tasks:
        task.retry_delay = task.max_retry_delay = datetime.timedelta(0)
        if task.task_id.startswith("fetch_") or task.task_id in ("chapter_99", "totals"):
            task.op_kwargs = dict(task.op_kwargs, pause=0)
    # The dbt step is tested in test_history.py; here it only has to come last.
    dag.get_task("history").python_callable = lambda: histories.append("ran")

    run = dag.test()
    tries = {ti.task_id: (ti.state, ti.try_number) for ti in run.get_task_instances()}
    assert tries == {"fetch_CAN": ("success", 2), "fetch_MEX": ("failed", 7), "fetch_VIR": ("failed", 1),
                     "merge": ("success", 1), "manifest": ("success", 1), "history": ("success", 1),
                     # The Spark job reads the repository's data/, never a TRADE_DATA_DIR copy, so it steps aside.
                     "shares": ("skipped", 1), "chapter_99": ("success", 2), "report": ("success", 1),
                     # So does the Census task, and the history runs all the same.
                     "census_hts10": ("skipped", 1), "census_claims": ("skipped", 1),
                     "census_hts10_all": ("skipped", 1),
                     # Its upstream tasks stepped aside, so Airflow skips the claims of every chapter without a try.
                     "census_claims_all": ("skipped", 0),
                     "census_charges": ("skipped", 1), "census_quota_monthly": ("skipped", 1),
                     "census_quota_year": ("skipped", 1),
                     "wto_notifications": ("skipped", 1), "eurostat_cn8": ("skipped", 1),
                     # The twelve Schedules (one entry here for the twelve mapped instances) and their merge work on
                     # the copy; the Spark job and the mart after them step aside like the Census tasks.
                     "bound_schedule": ("success", 1), "bound_merge": ("success", 1),
                     "bound_unit_aves": ("skipped", 1), "bound_lines": ("skipped", 0),
                     "census_exports_sb8": ("skipped", 1),
                     "totals": ("success", 1), "census_totals": ("skipped", 1),
                     "reconcile": ("skipped", 1)}
    assert len(calls) == 12 and histories == ["ran"]
    assert len(rows(data / "wto" / "bound_lines.csv")) == 24 and rows(data / "wto" / "bound_gaps.csv") == []
    # Of the five areas in the answer, the copy's partner list names Canada; code 0 is the world.
    assert rows(data / "comtrade" / "totals.csv") == [
        {"partner": "CAN", "partner_code": "124", "year": "2023", "cif_usd": "429604898391", "fob_usd": "419506270922"},
        {"partner": "WLD", "partner_code": "0", "year": "2023", "cif_usd": "3168471121076", "fob_usd": "3080052528515"}]
    assert rows(data / "comtrade" / "chapter99.csv") == [
        {"partner": "CAN", "partner_code": "124", "year": "2023", "chapter99_usd": "6702042016", "reason": ""}]
    # From tests/data/comtrade_answer.json: 797 purebred breeding horses (unit code 5, a count) weighing
    # 48,389.854 kg, and 4,157,228 kg of other vegetables (unit code 8, kilograms, so quantity equals weight).
    assert rows(data / "comtrade" / "us_imports_hs6.csv") == [
        {"partner": "CAN", "year": "2023", "hs6": "010121", "value_usd": "3798129",
         "net_wgt_kg": "48389.854", "qty": "797", "qty_unit_code": "5"},
        {"partner": "CAN", "year": "2023", "hs6": "070999", "value_usd": "8301967",
         "net_wgt_kg": "4157228", "qty": "4157228", "qty_unit_code": "8"}]
    assert rows(data / "comtrade" / "gaps.csv") == [
        # Refused at all 7 tries, so the reason says the preview turned it away, not that it has no trade.
        {"partner": "MEX", "partner_code": "484", "reason": THROTTLED + "; the preview refused every retry of the run "
                                                                       "(it throttles calls from one machine)"},
        {"partner": "VIR", "partner_code": "", "reason": "Comtrade's reference list has no current partner code for VIR"}]
    # No IMF figures in this copy of data/, so the report has Canada's two codes and says why there is no share.
    assert rows(data / "comtrade" / "coverage_report.csv") == [
        {**dict.fromkeys(trade_refresh.REPORT_FIELDS, ""), "partner": "CAN", "year": "2023", "codes": "2",
         "comtrade_usd": "12100096", "chapter99_usd": "6702042016", "note": "the IMF has no figure for 2023"}]


def test_compose_keeps_census_zips_in_a_volume_the_image_owns():
    """The Census tasks read monthly zips of about 300 MB into .cache/census: docker compose keeps them in the named
    volume census-cache, and the image creates that folder for its user, whose ownership a new volume copies."""
    compose = (ROOT / "docker-compose.yml").read_text()
    assert "census-cache:/opt/tariffatlas/.cache/census" in compose and "\n  census-cache:\n" in compose
    assert "/opt/tariffatlas/.cache/census" in (ROOT / "airflow" / "Dockerfile").read_text()


def test_both_images_carry_the_claims_by_line_of_every_chapter():
    """The Airflow image copies the Spark job usmca_claims_hts10, the dbt model and tests of the claims of every chapter
    by line and the DAG task that runs them; the app image copies data/, the Spark file among it; and .dockerignore
    leaves none of them out."""
    airflow = (ROOT / "airflow" / "Dockerfile").read_text()
    app = (ROOT / "Dockerfile").read_text()
    ignored = [line.strip() for line in (ROOT / ".dockerignore").read_text().splitlines() if line.strip()]
    for copied, path in (("COPY tariffatlas/ tariffatlas/", "tariffatlas/spark/usmca_claims_hts10.py"),
                         ("COPY warehouse/ warehouse/", "warehouse/models/marts/usmca_claims_monthly_hts10_all.sql"),
                         ("COPY warehouse/ warehouse/", "warehouse/tests/usmca_claims_hts10_all_match_the_spark_job.sql"),
                         ("COPY airflow/dags/ airflow/dags/", "airflow/dags/refresh_trade.py")):
        assert copied in airflow and (ROOT / path).is_file(), path
        assert not any(path == i or path.startswith(i.rstrip("/") + "/") for i in ignored), path
    assert "COPY data/ data/" in app and (ROOT / "data" / "census" / "usmca_claims_hts10_all.csv").is_file()
    assert not any("data/census".startswith(i.rstrip("/")) for i in ignored)
    assert "census_claims_all" in (ROOT / "airflow" / "dags" / "refresh_trade.py").read_text()
    assert "census_claims_all" in (ROOT / "docker-compose.yml").read_text()

