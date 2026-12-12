-- A window's claimed share is a weighted average of the monthly shares it takes in, so it can never be lower than
-- the lowest of them or higher than the highest (macros/month_windows.sql); the monthly range is given for the
-- scopes 'all' and 'note52' (int_usmca_claims_by_month). The latest 12 months take in 12 months (all of them while
-- fewer are held), the other two windows every month held; 'all months' gives the pooled share of
-- usmca_claimed_share to the cent of each sum. Rows returned fail.
select partner, scope, product_group, window_name, 'share outside its months' as problem
from {{ ref('usmca_claimed_share_recent') }}
where claimed_share < min_month_share - 0.000000002 or claimed_share > max_month_share + 0.000000002
union all
select partner, scope, product_group, window_name, 'no monthly range for a scope the pages start from'
from {{ ref('usmca_claimed_share_recent') }}
where scope in ('all', 'note52') and (min_month_share is null or max_month_share is null)
union all
select partner, scope, product_group, window_name, 'wrong number of months'
from {{ ref('usmca_claimed_share_recent') }}
cross join (select count(distinct year * 100 + month) as held from {{ ref('usmca_claims_monthly') }}) as h
where months_taken <> case when window_name = 'latest 12 months' then least(12, h.held) else h.held end
union all
select r.partner, r.scope, r.product_group, r.window_name, 'all months differs from usmca_claimed_share'
from {{ ref('usmca_claimed_share_recent') }} as r
join {{ ref('usmca_claimed_share') }} as p
  on p.as_of = r.as_of and p.partner = r.partner and p.scope = r.scope and p.product_group = r.product_group
where r.window_name = 'all months'
  and (abs(r.imports_usd - p.imports_usd) > 0.01 or abs(r.claimed_usd - p.claimed_usd) > 0.01
       or abs(r.claimed_share - p.claimed_share) > 0.000000002)
