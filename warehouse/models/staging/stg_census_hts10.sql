-- US imports for consumption in 2025 from every country by 10-digit HTS number, chapters 44, 87 and 94 only, where
-- the section 232 lists of passenger vehicles (US note 33(b)) and wood products (note 37(b), (d) and (f)) name
-- their codes (US Census Bureau, December 2025 IMDB file's year to date, data/census/imports_hts10_ch44_87_94.csv,
-- written by scripts/refresh.py census_hts10). Each line is added up over districts of entry, programs and rate
-- provisions. On Snowflake the file lands in raw.census_hts10, which infra/snowflake.tf creates with typed columns
-- and which one COPY INTO appends to (macros/snowflake_stage.sql, load_census_hts10).
select
    partner,
    cast(year as integer) as year,
    hts10,
    substr(hts10, 1, 6) as hs6,
    substr(hts10, 1, 2) as chapter,
    cast(value_usd as double) as value_usd
from {{ source('stored', 'census_hts10') }}
