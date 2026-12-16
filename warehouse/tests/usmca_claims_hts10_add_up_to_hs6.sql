-- The 10-digit lines of each month stg_census_imports_hts10 holds add up to the 6-digit file of the same month
-- (stg_census_imports) in the chapters of line_chapters(), partner by partner, code by code, program by program and rate
-- provision by rate provision, to the dollar: both are whole dollars read from the same Census files, so any
-- difference is a line lost or counted twice. A month with no 10-digit file is read by code
-- (int_usmca_claims_parts) and is not checked here. Rows returned fail.
with line_months as (
    select distinct year, month from {{ ref('stg_census_imports_hts10') }}
),

lines as (
    select year, month, partner, hs6, program, rate_provision,
           sum(value_usd) as value_usd, sum(dutiable_usd) as dutiable_usd, sum(duty_usd) as duty_usd
    from {{ ref('stg_census_imports_hts10') }}
    group by year, month, partner, hs6, program, rate_provision
),

codes as (
    select c.year, c.month, c.partner, c.hs6, c.program, c.rate_provision, c.value_usd, c.dutiable_usd, c.duty_usd
    from {{ ref('stg_census_imports') }} as c
    join line_months as m on m.year = c.year and m.month = c.month
    where substr(c.hs6, 1, 2) in {{ line_chapters() }}
)

select coalesce(l.year, c.year) as year, coalesce(l.month, c.month) as month,
       coalesce(l.partner, c.partner) as partner, coalesce(l.hs6, c.hs6) as hs6,
       coalesce(l.program, c.program) as program, coalesce(l.rate_provision, c.rate_provision) as rate_provision,
       l.value_usd as lines_usd, c.value_usd as code_usd
from lines as l
full outer join codes as c
  on c.year = l.year and c.month = l.month and c.partner = l.partner and c.hs6 = l.hs6 and c.program = l.program
 and c.rate_provision = l.rate_provision
where l.year is null or c.year is null or l.value_usd <> c.value_usd or l.dutiable_usd <> c.dutiable_usd
   or l.duty_usd <> c.duty_usd
