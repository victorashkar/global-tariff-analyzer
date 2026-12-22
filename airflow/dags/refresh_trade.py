"""US imports by 6-digit code for every partner, as an Airflow DAG.

    fetch_<ISO3> (one task per partner, largest US imports first) -> merge -> manifest -> history -> shares -> report
                                                                       merge -> chapter_99 ----> reconcile -> report
                                                                       merge -> totals --------> reconcile
    census_totals ----------------------------------------------------------------------> reconcile
    census_hts10 ----------------------------------------------------------------------> history
    census_claims ---------------------------------------------------------------------> history
    census_hts10_all, census_claims --> census_claims_all ------------------------------------> history
    census_charges --------------------------------------------------------------------> history
    census_quota_monthly --------------------------------------------------------------> history
    census_quota_year -----------------------------------------------------------------> history
    wto_notifications -----------------------------------------------------------------> history
    eurostat_cn8 ----------------------------------------------------------------------> history
    wto_notifications, eurostat_cn8 --> census_exports_sb8 ---------------------------------> history
    bound_schedule[<member>] (one mapped task per WTO Schedule) --> bound_merge --> bound_unit_aves --> bound_lines
                                                                                                    --> history

Why one task per partner: the Comtrade preview has no key and throttles hard (HTTP 429, then 403 for some
minutes). As one loop, the first long refusal would stop every partner after it. As separate tasks, a refused
partner fails alone, Airflow waits longer before each retry (2, 4, 8, 16, 30 and 30 minutes), and the next
partner starts in the meantime. Every Comtrade answer is kept in .cache/comtrade, so a retry, or a rerun of
the whole DAG, only asks for the batches still missing.

`merge` runs once every fetch task has finished, whether it succeeded or not (trigger rule all_done): a
partner that failed every retry is written to data/comtrade/gaps.csv with the reason of its last try. Then
`manifest` records partners asked, partners got and gaps in data/manifest.json, and `history` runs the dbt
project in warehouse/ (scripts/warehouse.py). Last, `shares` runs the PySpark jobs of tariffatlas/spark/ (covered
shares, ordinary rates and their ad valorem equivalents by group, from every partner file, then the exclusive parts
of every set of product lists from the files `history` has just written to data/list_sets/); it needs Java 17 or 21, which the Docker
image of airflow/Dockerfile has. It reads the repository's data/, so it is skipped when TRADE_DATA_DIR
points elsewhere. `report` then writes data/comtrade/coverage_report.csv: for each partner, the share of the US
imports the IMF records from it that its Comtrade codes add up to, and how much of the shortfall Comtrade's chapter
99 ("commodities not specified according to kind") accounts for, flagged when the codes and chapter 99 together,
scaled from CIF to FOB (each code by its own ratio from data/comtrade/freight_by_code.csv, which `shares` writes,
chapter 99 by the partner's ratio from data/comtrade/valuation_basis.csv, which `reconcile` writes), still differ
from the IMF total by more than 5%; the flag at CIF is kept beside it.

`census_hts10` downloads Census's December 2025 U.S. Imports of Merchandise file (about 300 MB, kept in
.cache/census, so a rerun reads it from there), writes every country's 10-digit lines of chapters 44, 87 and 94
and their 6-digit totals (scripts/refresh.py census_hts10), and builds the dbt models that take passenger vehicles
and wood products out of the country-wide scenarios (+vehicles_wood_off_lists, with stg_census_hs6) with their
tests in a scratch database, so a file whose 10-digit lines do not add up to its 6-digit totals fails here, before
`history` records anything. Like `shares`, it writes the repository's data/ and steps aside for a TRADE_DATA_DIR
copy; `history` then runs all the same (trigger rule none_failed).

`census_charges` reads Census's December 2023 and 2025 files (the same cache) for every country's general imports by
10-digit line at customs value, import charges and CIF value (scripts/refresh.py census_charges), and builds the dbt
mart freight_by_code with everything upstream and its tests in a scratch database (+freight_by_code, and the test
census_charges_add_up_to_country_totals, which also reads Census's country totals), so a file whose
codes do not add up to each country's Census total within a dollar, or a ratio outside 0 to 1, fails here, before
`history` records anything. `shares` then gives each partner and 6-digit code its own FOB / CIF (the Spark job
freight_by_code, before the ordinary rates and the AVEs that read it), and `report` scales each code by it. It steps
aside for a TRADE_DATA_DIR copy like census_hts10.

`census_quota_monthly` reads every monthly Census file of 2025 (the same cache) for the UK's imports of the lines
under the twelve subheadings of the car quota of note 33(i), month by month with the number of vehicles
(scripts/refresh.py census_quota_monthly), and builds the dbt mart quota_fill_monthly and int_list_quotas with
everything upstream and their tests in a scratch database, so a quarter that takes more than 25,000 cars plus what is
carried into it, a year beyond 100,000, or months that do not add up to the December file's year line by line fail
here, before `history` records the within share the country page charges at 7.5 points. It steps aside for a
TRADE_DATA_DIR copy like census_hts10.

`census_quota_year` reads every monthly Census file of 2026 that Census has published (the same cache; the latest
found by looking back from last month) for the same lines, the quota's own year, with the UK's totals by 6-digit code
and month read in the same pass (scripts/refresh.py census_quota_year), and builds quota_fill_monthly and
int_list_quotas with everything upstream and the test quota_year_lines_add_up_to_census_hs6 in a scratch database, so a
month whose 10-digit lines do not add up to its 6-digit totals to the dollar fails here, before `history` records the
within share. quota_fill_monthly fills 2026 with these months and takes 2025's only for the months not yet published.
It steps aside for a TRADE_DATA_DIR copy like census_hts10.

`census_claims` fetches each month Census has published since the last one stored, for Canada and Mexico: the
6-digit file by program and rate provision (scripts/refresh.py census) and the same month by 10-digit number in
the 13 chapters where the car, wood, steel and aluminum derivative and truck lists name lines of 8 and 10 digits
(census.CLAIM_CHAPTERS: 40, 44, 70, 72, 73, 74, 76, 83, 84, 85, 87, 90 and 94; census_monthly_hts10), both from the
one monthly zip in .cache/census. Before reading anything it checks that the stored lists name their 8- and
10-digit lines in those chapters alone, so a list amended to reach another chapter stops the task instead of
leaving that chapter's codes split evenly over their subheadings. It then builds the
two USMCA claims marts with everything upstream of them and their tests in a scratch database
(+usmca_claimed_share +usmca_claimed_share_recent, which takes in the incremental models usmca_claims_monthly and
usmca_claims_monthly_hts10), so a month whose 10-digit lines do not add up to its 6-digit file to the dollar fails
here, before `history` records it. It steps aside for a TRADE_DATA_DIR copy like census_hts10.

`census_hts10_all` reads the same monthly zips by 10-digit number in every chapter (01 to 97) for Canada and Mexico,
the latest 12 months only (scripts/refresh.py census_hts10_all; a month that leaves the window is deleted), and builds
note52_covered_shares with everything upstream of it and its tests in a scratch database, so a month whose lines do
not add up to its 6-digit file to the dollar (hts10_all_lines_add_up_to_census_hs6) fails here, before `history`
records it. `shares` then runs the Spark step covered_shares_hts10 on the same files, which measures note 52's
covered shares line by line in every chapter. The zips sit in .cache/census, a named volume of its own in docker
compose (census-cache), so a rerun or a restarted container reads them from there instead of downloading 300 MB a
month again. It steps aside for a TRADE_DATA_DIR copy like census_hts10.

`census_claims_all` runs after `census_hts10_all` and `census_claims`: the Spark job usmca_claims_hts10 sums the same
files by month and 10-digit line (data/census/usmca_claims_hts10_all.csv), then a dbt build of the two USMCA claims
marts with everything upstream, the incremental model usmca_claims_monthly_hts10_all among them, and the Spark file's
staging model, in a scratch database. A month whose lines do not add up to the 6-digit claims to the dollar
(usmca_claims_hts10_all_add_up_to_hs6), or a line where Spark and dbt differ by more than a cent
(usmca_claims_hts10_all_match_the_spark_job), fails here, before `history` records it. It needs Java 17 or 21, as
`shares` does, and steps aside for a TRADE_DATA_DIR copy like census_hts10.

`wto_notifications` reads the notices partners have filed with the WTO since 2025 proposing to suspend concessions
against US goods (Article 12.5 of the Agreement on Safeguards), each from its PDF on docs.wto.org, and asks Comtrade
for US exports by 6-digit code to every place a notice with a product list taxes (scripts/refresh.py
wto_notifications; in the `comtrade` pool, with the fetch tasks' retries, since it calls the same address). It then
builds the mart partner_measures_on_us with everything upstream and its tests in a scratch database
(+partner_measures_on_us), so a listed code that is not a real HS code, or a covered share outside 0 to 100%, fails
here, before `history` records it. It steps aside for a TRADE_DATA_DIR copy like census_hts10.

`eurostat_cn8` asks Eurostat's Comext for each EU member's imports from the US by 8-digit CN line in the year the
measures are scored on (scripts/refresh.py eurostat_cn8; one call a member to ec.europa.eu, outside the comtrade pool,
retried twice), and builds partner_measures_on_us with everything upstream and its tests in a scratch database
(+partner_measures_on_us), so a member's lines that hold more euros for a listed code than the code has, or exact
listed dollars above the 6-digit match, fail here, before `history` records the EU's line-by-line share. A member that
cannot be read stops the task before the stored file is written over. It steps aside for a TRADE_DATA_DIR copy like
census_hts10.

`census_exports_sb8` reads US exports to each EU member by 8-digit Schedule B line from Census's December export file
(scripts/refresh.py census_exports_sb8; one zip of about 150 MB from census.gov, kept in .cache/census, outside the
comtrade pool, retried twice) and writes the dbt seed schedule_b_cn_lines from the stored notice lines and CN lines,
so it runs after wto_notifications and eurostat_cn8 have written theirs, whether they succeeded or not (all_done: a
failed fetch leaves the stored file as it was). It then builds partner_measures_on_us with everything upstream and
stg_census_exports_hs6 (+partner_measures_on_us stg_census_exports_hs6), so that Schedule B lines that do not add up
to Census's 6-digit totals to the dollar, a Schedule B line of a seeded code missing from the seed, or a US-side share
above the 6-digit match fail here, before `history` records them. It steps aside for a TRADE_DATA_DIR copy like
census_hts10.

`bound_schedule` is one task per WTO Schedule of tariffatlas/bound_refresh.SCHEDULES (twelve), mapped over the
Schedules with expand(), each labelled by the member's name in the CTS address. Each reads the final bound duty of
every tariff line of its Schedule from the WTO's Consolidated Tariff Schedules (ttd.wto.org's pages, 25 rows a call,
each call kept in <BOUND_CACHE_DIR>/cts) and the HS edition its page names, and stages both in
<BOUND_CACHE_DIR>/bound_schedules (bound_refresh.fetch_schedule). The tasks share the one-slot pool `cts` (CTS_POOL),
so only one asks ttd.wto.org at a time, each pausing CTS_PAUSE seconds (1) between its own calls; a refused or broken
call fails the try and Airflow retries it with the fetch tasks' doubling wait (TRADE_RETRIES, TRADE_RETRY_DELAY,
TRADE_MAX_RETRY_DELAY), the retry asking only for the pages not cached yet; a Schedule with no line at all fails at
once, without retries. A Schedule staged already costs no call, so a rerun asks only for the Schedules missing.
`bound_merge` runs once every Schedule's task has finished, whatever became of it (trigger rule all_done), and writes
data/wto/bound_lines.csv, bound_editions.csv and bound_places.csv only when every Schedule asked for came in;
otherwise it lists each missing one with its reason in data/wto/bound_gaps.csv (as data/comtrade/gaps.csv does for
Comtrade), keeps the stored files as they were and fails, so `bound_lines` and `history` do not run on them.
`bound_unit_aves` comes next: it asks Comtrade for US exports by code to the places whose Schedule binds duties per
100 kg (Switzerland) with their net weights and Comtrade's flag for an estimated weight (the same calls `bound_lines`
makes, so they come from the answer cache once one of the two has run; in the comtrade pool, with the fetch tasks'
retries) and the IMF for the year's exchange rate, runs the PySpark job bound_unit_aves (each line's ad valorem
equivalent, tariffatlas/bound_unit_aves.py) and builds the model int_bound_unit_aves with everything upstream and its
tests (+int_bound_unit_aves stg_bound_unit_aves_spark), so a model that disagrees with the Spark file by more than a
cent, or a converted line that is not its stored CTS row, fails here. It steps aside for a TRADE_DATA_DIR copy.
`bound_lines` then asks Comtrade for US exports by code to the places the Schedules bind (so it is in the comtrade
pool, with the fetch tasks' retries), runs the PySpark job bound_rates on them, and builds the mart
bound_rates_by_group with everything upstream and its tests in a scratch database (+bound_rates_by_group), so a mart
that disagrees with the Spark job, or groups that do not add up, fail here, before `history` records them. It steps
aside for a TRADE_DATA_DIR copy like census_hts10; the two steps before it work on the copy.

`chapter_99` asks Comtrade for each partner that came in for its chapter 99 total, one call a partner, largest
first, in the same pool and answer cache as the fetch tasks and with their retries: a refusal fails the try (the
file data/comtrade/chapter99.csv is written with what came in so far) and the retry asks only from the refused
partner on. `report` runs once both branches are done, whatever happened to them (trigger rule all_done): it
reads only stored files, and a partner without a chapter 99 figure is flagged on its codes alone, with a note.

`totals` asks Comtrade once for every partner's total over all goods at CIF and at FOB (data/comtrade/totals.csv),
in the same pool and with the same retries. `census_totals` reads each country's 2023 and 2025 totals on every
basis from Census's December files (data/census/country_totals.csv; steps aside for a TRADE_DATA_DIR copy, like
census_hts10). `reconcile` then builds the dbt mart comtrade_imf_reconciliation and the model int_valuation_basis
with their tests and writes them to data/comtrade/comtrade_imf_reconciliation.csv and valuation_basis.csv: seven
bridges from each partner's IMF total to its Comtrade codes, and each partner's FOB / CIF over all goods, so that
`report` can set the codes against the IMF at the same valuation and give a flagged partner's reason in dollars
instead of saying only that the two differ. It
runs whatever happened to its three inputs (trigger rule all_done) and steps aside when a file it reads is not
stored; the report then says that no reconciliation is stored.

Order: each fetch task's priority_weight is its partner's place in the IMF's US imports of 2025
(data/imf/us_imports.csv), largest first, so a run stopped midway has already fetched the partners that matter
most. Every fetch task is in the Airflow pool `comtrade` (POOL), which has one slot: the throttle counts calls
from one machine, so no two tasks ask Comtrade at once even if another DAG run or a manual task test starts. The
pool must exist before a run (`airflow pools set comtrade 1 ...`, and `cts` for bound_schedule; the Docker image creates both); max_active_tasks=1
stays as a second guard.

The steps themselves are plain Python in tariffatlas/trade_refresh.py; `python scripts/refresh.py comtrade`
runs them in order without Airflow. Environment variables, read when the DAG is parsed:
TRADE_PARTNERS=CAN,MEX,CHN fetches only those partners (the merge keeps the others' stored CSVs), TRADE_TOP_N=40
the 40 largest by 2025 US imports (both together: the union; neither: every partner), TRADE_DATA_DIR
points at a copy of data/ and TRADE_CACHE_DIR at another answer cache (default .cache/comtrade). TRADE_PAUSE
(seconds between calls, 5), TRADE_RETRIES (6), TRADE_RETRY_DELAY (120 s) and TRADE_MAX_RETRY_DELAY (1800 s) set
the throttle pause and the retry waits; unset, they keep those values (trade_refresh.settings).
"""
import datetime
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for folder in (ROOT, ROOT / "scripts"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

from airflow.exceptions import AirflowFailException, AirflowSkipException    # noqa: E402
from airflow.providers.standard.operators.python import PythonOperator      # noqa: E402
from airflow.sdk import DAG                                                  # noqa: E402

from tariffatlas import bound_refresh, trade_refresh                         # noqa: E402

DATA = Path(os.environ.get("TRADE_DATA_DIR") or ROOT / "data")
SETTINGS = trade_refresh.settings(os.environ, ROOT)
CACHE = SETTINGS["cache"]
# The Airflow pool of the fetch tasks: one slot, one caller of the Comtrade address at a time.
POOL = "comtrade"
# Every partner is asked for and merged; TRADE_PARTNERS and TRADE_TOP_N only limit which ones are fetched in this
# run, so the stored CSVs of the others are kept and the ones never fetched are listed as gaps.
PARTNERS = trade_refresh.partners(DATA)
IMPORTS = trade_refresh.recorded(DATA, trade_refresh.RANK_YEAR)
FETCHED = trade_refresh.choose(PARTNERS, IMPORTS, os.environ)
# The WTO Schedules: the CTS pages one file a call in <BOUND_CACHE_DIR>/cts, each Schedule staged in
# <BOUND_CACHE_DIR>/bound_schedules, one caller of ttd.wto.org at a time (pool `cts`), CTS_PAUSE seconds between calls.
BOUND_CACHE = Path(os.environ.get("BOUND_CACHE_DIR") or ROOT / ".cache")
CTS_POOL = "cts"
CTS_PAUSE = float(os.environ.get("CTS_PAUSE") or 1.0)


def fetch(iso3, code, pause=trade_refresh.PAUSE):
    """One partner. A refusal (Refused) fails the try, and Airflow retries it; an answer that waiting will
    not change (Unusable, such as a partner without a Comtrade code) fails the task at once, without retries."""
    try:
        return trade_refresh.fetch_partner(iso3, code, DATA, cache=CACHE, pause=pause)
    except trade_refresh.Unusable as exc:
        raise AirflowFailException(str(exc))


def merge():
    rows, got, gaps = trade_refresh.merge(DATA, PARTNERS)
    return {"rows": rows, "got": got, "gaps": gaps}


def manifest(ti):
    merged = ti.xcom_pull(task_ids="merge")
    codes = len(trade_refresh.codes_asked(DATA))
    return trade_refresh.record_manifest(DATA, PARTNERS, merged["got"], merged["gaps"], merged["rows"], codes)


def history():
    import warehouse
    changes = warehouse.record(data_dir=DATA)
    return len(changes)


def shares():
    """The Spark jobs over every partner file: covered shares, ordinary rates and their ad valorem equivalents
    by product group, then the parts of every set of lists (list_sets reads what `history`, the dbt build, wrote)."""
    if DATA.resolve() != (ROOT / "data").resolve():
        raise AirflowSkipException("the Spark job reads %s, not TRADE_DATA_DIR" % (ROOT / "data"))
    from tariffatlas import spark
    spark.run_all()


def census_hts10():
    """The Census 10-digit lines of chapters 44, 87 and 94, then a dbt build of the models that read them."""
    if DATA.resolve() != (ROOT / "data").resolve():
        raise AirflowSkipException("the Census file is written to %s, not TRADE_DATA_DIR" % (ROOT / "data"))
    import refresh
    import warehouse
    lines = refresh.refresh_census_hts10()
    return {"lines": lines, "built": warehouse.build_models("+vehicles_wood_off_lists stg_census_hs6")}


def census_charges():
    """Census's import charges by country and 10-digit line for 2023 and 2025, then a dbt build of freight_by_code
    and every model and test upstream of it."""
    if DATA.resolve() != (ROOT / "data").resolve():
        raise AirflowSkipException("the Census file is written to %s, not TRADE_DATA_DIR" % (ROOT / "data"))
    import refresh
    import warehouse
    rows = refresh.refresh_census_charges()
    return {"lines": len(rows), "built": warehouse.build_models("+freight_by_code census_charges_add_up_to_country_totals")}


def census_quota_monthly():
    """The UK's cars under the quota's subheadings month by month through 2025, then a dbt build of quota_fill_monthly
    and int_list_quotas with every model and test upstream of them."""
    if DATA.resolve() != (ROOT / "data").resolve():
        raise AirflowSkipException("the Census file is written to %s, not TRADE_DATA_DIR" % (ROOT / "data"))
    import refresh
    import warehouse
    rows = refresh.refresh_census_quota_monthly()
    return {"rows": len(rows), "built": warehouse.build_models(
        "+quota_fill_monthly +int_list_quotas quota_months_add_up_to_the_year")}


# The dbt selection census_quota_year builds: the fill with everything upstream of it, and the test that holds the
# year's 10-digit lines to the 6-digit totals.
QUOTA_YEAR_SELECTOR = "+quota_fill_monthly +int_list_quotas quota_year_lines_add_up_to_census_hs6"


def census_quota_year():
    """The UK's cars under the quota's subheadings month by month of 2026 through the latest month Census has
    published, then a dbt build of quota_fill_monthly and int_list_quotas with every model upstream and the test that
    holds the lines to the 6-digit totals."""
    if DATA.resolve() != (ROOT / "data").resolve():
        raise AirflowSkipException("the Census files are written to %s, not TRADE_DATA_DIR" % (ROOT / "data"))
    import refresh
    import warehouse
    rows = refresh.refresh_census_quota_year()
    return {"rows": len(rows), "built": warehouse.build_models(QUOTA_YEAR_SELECTOR)}


def census_claims():
    """The months Census has published since the last stored, by 6-digit code and by 10-digit number (the chapters
    of census.CLAIM_CHAPTERS, checked against the stored lists first), then a dbt build of the USMCA claims marts and
    every model and test upstream of them."""
    if DATA.resolve() != (ROOT / "data").resolve():
        raise AirflowSkipException("the Census files are written to %s, not TRADE_DATA_DIR" % (ROOT / "data"))
    import refresh
    import warehouse
    chapters = refresh.check_claim_chapters()
    refresh.refresh_census()
    files = refresh.refresh_census_monthly_hts10()
    return {"months": len(files), "chapters": list(chapters),
            "built": warehouse.build_models("+usmca_claimed_share +usmca_claimed_share_recent")}


def census_hts10_all():
    """The latest 12 months by 10-digit number in every chapter, then a dbt build of note52_covered_shares and every
    model and test upstream of it, with the test that holds the lines to the 6-digit files."""
    if DATA.resolve() != (ROOT / "data").resolve():
        raise AirflowSkipException("the Census files are written to %s, not TRADE_DATA_DIR" % (ROOT / "data"))
    import refresh
    import warehouse
    files = refresh.refresh_census_hts10_all()
    return {"months": len(files), "built": warehouse.build_models(
        "+note52_covered_shares hts10_all_lines_add_up_to_census_hs6")}


# The dbt selection census_claims_all builds: both claims marts with everything upstream (the incremental model of
# every chapter's lines among them) and the Spark file's staging model, so that the tests holding the lines to the
# 6-digit claims and to the Spark sums run with them.
CLAIMS_ALL_SELECTOR = "+usmca_claimed_share +usmca_claimed_share_recent stg_usmca_claims_hts10_spark"


def census_claims_all():
    """The Spark job usmca_claims_hts10 over the latest 12 months of every chapter by 10-digit line, then a dbt build
    of the USMCA claims marts, the incremental model of those lines and the tests that hold them to the 6-digit claims
    and to the Spark sums."""
    if DATA.resolve() != (ROOT / "data").resolve():
        raise AirflowSkipException("the Spark job reads %s, not TRADE_DATA_DIR" % (ROOT / "data"))
    import warehouse
    from tariffatlas.spark import covered_shares, usmca_claims_hts10
    from tariffatlas.store import Store
    spark = covered_shares.session("usmca_claims_hts10")
    try:
        summed = usmca_claims_hts10.run(spark, Store(), ROOT / "data")
    finally:
        spark.stop()
    return {"spark": summed, "built": warehouse.build_models(CLAIMS_ALL_SELECTOR)}


def wto_notifications():
    """The WTO notices against US goods and US exports by code to the places they tax, then a dbt build of the mart
    partner_measures_on_us and every model and test upstream of it."""
    if DATA.resolve() != (ROOT / "data").resolve():
        raise AirflowSkipException("the WTO notices are written to %s, not TRADE_DATA_DIR" % (ROOT / "data"))
    import refresh
    import warehouse
    refresh.refresh_wto_notifications()
    return {"built": warehouse.build_models("+partner_measures_on_us")}


def eurostat_cn8():
    """Each EU member's imports from the US by 8-digit CN line (Eurostat's Comext), then a dbt build of the mart
    partner_measures_on_us and every model and test upstream of it."""
    if DATA.resolve() != (ROOT / "data").resolve():
        raise AirflowSkipException("the CN lines are written to %s, not TRADE_DATA_DIR" % (ROOT / "data"))
    import refresh
    import warehouse
    refresh.refresh_eurostat_cn8()
    return {"built": warehouse.build_models("+partner_measures_on_us")}


def census_exports_sb8():
    """US exports to each EU member by 8-digit Schedule B line and the seed schedule_b_cn_lines (Census's December
    export file), then a dbt build of partner_measures_on_us with everything upstream and the 6-digit totals."""
    if DATA.resolve() != (ROOT / "data").resolve():
        raise AirflowSkipException("the Schedule B lines are written to %s, not TRADE_DATA_DIR" % (ROOT / "data"))
    import refresh
    import warehouse
    refresh.refresh_census_exports_sb8()
    return {"built": warehouse.build_models("+partner_measures_on_us stg_census_exports_hs6")}


def bound_schedule(member, pause=1.0):
    """One WTO Schedule, staged. A failed call fails the try and Airflow retries it; a Schedule the CTS gives no line
    for (EmptySchedule) fails the task at once, without retries."""
    try:
        count = bound_refresh.fetch_schedule(member, BOUND_CACHE / "bound_schedules", cache=BOUND_CACHE / "cts",
                                             pause=pause)
    except bound_refresh.EmptySchedule as exc:
        raise AirflowFailException(str(exc))
    return {"schedule": bound_refresh.SCHEDULES[member][0], "lines": count}


def bound_merge():
    """Every staged Schedule into data/wto/bound_lines.csv, or, when one is missing, its reason in bound_gaps.csv and
    the stored files kept: then the task fails without retries, since only the Schedules' own retries can help."""
    try:
        rows, editions = bound_refresh.merge(DATA, BOUND_CACHE / "bound_schedules")
    except bound_refresh.Incomplete as exc:
        raise AirflowFailException(str(exc))
    return {"lines": len(rows), "editions": {r["schedule"]: r["hs_edition"] for r in editions}}


def bound_unit_aves():
    """US exports by code with their net weights to the places whose Schedule binds duties per 100 kg, the IMF's
    exchange rate and the PySpark job bound_unit_aves, then a dbt build of int_bound_unit_aves with everything
    upstream, the Spark file's staging model and the tests that hold them together."""
    if DATA.resolve() != (ROOT / "data").resolve():
        raise AirflowSkipException("the unit values are written to %s, not TRADE_DATA_DIR" % (ROOT / "data"))
    import refresh
    import warehouse
    refresh.refresh_bound_unit_aves()
    return {"built": warehouse.build_models("+int_bound_unit_aves stg_bound_unit_aves_spark")}


def bound_lines():
    """US exports by code to the places the merged Schedules bind, and the PySpark job bound_rates, then a dbt build
    of the mart bound_rates_by_group and every model and test upstream of it."""
    if DATA.resolve() != (ROOT / "data").resolve():
        raise AirflowSkipException("the bound lines are written to %s, not TRADE_DATA_DIR" % (ROOT / "data"))
    import refresh
    import warehouse
    refresh.refresh_bound_rates()
    return {"built": warehouse.build_models("+bound_rates_by_group")}


def chapter_99(ti, pause=trade_refresh.PAUSE):
    """Each partner that came in, largest first: its chapter 99 total. Refused fails the try, and Airflow retries."""
    got = ti.xcom_pull(task_ids="merge")["got"]
    rows = trade_refresh.fetch_chapter99(DATA, trade_refresh.got_in_order(PARTNERS, got, IMPORTS), cache=CACHE,
                                         pause=pause)
    return {"partners": len(rows), "missing": [r["partner"] for r in rows if r["chapter99_usd"] == ""]}


def totals(pause=trade_refresh.PAUSE):
    """Every partner's total over all goods at CIF and at FOB, one call. Refused fails the try, and Airflow retries."""
    rows = trade_refresh.fetch_totals(DATA, cache=CACHE, pause=pause)
    return {"partners": len(rows)}


def census_totals():
    """Each country's 2023 and 2025 imports on every basis from Census's December files (scripts/refresh.py)."""
    if DATA.resolve() != (ROOT / "data").resolve():
        raise AirflowSkipException("the Census file is written to %s, not TRADE_DATA_DIR" % (ROOT / "data"))
    import refresh
    return {"rows": len(refresh.refresh_census_totals())}


# The stored files the reconciliation reads, besides the codes.
RECONCILE_INPUTS = ("imf/us_imports.csv", "comtrade/chapter99.csv", "comtrade/totals.csv", "census/country_totals.csv")


def reconcile():
    """The dbt mart comtrade_imf_reconciliation and the model int_valuation_basis, built and tested, written for
    the report."""
    missing = [name for name in RECONCILE_INPUTS if not (DATA / name).exists()]
    if missing:
        raise AirflowSkipException("not stored: %s" % ", ".join(missing))
    import warehouse
    return warehouse.reconcile(data_dir=DATA)


def report():
    rows = trade_refresh.coverage_report(DATA)
    return {"partners": len(rows), "flagged": [r["partner"] for r in rows if r["flagged"] == "yes"],
            "flagged_cif": [r["partner"] for r in rows if r["flagged_cif"] == "yes"]}


with DAG(
    dag_id="refresh_trade",
    description="US imports by 6-digit code for every partner (UN Comtrade preview), one retrying task each",
    schedule=None,
    start_date=datetime.datetime(2026, 12, 1),
    catchup=False,
    # One partner at a time: the throttle counts calls from this machine, so parallel tasks only meet it sooner.
    max_active_tasks=1,
    max_active_runs=1,
    default_args={"retries": 0},
    tags=["comtrade", "refresh"],
) as dag:
    fetches = [
        PythonOperator(
            task_id="fetch_%s" % iso3,
            python_callable=fetch,
            op_kwargs={"iso3": iso3, "code": code, "pause": SETTINGS["pause"]},
            retries=SETTINGS["retries"],
            retry_delay=datetime.timedelta(seconds=SETTINGS["retry_delay"]),
            retry_exponential_backoff=True,
            max_retry_delay=datetime.timedelta(seconds=SETTINGS["max_retry_delay"]),
            pool=POOL,
            # The largest partner gets the highest weight; "absolute" keeps the weight as given instead of
            # adding the weights of the tasks downstream (merge and the rest, the same for every partner).
            priority_weight=len(FETCHED) - place,
            weight_rule="absolute",
        )
        for place, (iso3, code) in enumerate(FETCHED)
    ]
    merged = PythonOperator(task_id="merge", python_callable=merge, trigger_rule="all_done")
    recorded = PythonOperator(task_id="manifest", python_callable=manifest)
    # After the Census task too, which steps aside for a TRADE_DATA_DIR copy: a skip there must not skip the history.
    dated = PythonOperator(task_id="history", python_callable=history, trigger_rule="none_failed")
    # One download from census.gov, not Comtrade: outside the comtrade pool, and last in line (max_active_tasks=1).
    census_lines = PythonOperator(task_id="census_hts10", python_callable=census_hts10, priority_weight=0,
                                  weight_rule="absolute")
    # The monthly zips come from census.gov too: outside the comtrade pool and last in line, like census_hts10.
    census_claims_task = PythonOperator(task_id="census_claims", python_callable=census_claims, priority_weight=0,
                                        weight_rule="absolute")
    # The same monthly zips, every chapter: outside the comtrade pool and last in line, like census_hts10.
    census_all_lines = PythonOperator(task_id="census_hts10_all", python_callable=census_hts10_all, priority_weight=0,
                                      weight_rule="absolute")
    # Spark and dbt on the files census_hts10_all and census_claims have just written; no download, so no pool.
    claims_all = PythonOperator(task_id="census_claims_all", python_callable=census_claims_all)
    # The December files come from census.gov too: outside the comtrade pool and last in line, like census_hts10.
    census_freight = PythonOperator(task_id="census_charges", python_callable=census_charges, priority_weight=0,
                                    weight_rule="absolute")
    # The monthly files come from census.gov too: outside the comtrade pool and last in line, like census_hts10.
    census_quota = PythonOperator(task_id="census_quota_monthly", python_callable=census_quota_monthly,
                                  priority_weight=0, weight_rule="absolute")
    # And 2026's months, the quota's own year, from the same zips: outside the pool and last in line too.
    census_quota_now = PythonOperator(task_id="census_quota_year", python_callable=census_quota_year,
                                      priority_weight=0, weight_rule="absolute")
    # The notices come from docs.wto.org, the exports from the Comtrade preview: in the pool, with the same retries.
    notified = PythonOperator(
        task_id="wto_notifications",
        python_callable=wto_notifications,
        retries=SETTINGS["retries"],
        retry_delay=datetime.timedelta(seconds=SETTINGS["retry_delay"]),
        retry_exponential_backoff=True,
        max_retry_delay=datetime.timedelta(seconds=SETTINGS["max_retry_delay"]),
        pool=POOL,
        priority_weight=0,
        weight_rule="absolute",
    )
    # One call a member to ec.europa.eu, not Comtrade: outside the comtrade pool, last in line, two retries.
    cn_lines = PythonOperator(task_id="eurostat_cn8", python_callable=eurostat_cn8, retries=2,
                              retry_delay=datetime.timedelta(minutes=5), priority_weight=0, weight_rule="absolute")
    # One zip from census.gov, not Comtrade: outside the pool, after the notices and the CN lines it builds the seed
    # from, whatever became of them.
    sb_lines = PythonOperator(task_id="census_exports_sb8", python_callable=census_exports_sb8, retries=2,
                              retry_delay=datetime.timedelta(minutes=5), priority_weight=0, weight_rule="absolute",
                              trigger_rule="all_done")
    # One task per Schedule, mapped: one caller of ttd.wto.org at a time (pool cts), each with its own pause between
    # calls and the fetch tasks' retries with a doubling wait, so a refused Schedule waits alone and the next goes on.
    schedules = PythonOperator.partial(
        task_id="bound_schedule",
        python_callable=bound_schedule,
        map_index_template="{{ task.op_kwargs['member'] }}",
        retries=SETTINGS["retries"],
        retry_delay=datetime.timedelta(seconds=SETTINGS["retry_delay"]),
        retry_exponential_backoff=True,
        max_retry_delay=datetime.timedelta(seconds=SETTINGS["max_retry_delay"]),
        pool=CTS_POOL,
        priority_weight=0,
        weight_rule="absolute",
    ).expand(op_kwargs=[{"member": member, "pause": CTS_PAUSE} for member in bound_refresh.SCHEDULES])
    # Whatever became of each Schedule: bound_lines.csv is written only when all came in, the gaps listed otherwise.
    bound_merged = PythonOperator(task_id="bound_merge", python_callable=bound_merge, trigger_rule="all_done")
    # The weights come from the Comtrade preview too (the answers bound_lines also reads): the same pool and retries.
    unit_aves = PythonOperator(
        task_id="bound_unit_aves",
        python_callable=bound_unit_aves,
        retries=SETTINGS["retries"],
        retry_delay=datetime.timedelta(seconds=SETTINGS["retry_delay"]),
        retry_exponential_backoff=True,
        max_retry_delay=datetime.timedelta(seconds=SETTINGS["max_retry_delay"]),
        pool=POOL,
        priority_weight=0,
        weight_rule="absolute",
    )
    # The exports come from the Comtrade preview: in the comtrade pool, with the same retries.
    bound = PythonOperator(
        task_id="bound_lines",
        python_callable=bound_lines,
        retries=SETTINGS["retries"],
        retry_delay=datetime.timedelta(seconds=SETTINGS["retry_delay"]),
        retry_exponential_backoff=True,
        max_retry_delay=datetime.timedelta(seconds=SETTINGS["max_retry_delay"]),
        pool=POOL,
        priority_weight=0,
        weight_rule="absolute",
    )
    spark = PythonOperator(task_id="shares", python_callable=shares)
    # One call a partner to the same address, so in the same pool, with the fetch tasks' retries and waits.
    unspecified = PythonOperator(
        task_id="chapter_99",
        python_callable=chapter_99,
        op_kwargs={"pause": SETTINGS["pause"]},
        retries=SETTINGS["retries"],
        retry_delay=datetime.timedelta(seconds=SETTINGS["retry_delay"]),
        retry_exponential_backoff=True,
        max_retry_delay=datetime.timedelta(seconds=SETTINGS["max_retry_delay"]),
        pool=POOL,
    )
    # After the Spark jobs and chapter 99, whatever happened to them (skipped for a TRADE_DATA_DIR copy, or
    # chapter 99 refused to the end): it reads only stored files and says in its notes what was missing.
    whole = PythonOperator(
        task_id="totals",
        python_callable=totals,
        op_kwargs={"pause": SETTINGS["pause"]},
        retries=SETTINGS["retries"],
        retry_delay=datetime.timedelta(seconds=SETTINGS["retry_delay"]),
        retry_exponential_backoff=True,
        max_retry_delay=datetime.timedelta(seconds=SETTINGS["max_retry_delay"]),
        pool=POOL,
    )
    census_whole = PythonOperator(task_id="census_totals", python_callable=census_totals, priority_weight=0,
                                  weight_rule="absolute")
    # After chapter 99, the totals and the Census totals, whatever happened to them: what is stored is reconciled.
    bridged = PythonOperator(task_id="reconcile", python_callable=reconcile, trigger_rule="all_done")
    checked = PythonOperator(task_id="report", python_callable=report, trigger_rule="all_done")
    fetches >> merged >> recorded >> dated >> spark >> checked
    merged >> unspecified >> bridged >> checked
    merged >> whole >> bridged
    census_whole >> bridged
    census_lines >> dated
    census_claims_task >> dated
    [census_all_lines, census_claims_task] >> claims_all >> dated
    census_freight >> dated
    census_quota >> dated
    census_quota_now >> dated
    notified >> dated
    cn_lines >> dated
    [notified, cn_lines] >> sb_lines >> dated
    schedules >> bound_merged >> unit_aves >> bound >> dated
