# Two images for the trade refresh, one per target; docker-compose.yml builds and runs both.
#
#   airflow  Airflow 3.0.6 with the DAG airflow/dags/refresh_trade.py, its Python steps and dbt (the history task)
#   spark    Java 17 and PySpark 4.0.1 for tariffatlas/spark/covered_shares.py
#
# The versions are pinned here and again in airflow/requirements.txt and spark/requirements.txt; each image installs
# its pinned package next to the requirements file, so pip stops the build if the two ever differ
# (tests/test_docker.py checks it too). data/ and the Comtrade answer cache are not copied in: compose mounts them.
ARG PYTHON_IMAGE=python:3.12.16-slim-bookworm

FROM ${PYTHON_IMAGE} AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app
COPY requirements.txt ./
RUN pip install -r requirements.txt

FROM base AS airflow
ARG AIRFLOW_VERSION=3.0.6
COPY warehouse/requirements.txt warehouse/requirements.txt
COPY airflow/requirements.txt airflow/requirements.txt
RUN pip install "apache-airflow==${AIRFLOW_VERSION}" -r warehouse/requirements.txt -r airflow/requirements.txt
COPY tariffatlas tariffatlas
COPY scripts scripts
COPY warehouse warehouse
COPY airflow/dags airflow/dags
COPY docker/run_trade_dag.sh docker/run_trade_dag.sh
ENV AIRFLOW_HOME=/opt/airflow \
    AIRFLOW__CORE__DAGS_FOLDER=/app/airflow/dags \
    AIRFLOW__CORE__LOAD_EXAMPLES=False \
    TRADE_DATA_DIR=/app/data \
    TRADE_CACHE_DIR=/app/.cache/comtrade
CMD ["bash", "docker/run_trade_dag.sh"]

FROM base AS spark
ARG JAVA_PACKAGE=openjdk-17-jre-headless
ARG PYSPARK_VERSION=4.0.1
RUN apt-get update && apt-get install -y --no-install-recommends ${JAVA_PACKAGE} procps \
    && rm -rf /var/lib/apt/lists/*
COPY spark/requirements.txt spark/requirements.txt
RUN pip install "pyspark==${PYSPARK_VERSION}" -r spark/requirements.txt
COPY tariffatlas tariffatlas
CMD ["python", "-m", "tariffatlas.spark.covered_shares"]
