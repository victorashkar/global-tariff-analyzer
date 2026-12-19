-- The 10-digit lines of each month usmca_claims_monthly_hts10_all holds add up to that month's 6-digit codes in
-- usmca_claims_monthly, in every chapter, partner by partner and code by code, to the dollar: the imports, the
-- dollars claimed free and claimed but dutiable under USMCA, the dollars free under a program and the dutiable
-- dollars. Both are whole dollars read from the same Census files, so a difference is a line lost or counted twice,
-- or a month of one folder that the other does not have. Rows returned fail.
with line_months as (
    select distinct year, month from {{ ref('usmca_claims_monthly_hts10_all') }}
),

lines as (
    select year, month, partner, hs6,
           sum(imports_usd) as imports_usd, sum(claimed_usd) as claimed_usd,
           sum(claimed_dutiable_usd) as claimed_dutiable_usd, sum(program_free_usd) as program_free_usd,
           sum(dutiable_usd) as dutiable_usd
    from {{ ref('usmca_claims_monthly_hts10_all') }}
    group by year, month, partner, hs6
),

codes as (
    select c.year, c.month, c.partner, c.hs6, c.imports_usd, c.claimed_usd, c.claimed_dutiable_usd,
           c.program_free_usd, c.dutiable_usd
    from {{ ref('usmca_claims_monthly') }} as c
    join line_months as m on m.year = c.year and m.month = c.month
    where substr(c.hs6, 1, 2) <= '97'
)

select coalesce(l.year, c.year) as year, coalesce(l.month, c.month) as month,
       coalesce(l.partner, c.partner) as partner, coalesce(l.hs6, c.hs6) as hs6,
       l.imports_usd as lines_usd, c.imports_usd as code_usd, l.claimed_usd as lines_claimed_usd,
       c.claimed_usd as code_claimed_usd
from lines as l
full outer join codes as c on c.year = l.year and c.month = l.month and c.partner = l.partner and c.hs6 = l.hs6
where l.year is null or c.year is null
   or abs(l.imports_usd - c.imports_usd) >= 0.5
   or abs(l.claimed_usd - c.claimed_usd) >= 0.5
   or abs(l.claimed_dutiable_usd - c.claimed_dutiable_usd) >= 0.5
   or abs(l.program_free_usd - c.program_free_usd) >= 0.5
   or abs(l.dutiable_usd - c.dutiable_usd) >= 0.5
