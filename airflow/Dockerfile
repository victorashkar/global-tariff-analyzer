# Airflow 3.0 standalone with the trade DAG, dbt on DuckDB and PySpark on a Java 17 runtime, so that one run
# fetches every partner, merges, records the manifest and the history, and then runs the Spark job. The same image
# runs the markets DAG (airflow/dags/refresh_markets.py): the French returns, both event studies, the three placebo
# designs in parallel and the check of shared days.
#
#     docker build -f airflow/Dockerfile -t tariff-atlas-airflow .      (from the repository root)
#
# docker-compose.yml mounts airflow/dags, data/ (so the results land in the repository) and three named volumes,
# for the per-call Comtrade cache, for the French returns (which are never written into data/) and for Census's
# monthly zips. AIRFLOW_UID should be the uid that owns data/ on the host, so the tasks
# can write there: `AIRFLOW_UID=$(id -u) docker compose build airflow`.
FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1

# Spark 4 needs Java 17 or 21; pyspark finds `java` on the PATH.
RUN apt-get update \
    && apt-get install -y --no-install-recommends openjdk-17-jre-headless procps \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /opt/tariffatlas
COPY requirements.txt requirements.txt
COPY warehouse/requirements.txt warehouse/requirements.txt
COPY airflow/requirements.txt airflow/requirements.txt
COPY spark/requirements.txt spark/requirements.txt
RUN pip install -r requirements.txt -r warehouse/requirements.txt -r airflow/requirements.txt \
    -r spark/requirements.txt

# The package with its Spark jobs (tariffatlas/spark/, usmca_claims_hts10 among them), the refresh scripts, the dbt
# project (the incremental model usmca_claims_monthly_hts10_all and its tests among them) and the DAGs.
COPY tariffatlas/ tariffatlas/
COPY scripts/ scripts/
COPY warehouse/ warehouse/
COPY airflow/dags/ airflow/dags/

# Declared here, not at the top, so that another uid does not reinstall the packages above.
ARG AIRFLOW_UID=50000
# A user that is not root. It owns what the tasks write: Airflow's home (settings, SQLite database, logs),
# dbt's target/ and logs/ in warehouse/, and the cache folder, whose ownership a new named volume copies.
RUN useradd --create-home --uid "${AIRFLOW_UID}" airflow \
    && mkdir -p /opt/airflow /opt/tariffatlas/.cache/comtrade /opt/tariffatlas/.cache/french /opt/tariffatlas/.cache/census \
       /opt/tariffatlas/data \
    && chown -R airflow /opt/airflow /opt/tariffatlas/.cache /opt/tariffatlas/data /opt/tariffatlas/warehouse
USER airflow

ENV AIRFLOW_HOME=/opt/airflow \
    AIRFLOW__CORE__DAGS_FOLDER=/opt/tariffatlas/airflow/dags \
    AIRFLOW__CORE__LOAD_EXAMPLES=False \
    AIRFLOW__CORE__DAGS_ARE_PAUSED_AT_CREATION=False \
    TRADE_CACHE_DIR=/opt/tariffatlas/.cache/comtrade \
    MARKETS_CACHE_DIR=/opt/tariffatlas/.cache/french

EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=10s --start-period=120s --retries=5 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/api/v2/monitor/health', timeout=8).close()"]
# The fetch tasks run in the pools `comtrade`, `french` and `cts` (one slot each), which must exist before the scheduler
# will queue them: set up the database, create or reset the pools, then start Airflow.
CMD ["sh", "-c", "airflow db migrate >/dev/null && airflow pools set comtrade 1 'One caller of the Comtrade preview at a time' && airflow pools set french 1 'One download of the French library at a time' && airflow pools set cts 1 'One caller of the WTO CTS pages at a time' && exec airflow standalone"]
