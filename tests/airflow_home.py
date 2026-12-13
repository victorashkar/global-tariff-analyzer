"""One temporary AIRFLOW_HOME for every Airflow test module, set before Airflow is imported, so the in-process
Airflow and the `airflow db migrate` subprocess use the same database (never ~/airflow)."""
import os
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DAGS = ROOT / "airflow" / "dags"
HOME = tempfile.mkdtemp(prefix="airflow-home-")
os.environ.update(AIRFLOW_HOME=HOME, AIRFLOW__CORE__LOAD_EXAMPLES="False", AIRFLOW__CORE__DAGS_FOLDER=str(DAGS),
                  AIRFLOW__CORE__UNIT_TEST_MODE="True")
