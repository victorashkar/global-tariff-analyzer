-- US imports for consumption from Canada and Mexico by month, 6-digit HS code, special program indicator and rate
-- provision, from April 2025 (US Census Bureau, data/census/usmca_monthly/YYYY-MM.csv, written by
-- scripts/refresh.py census: each month is its file's year to date less the file before it). The kind of each rate
-- provision comes from the seed rate_provisions, Census's own list (a code missing from it leaves kind blank, which
-- a test refuses); usmca is true where the importer claimed USMCA (program S or S+). A value can be negative where
-- a later file corrected an earlier month; the months of a year still add up to Census's year to date.
with imports as (
    select
        cast(year as integer) as year,
        cast(month as integer) as month,
        partner,
        hs6,
        program,
        rate_provision,
        cast(value_usd as double) as value_usd,
        cast(dutiable_usd as double) as dutiable_usd,
        cast(duty_usd as double) as duty_usd
    from {{ source('stored', 'census_monthly') }}
)

select
    i.year, i.month, i.partner, i.hs6, i.program, i.rate_provision, r.kind,
    i.program in ('S', 'S+') as usmca,
    i.value_usd, i.dutiable_usd, i.duty_usd
from imports as i
left join {{ ref('rate_provisions') }} as r on r.rate_provision = i.rate_provision
