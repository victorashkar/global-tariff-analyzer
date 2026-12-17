-- US imports for consumption from Canada and Mexico by month, 10-digit HTS number, special program indicator and
-- rate provision, in every chapter (01 to 97), for the latest 12 months Census has published (US Census Bureau,
-- data/census/usmca_monthly_hts10_all/YYYY-MM.csv, written by scripts/refresh.py census_hts10_all from the same
-- monthly files as stg_census_imports, each month its file's year to date less the file before it, line by line).
-- int_note52_line_shares measures note 52's unconditional lists on these lines, so a 6-digit code whose subheadings
-- are partly listed takes the dollars of its listed lines instead of an even split over its subheadings. The dbt test
-- hts10_all_lines_add_up_to_census_hs6 holds every month's lines to the 6-digit file of the same month to the dollar.
with imports as (
    select
        cast(year as integer) as year,
        cast(month as integer) as month,
        partner,
        hts10,
        program,
        rate_provision,
        cast(value_usd as double) as value_usd,
        cast(dutiable_usd as double) as dutiable_usd,
        cast(duty_usd as double) as duty_usd
    from {{ source('stored', 'census_monthly_hts10_all') }}
)

select
    i.year, i.month, i.partner, i.hts10, substr(i.hts10, 1, 6) as hs6, i.program, i.rate_provision, r.kind,
    i.program in ('S', 'S+') as usmca,
    i.value_usd, i.dutiable_usd, i.duty_usd
from imports as i
left join {{ ref('rate_provisions') }} as r on r.rate_provision = i.rate_provision
