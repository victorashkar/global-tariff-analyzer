# The web app: python -m tariffatlas on port 5000, reading the data/ copied in at build time.
#
#     docker build -t tariff-atlas-app .
#     docker run --rm -p 5000:5000 tariff-atlas-app        then open http://127.0.0.1:5000
#
# The data is part of the image and read-only: the app never writes to it. After a trade refresh in the
# Airflow container, `docker compose build app` copies the new data in.
FROM python:3.12-slim-bookworm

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
# The chapter notes of USMCA Annex 4-B for chapters 61 to 63 (a dbt seed): the origin page applies them to garments.
COPY warehouse/seeds/usmca_chapter_notes.csv warehouse/seeds/usmca_chapter_notes.csv
# The product-specific rules of origin of KORUS Annex 6-A and CAFTA-DR Annex 4.1 (dbt seed): the origin page applies
# the rule of the good's code under those agreements.
COPY warehouse/seeds/fta_origin_rules.csv warehouse/seeds/fta_origin_rules.csv
# KORUS Appendix 4-B-1's lists and the provisions quoted for short supply and sets (Article 4.2.8).
COPY warehouse/seeds/korus_short_supply.csv warehouse/seeds/korus_short_supply.csv
COPY warehouse/seeds/korus_textile_provisions.csv warehouse/seeds/korus_textile_provisions.csv
# The KORUS rule changes USTR's annex does not print yet and the quotes behind them: the origin page applies the rule in
# force on the date of entry.
COPY warehouse/seeds/fta_rule_amendments.csv warehouse/seeds/fta_rule_amendments.csv
COPY warehouse/seeds/fta_rule_amendment_quotes.csv warehouse/seeds/fta_rule_amendment_quotes.csv
# The WCO's correlation tables between HS editions (a dbt seed): the country page walks a WTO Schedule's codes from its
# edition to HS2022 with them (tariffatlas/bound_conversion.py).
COPY warehouse/seeds/hs_correlations.csv warehouse/seeds/hs_correlations.csv
# Root owns the code and data; the app runs as a user that can only read them.
RUN chmod -R a-w /app \
    && useradd --create-home --uid 10001 atlas
USER atlas

EXPOSE 5000
# Healthy once the home page (the map) answers.
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5000/', timeout=8).close()"]
CMD ["python", "-m", "tariffatlas", "--host", "0.0.0.0", "--port", "5000"]
