#!/usr/bin/env bash
# Run the trade DAG once, to the end, inside the airflow image (docker compose up runs this).
#
# 1. Make or update Airflow's own SQLite database in AIRFLOW_HOME (a volume, so task history is kept).
# 2. Check that the DAG parses and has the task count compose expects (DAG_TASKS): one fetch task per partner in
#    data/comtrade/partner_codes.csv, then merge, manifest and history. Skipped when TRADE_PARTNERS limits the run.
# 3. `airflow dags test` runs every task in this process, without a scheduler, with the retries and waits the
#    DAG sets. A partner refused for good becomes a row of gaps.csv; the run still ends with merge, manifest and
#    history. Answers already in the Comtrade cache are not asked for again, so a stopped run resumes.
set -euo pipefail
airflow db migrate > /dev/null
python - <<'PY'
import os
from airflow.models.dagbag import DagBag
bag = DagBag(os.environ["AIRFLOW__CORE__DAGS_FOLDER"], include_examples=False)
assert not bag.import_errors, bag.import_errors
dag = bag.dags[os.environ["DAG_ID"]]
expected = int(os.environ["DAG_TASKS"])
if not os.environ.get("TRADE_PARTNERS") and len(dag.tasks) != expected:
    raise SystemExit("%s has %d tasks, compose expects %d" % (dag.dag_id, len(dag.tasks), expected))
print("%s: %d tasks" % (dag.dag_id, len(dag.tasks)))
PY
started=$(date +%s)
airflow dags test "$DAG_ID"
echo "$DAG_ID finished in $(( $(date +%s) - started )) s"
python - <<'PY'
import csv, os
from pathlib import Path
gaps = list(csv.DictReader((Path(os.environ["TRADE_DATA_DIR"]) / "comtrade" / "gaps.csv").open()))
print("gaps.csv: %d partners without trade by code" % len(gaps))
PY
