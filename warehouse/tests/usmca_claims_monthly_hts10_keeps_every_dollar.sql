-- Every dollar of each month of stg_census_imports_hts10 is in usmca_claims_monthly_hts10 once: the incremental
-- model neither drops a month nor holds one twice, and a month's stored file changed after the model took it in
-- fails here until census_reload_from takes that month in again. Up to a cent of rounding per line is allowed.
-- Rows returned fail.
with stored as (
    select year, month, partner, sum(value_usd) as imports_usd, count(distinct hts10) as lines
    from {{ ref('stg_census_imports_hts10') }}
    group by year, month, partner
),

built as (
    select year, month, partner, sum(imports_usd) as imports_usd
    from {{ ref('usmca_claims_monthly_hts10') }}
    group by year, month, partner
)

select coalesce(s.year, b.year) as year, coalesce(s.month, b.month) as month,
       coalesce(s.partner, b.partner) as partner
from stored as s
full outer join built as b on b.year = s.year and b.month = s.month and b.partner = s.partner
where s.year is null or b.year is null or abs(s.imports_usd - b.imports_usd) > 0.01 * s.lines
