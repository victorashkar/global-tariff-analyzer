-- US general imports in 2023 and 2025 from every country by 10-digit HTS number, at customs value, import charges
-- and CIF value (US Census Bureau, December IMDB files' year to date, data/census/charges_hts10.csv, written by
-- scripts/refresh.py census_charges). Each line is added up over districts, programs and rate provisions; chapters
-- 98 and 99 are kept, so a country's lines add up to its total in data/census/country_totals.csv. The charges are
-- "freight, insurance, and other charges (excluding U.S. import duties)" from the foreign port to the first US port,
-- the difference between Census's CIF value and the customs value US duty is charged on. On Snowflake the file lands
-- in raw.census_charges, which infra/snowflake.tf creates with typed columns and which one COPY INTO appends to
-- (macros/snowflake_stage.sql, load_census_charges).
select
    partner,
    cast(year as integer) as year,
    hts10,
    substr(hts10, 1, 6) as hs6,
    cast(customs_usd as bigint) as customs_usd,
    cast(charges_usd as bigint) as charges_usd,
    cast(cif_usd as bigint) as cif_usd
from {{ source('stored', 'census_charges') }}
