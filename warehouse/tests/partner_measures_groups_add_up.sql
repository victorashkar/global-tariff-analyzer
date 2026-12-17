-- The product groups of partner_measures_on_us add up to its 'All Products' row, exported, listed (exact and by
-- 6-digit code) and duty dollars,
-- within a cent per group. Any row is a failure.
with groups as (
    select as_of, partner, symbol,
        sum(exports_usd) as exports_usd, sum(listed_usd) as listed_usd,
        sum(listed_usd_upper) as listed_usd_upper, sum(extra_duty_usd) as extra_duty_usd,
        count(*) as n
    from {{ ref('partner_measures_on_us') }}
    where product_group <> 'All Products'
    group by as_of, partner, symbol
)

select g.partner, g.symbol, g.exports_usd, a.exports_usd as all_exports_usd
from groups as g
join {{ ref('partner_measures_on_us') }} as a
  on a.as_of = g.as_of and a.partner = g.partner and a.symbol = g.symbol and a.product_group = 'All Products'
where abs(g.exports_usd - a.exports_usd) > 0.01 * g.n
   or abs(g.listed_usd - a.listed_usd) > 0.01 * g.n
   or abs(g.listed_usd_upper - a.listed_usd_upper) > 0.01 * g.n
   or abs(coalesce(g.extra_duty_usd, 0) - coalesce(a.extra_duty_usd, 0)) > 0.01 * g.n
