-- Every dollar of each month of stg_census_imports is in usmca_claims_monthly once: the incremental model neither
-- drops a month nor holds one twice. It also fails when a month's stored file has changed since the model took that
-- month in (the model does not read a month it holds again): run with census_reload_from set to that month. Up to a
-- cent of rounding per code is allowed. Rows returned fail.
with stored as (
    select year, month, partner, sum(value_usd) as imports_usd, count(distinct hs6) as codes
    from {{ ref('stg_census_imports') }}
    group by year, month, partner
),

built as (
    select year, month, partner, sum(imports_usd) as imports_usd
    from {{ ref('usmca_claims_monthly') }}
    group by year, month, partner
)

select coalesce(s.year, b.year) as year, coalesce(s.month, b.month) as month,
       coalesce(s.partner, b.partner) as partner
from stored as s
full outer join built as b on b.year = s.year and b.month = s.month and b.partner = s.partner
where s.year is null or b.year is null or abs(s.imports_usd - b.imports_usd) > 0.01 * s.codes
