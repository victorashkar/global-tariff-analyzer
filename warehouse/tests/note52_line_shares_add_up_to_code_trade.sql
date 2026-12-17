-- The 10-digit lines int_note52_line_shares measures note 52's lists on add up, code by code in every chapter (01 to
-- 97), to the code's trade in Census's 6-digit files over the same 12 months (usmca_claims_monthly), to the dollar, and their line shares to 1
-- (within 1e-9) wherever the code's lines add up to more than $0: no line is lost or counted twice, so the listed share
-- of a code (the shares of its listed lines) and its unlisted share are parts of the whole of its trade. Rows returned
-- fail.
with window_months as (
    select distinct first_month, last_month from {{ ref('int_note52_line_shares') }}
),

by_line as (
    select partner, hs6, sum(value_usd) as lines_usd, sum(line_share) as shares, max(code_usd) as code_usd
    from {{ ref('int_note52_line_shares') }}
    group by partner, hs6
),

by_code as (
    select c.partner, c.hs6, sum(c.imports_usd) as code_usd
    from {{ ref('usmca_claims_monthly') }} as c
    cross join window_months as w
    where c.year * 100 + c.month between w.first_month and w.last_month
      and substr(c.hs6, 1, 2) between '01' and '97'
    group by c.partner, c.hs6
)

select coalesce(l.partner, c.partner) as partner, coalesce(l.hs6, c.hs6) as hs6, l.lines_usd, c.code_usd, l.shares
from by_line as l
full outer join by_code as c on c.partner = l.partner and c.hs6 = l.hs6
where l.partner is null or c.partner is null
   or abs(l.lines_usd - c.code_usd) >= 0.5
   or abs(l.lines_usd - l.code_usd) >= 0.5
   or (l.code_usd > 0 and abs(l.shares - 1) > 1e-9)
