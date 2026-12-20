"""The event study of US industries (12 and 49 industries) and its placebo study, as an Airflow DAG.

    fetch -> events -> placebo_any                ---> check
                    -> placebo_matched            -->
                    -> placebo_volatility_matched -->
                    -> placebo_shifted            -->
                    -> placebo_shifted_forward    -->
                    -> placebo_grouped_forward    -->

`fetch` downloads the Kenneth French files (the factors and the 12- and 49-industry daily returns) into the
answer cache, MARKETS_CACHE_DIR (.cache/french; a named volume in docker compose), which is the only place the raw
returns are kept. It is the one task that calls the library's address, so it alone retries (3 times, waiting 1, 2
and 4 minutes) and runs in the one-slot pool `french` (POOL): a second run or a manual task test never downloads
the same files at the same time. `events` computes both event studies from the cache and writes
data/markets/event_study.json and event_study_49.json; it stops if the SQL query and numpy count shared days
differently.

The five placebo designs (any ordinary day, matched to the market move, matched to each industry's own
volatility, the real set of pre-event windows shifted together by one random offset, and each group of pre-event
windows that share days moved on by its own offset) do not depend on one another, and the fourth runs as two
tasks, one per side: `placebo_shifted` moves the set back, to the years before the actions, and
`placebo_shifted_forward` moves it on, to the months after them, wherever the whole moved set still fits in the
data. `placebo_grouped_forward` moves the groups on apart, keeping a draw only if no two moved groups share a day,
so it needs far less room than the whole set. Each task starts its own random generator from the same seed, so
they run in parallel and give the figures they give in one loop. Each writes its part (both windows, both sets; the
shifted and grouped designs the pre-event window only, after the shared days and the moved days are counted alike
by SQL and numpy, by offset or by group) into the cache. A side or design no draw fits writes a part with no runs
that names the closest offset or draw. `check` counts the shared days of every stored window of both sets again with
tariffatlas/sql/shared_event_days.sql and with numpy, fails unless they agree exactly, and only then writes
data/markets/placebo.json and placebo_49.json from the six parts and records both steps in data/manifest.json.

The steps are plain Python in tariffatlas/market_refresh.py; `python scripts/refresh.py events placebo` runs them
in order without Airflow. Environment variables, read when the DAG is parsed: MARKETS_DATA_DIR points at a copy of
data/, MARKETS_CACHE_DIR at another cache, MARKETS_RUNS sets the placebo runs per design (2,000 when unset).
"""
import datetime
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from airflow.providers.standard.operators.python import PythonOperator      # noqa: E402
from airflow.sdk import DAG                                                  # noqa: E402

from tariffatlas import market_refresh                                       # noqa: E402

DATA = Path(os.environ.get("MARKETS_DATA_DIR") or ROOT / "data")
SETTINGS = market_refresh.settings(os.environ, ROOT)
CACHE = SETTINGS["cache"]
RUNS = SETTINGS["runs"]
# The Airflow pool of the download: one slot, one download of the library's files at a time.
POOL = "french"
FETCH_RETRIES = 3
FETCH_RETRY_DELAY = datetime.timedelta(minutes=1)
FETCH_MAX_RETRY_DELAY = datetime.timedelta(minutes=10)


def fetch():
    return market_refresh.fetch(CACHE)


def events():
    return market_refresh.run_events(DATA, CACHE)


def placebo(key):
    return market_refresh.run_design(DATA, CACHE, key, runs=RUNS)


def check():
    return market_refresh.check(DATA, CACHE, runs=RUNS)


with DAG(
    dag_id="refresh_markets",
    description="Event study of 12 and 49 US industries around tariff actions, and its five placebo designs",
    schedule=None,
    start_date=datetime.datetime(2026, 12, 1),
    catchup=False,
    # The six placebo tasks at once; nothing else in this DAG runs beside another task.
    max_active_tasks=len(market_refresh.DESIGNS),
    max_active_runs=1,
    default_args={"retries": 0},
    tags=["french", "events", "refresh"],
) as dag:
    fetched = PythonOperator(
        task_id="fetch",
        python_callable=fetch,
        retries=FETCH_RETRIES,
        retry_delay=FETCH_RETRY_DELAY,
        retry_exponential_backoff=True,
        max_retry_delay=FETCH_MAX_RETRY_DELAY,
        pool=POOL,
    )
    studied = PythonOperator(task_id="events", python_callable=events)
    designs = [PythonOperator(task_id="placebo_%s" % key, python_callable=placebo, op_kwargs={"key": key})
               for key in market_refresh.DESIGNS]
    checked = PythonOperator(task_id="check", python_callable=check)
    fetched >> studied >> designs >> checked
