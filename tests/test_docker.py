"""Dockerfile and docker-compose.yml: they must name what the code expects.

The compose file runs the DAG by its id and checks its task count before the run; it mounts data/ and the Comtrade
answer cache where the DAG and the Spark job look for them; and the images install the same pinned versions as
airflow/requirements.txt and spark/requirements.txt. These tests read the files only; CI also builds the images.
"""
import csv
import re
from pathlib import Path

import pytest

yaml = pytest.importorskip("yaml")

ROOT = Path(__file__).resolve().parent.parent
COMPOSE = yaml.safe_load((ROOT / "docker-compose.yml").read_text())
DOCKERFILE = (ROOT / "Dockerfile").read_text()
DAG_FILE = (ROOT / "airflow" / "dags" / "refresh_trade.py").read_text()
APP = "/app"          # WORKDIR of both images: the repository root inside the container


def pin(requirements, package):
    for line in (ROOT / requirements).read_text().splitlines():
        if line.startswith(package + "=="):
            return line.split("==")[1].strip()
    raise AssertionError("%s is not pinned in %s" % (package, requirements))


def arg(name):
    found = re.findall(r"^ARG %s=(\S+)$" % name, DOCKERFILE, re.M)
    assert len(found) == 1, name
    return found[0]


def volumes(service):
    return dict(v.split(":")[:2] for v in COMPOSE["services"][service]["volumes"])


def env(service):
    return COMPOSE["services"][service]["environment"]


def test_compose_runs_the_dag_id_of_the_dag_file():
    (dag_id,) = re.findall(r'dag_id="([^"]+)"', DAG_FILE)
    assert env("airflow")["DAG_ID"] == dag_id == "refresh_trade"
    assert '"$DAG_ID"' in (ROOT / "docker" / "run_trade_dag.sh").read_text()


def test_compose_expects_one_fetch_task_per_partner_and_three_more():
    """234 rows in partner_codes.csv, so 234 fetch tasks + merge + manifest + history = 237."""
    with (ROOT / "data" / "comtrade" / "partner_codes.csv").open(newline="") as handle:
        partners = list(csv.DictReader(handle))
    assert len(partners) == 234
    assert int(env("airflow")["DAG_TASKS"]) == len(partners) + 3 == 237


def test_the_task_count_is_the_one_airflow_parses(monkeypatch):
    pytest.importorskip("airflow.sdk", reason="pip install -r airflow/requirements.txt")
    import os
    import tempfile
    monkeypatch.setenv("AIRFLOW_HOME", tempfile.mkdtemp(prefix="airflow-home-"))
    monkeypatch.delenv("TRADE_PARTNERS", raising=False)
    from airflow.models.dagbag import DagBag
    bag = DagBag(dag_folder=os.path.join(ROOT, "airflow", "dags"), include_examples=False)
    assert len(bag.dags[env("airflow")["DAG_ID"]].tasks) == int(env("airflow")["DAG_TASKS"])


def test_data_and_the_answer_cache_are_mounted_where_the_code_looks():
    """The DAG defaults to <root>/data and <root>/.cache/comtrade (TRADE_DATA_DIR, TRADE_CACHE_DIR); the Spark job
    reads <root>/data (tariffatlas/paths.py). Inside the images the root is /app."""
    assert 'ROOT / "data"' in DAG_FILE and 'ROOT / ".cache" / "comtrade"' in DAG_FILE
    assert 'DATA = ROOT / "data"' in (ROOT / "tariffatlas" / "paths.py").read_text()
    airflow = volumes("airflow")
    assert airflow["./data"] == env("airflow")["TRADE_DATA_DIR"] == APP + "/data"
    assert airflow["./.cache/comtrade"] == env("airflow")["TRADE_CACHE_DIR"] == APP + "/.cache/comtrade"
    assert volumes("spark") == {"./data": APP + "/data"}
    assert re.search(r"^WORKDIR %s$" % APP, DOCKERFILE, re.M)
    # Airflow's own SQLite database is in a named volume, not a folder shared with the host, where SQLite fails.
    assert airflow["airflow-home"] == "/opt/airflow" and "airflow-home" in COMPOSE["volumes"]
    assert "AIRFLOW_HOME=/opt/airflow" in DOCKERFILE


def test_data_and_the_cache_are_never_copied_into_an_image():
    ignored = (ROOT / ".dockerignore").read_text().split()
    assert "data" in ignored and ".cache" in ignored


def test_the_spark_job_waits_for_the_dag_to_finish_well():
    assert COMPOSE["services"]["spark"]["depends_on"] == {"airflow": {"condition": "service_completed_successfully"}}
    assert 'CMD ["python", "-m", "tariffatlas.spark.covered_shares"]' in DOCKERFILE


def test_the_images_pin_the_versions_of_the_requirement_files():
    airflow, pyspark = pin("airflow/requirements.txt", "apache-airflow"), pin("spark/requirements.txt", "pyspark")
    assert arg("AIRFLOW_VERSION") == airflow == "3.0.6"
    assert arg("PYSPARK_VERSION") == pyspark == "4.0.1"
    # Each image installs its pin next to the requirement file, so pip refuses to build if the two differ.
    assert '"apache-airflow==${AIRFLOW_VERSION}"' in DOCKERFILE and "-r airflow/requirements.txt" in DOCKERFILE
    assert '"pyspark==${PYSPARK_VERSION}"' in DOCKERFILE and "-r spark/requirements.txt" in DOCKERFILE
    assert COMPOSE["services"]["airflow"]["image"].endswith(":" + airflow)
    assert COMPOSE["services"]["spark"]["image"].endswith(":" + pyspark)


def test_java_and_python_are_versions_the_tests_run_on():
    """Spark 4 needs Java 17 or 21 (spark/requirements.txt); CI tests on Java 17 and Python 3.12."""
    assert arg("JAVA_PACKAGE") == "openjdk-17-jre-headless"
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text()
    assert 'java-version: "17"' in ci and '"3.12"' in ci
    assert re.fullmatch(r"python:3\.12\.\d+-slim-bookworm", arg("PYTHON_IMAGE"))
