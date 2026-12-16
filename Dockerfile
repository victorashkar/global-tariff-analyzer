# The web app: python -m tariffatlas on port 5000, reading the data/ copied in at build time.
#
#     docker build -t tariff-atlas-app .
#     docker run --rm -p 5000:5000 tariff-atlas-app        then open http://127.0.0.1:5000
#
# The data is part of the image and read-only: the app never writes to it. After a trade refresh in the
# Airflow container, `docker compose build app` copies the new data in.
# PYTHON_BASE is the same image from another registry when Docker Hub refuses to serve it: CI pulls it from
# mirror.gcr.io, Google's cache of Docker Hub's official images, because Docker Hub rate-limits the shared IP
# addresses of GitHub's runners.
ARG PYTHON_BASE=python:3.12-slim-bookworm
FROM ${PYTHON_BASE}

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY tariffatlas/ tariffatlas/
COPY data/ data/
# The Power BI project the What changed page offers for download with its CSV files.
COPY powerbi/ powerbi/
# The stacking rules proclamations set (a dbt seed): the shipment worksheet applies the caps they name.
COPY warehouse/seeds/stacking_rules.csv warehouse/seeds/stacking_rules.csv
# The concordance of USMCA Section C's renumbered US lines (a dbt seed): the origin page applies an item's rule on
# today's lines with it.
COPY warehouse/seeds/section_c_concordance.csv warehouse/seeds/section_c_concordance.csv
# The items the rules name and Section C leaves out, with the US lines General Note 11 gives them (a dbt seed).
COPY warehouse/seeds/section_c_supplement.csv warehouse/seeds/section_c_supplement.csv
# Table A.1's core parts and the thresholds of the automotive Appendix (dbt seeds): the origin page tests a
# passenger vehicle or light truck with them.
COPY warehouse/seeds/automotive_core_parts.csv warehouse/seeds/automotive_core_parts.csv
COPY warehouse/seeds/automotive_thresholds.csv warehouse/seeds/automotive_thresholds.csv
# The product-specific rules of origin of KORUS Annex 6-A and CAFTA-DR Annex 4.1 (dbt seed): the origin page applies
# the rule of the good's code under those agreements.
COPY warehouse/seeds/fta_origin_rules.csv warehouse/seeds/fta_origin_rules.csv
# Root owns the code and data; the app runs as a user that can only read them.
RUN chmod -R a-w /app \
    && useradd --create-home --uid 10001 atlas
USER atlas

EXPOSE 5000
# Healthy once the home page (the map) answers.
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5000/', timeout=8).close()"]
CMD ["python", "-m", "tariffatlas", "--host", "0.0.0.0", "--port", "5000"]
