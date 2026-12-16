-- US imports for consumption from Canada and Mexico by month, 10-digit HTS number, special program indicator and
-- rate provision, from April 2025, in the chapters of the var usmca_line_chapters (US Census Bureau,
-- data/census/usmca_monthly_hts10/YYYY-MM.csv, written by scripts/refresh.py census_monthly_hts10 from the same
-- monthly files as stg_census_imports, each month its file's year to date less the file before it, line by line).
-- These are the chapters where the passenger-vehicle list (US note 33(b)), the wood-product lists (note 37(b),
-- (d) and (f)), the steel and aluminum derivatives (note 16(c)) and the truck lists (note 38(b), (c) and (i)) name
-- lines of 8 and 10 digits, so that a 6-digit code can hold goods on a list and goods off it.
-- The kind of each rate provision comes from the seed rate_provisions as in stg_census_imports; usmca is true
-- where the importer claimed USMCA (program S or S+). The dbt test usmca_claims_hts10_add_up_to_hs6 holds every
-- month's lines to the 6-digit file of the same month to the dollar.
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
    from {{ source('stored', 'census_monthly_hts10') }}
)

select
    i.year, i.month, i.partner, i.hts10, substr(i.hts10, 1, 6) as hs6, i.program, i.rate_provision, r.kind,
    i.program in ('S', 'S+') as usmca,
    i.value_usd, i.dutiable_usd, i.duty_usd
from imports as i
left join {{ ref('rate_provisions') }} as r on r.rate_provision = i.rate_provision
