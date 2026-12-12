{{ config(
    materialized='incremental',
    unique_key=['year', 'month', 'partner', 'hs6'],
    incremental_strategy=month_strategy(),
    on_schema_change='fail'
) }}
-- US imports for consumption from Canada and Mexico by month and 6-digit code, with the dollars entered free under
-- USMCA, from stg_census_imports (one Census file per month). Incremental by month: a run takes in only the months
-- the table does not hold yet, so the file Census publishes for a new month adds that month and leaves every
-- earlier one as it was. The unique key is (year, month, partner, hs6); taking a month in again (the var
-- census_reload_from, 'YYYY-MM', reloads that month and every later one, for Census's annual revision; or
-- `dbt build --full-refresh`) replaces its rows, never adds them twice.
--
-- The columns are those of usmca_claimed_share, by code instead of by product group:
--
--   imports_usd           every dollar of the code in the month
--   claimed_usd           USMCA claimed (program S or S+) and entered free (rate provision of kind free or program)
--   claimed_dutiable_usd  USMCA claimed but dutiable all the same (mostly section 232 goods)
--   program_free_usd      rate provision 18 or 19, whatever the program
--   dutiable_usd          every dutiable rate provision
--
-- The sums are ordered by program and rate provision, so that floating point gives the same cents on every run.
with new_rows as (
    select *
    from {{ ref('stg_census_imports') }}
    {% if takes_new_months_only() %}
    where year * 100 + month not in (select distinct year * 100 + month from {{ this }})
    {%- if var('census_reload_from', '') %}
       or year * 100 + month >= {{ var('census_reload_from') | replace('-', '') | int }}
    {%- endif %}
    {% endif %}
)

select
    year,
    month,
    partner,
    hs6,
    {{ ordered_sum('value_usd', 'program, rate_provision') }} as imports_usd,
    {{ ordered_sum("case when usmca and kind <> 'dutiable' then value_usd else 0 end", 'program, rate_provision') }}
        as claimed_usd,
    {{ ordered_sum("case when usmca and kind = 'dutiable' then value_usd else 0 end", 'program, rate_provision') }}
        as claimed_dutiable_usd,
    {{ ordered_sum("case when kind = 'program' then value_usd else 0 end", 'program, rate_provision') }}
        as program_free_usd,
    {{ ordered_sum("case when kind = 'dutiable' then value_usd else 0 end", 'program, rate_provision') }}
        as dutiable_usd
from new_rows
group by year, month, partner, hs6
