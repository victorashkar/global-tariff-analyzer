{{ config(
    materialized='incremental',
    unique_key=['year', 'month', 'partner', 'hts10'],
    incremental_strategy=month_strategy(),
    on_schema_change='fail',
    post_hook="delete from {{ this }} where year * 100 + month not in
               (select distinct year * 100 + month from {{ ref('stg_census_imports_hts10_all') }})"
) }}
-- usmca_claims_monthly_hts10 in every chapter, 01 to 97, over the months stg_census_imports_hts10_all holds (the
-- latest 12 Census has published, data/census/usmca_monthly_hts10_all/): US imports from Canada and Mexico by month
-- and 10-digit line, with the dollars entered free under USMCA, in the columns of usmca_claims_monthly_hts10.
-- Incremental by month with the same rule: a run takes in only the months the table does not hold yet (or every month
-- from the var census_reload_from on, or all with `dbt build --full-refresh`), and the unique key (year, month,
-- partner, hts10) replaces a month taken in again instead of adding it twice: delete+insert on DuckDB, merge on
-- Snowflake (month_strategy in macros/portable.sql). The folder keeps only the latest 12 months (a month that leaves
-- the window is deleted by scripts/refresh.py census_hts10_all), so the post-hook deletes the months the staging
-- model no longer holds: on DuckDB the model holds the same 12 months as the files, on Snowflake, whose RAW table is
-- only ever added to, every month loaded.
--
-- int_usmca_note52_split_lines picks out of it the lines of the codes outside the 13 chapters of usmca_line_chapters
-- that note 52's unconditional lists name only in part, and int_usmca_claims_parts reads those codes line by line in
-- the months held here, so that the scope 'note52' takes each line's own claims off the lists instead of the code's
-- claims spread evenly over its dollars. The Spark job usmca_claims_hts10 sums the same files the same way
-- (usmca_claims_hts10_all_match_the_spark_job holds the two within a cent), and usmca_claims_hts10_all_add_up_to_hs6
-- holds every month's lines to usmca_claims_monthly by code to the dollar.
with new_rows as (
    select *
    from {{ ref('stg_census_imports_hts10_all') }}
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
