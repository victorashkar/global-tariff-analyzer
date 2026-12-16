{{ config(
    materialized='incremental',
    unique_key=['year', 'month', 'partner', 'hts10'],
    incremental_strategy=month_strategy(),
    on_schema_change='fail'
) }}
-- usmca_claims_monthly by 10-digit number instead of 6-digit code, in the chapters of usmca_line_chapters
-- (stg_census_imports_hts10):
-- US imports from Canada and Mexico by month and line, with the dollars entered free under USMCA. Incremental by
-- month as usmca_claims_monthly, with the same rule: a run takes in only the months the table does not hold yet (or
-- every month from the var census_reload_from on, or all with `dbt build --full-refresh`), and the unique key
-- (year, month, partner, hts10) replaces a month taken in again instead of adding it twice: delete+insert on DuckDB,
-- merge on Snowflake (month_strategy in macros/portable.sql).
--
-- The columns are those of usmca_claims_monthly (imports_usd, claimed_usd, claimed_dutiable_usd, program_free_usd,
-- dutiable_usd), with hs6 the code the line belongs to. The models int_usmca_claims_parts and int_usmca_scopes read
-- the lines in place of their code wherever the month has them, so that a code split between a list and the goods
-- off it has the claims of each part as filed, not one share for the whole code. Which lists a line is on is marked
-- at every build by int_usmca_hts10_list_marks and int_usmca_hts10_lines, not stored here: a month taken in once is
-- not taken in again, and a list amended since must still mark its lines by the entries as they now read.
with new_rows as (
    select *
    from {{ ref('stg_census_imports_hts10') }}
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
    hts10,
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
group by year, month, partner, hts10, hs6
