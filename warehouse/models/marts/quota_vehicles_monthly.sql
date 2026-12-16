{{ config(
    materialized='incremental',
    unique_key=['year', 'month', 'quota_heading', 'partner', 'hts10'],
    incremental_strategy=month_strategy(),
    on_schema_change='fail'
) }}
-- The vehicles of each tariff-rate quota by month and 10-digit line (stg_census_quota_monthly), incremental by month
-- as usmca_claims_monthly: a run takes in only the months the table does not hold yet (or every month from the var
-- census_reload_from on, or all with `dbt build --full-refresh`), and the unique key replaces a month taken in again
-- instead of adding it twice (delete+insert on DuckDB, merge on Snowflake: month_strategy in macros/portable.sql).
-- quota_fill_monthly fills the quota from these months in the order the cars came.
with new_rows as (
    select *
    from {{ ref('stg_census_quota_monthly') }}
    {% if takes_new_months_only() %}
    where year * 100 + month not in (select distinct year * 100 + month from {{ this }})
    {%- if var('census_reload_from', '') %}
       or year * 100 + month >= {{ var('census_reload_from') | replace('-', '') | int }}
    {%- endif %}
    {% endif %}
)

select year, month, quota_heading, partner, hts10, unit1, vehicles, value_usd
from new_rows
