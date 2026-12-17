-- In bound_rates_by_group the 16 groups add up to 'All Products' (lines of each kind, and dollars within a cent per
-- group), and on every row the dollars on ad valorem, unbound and non ad valorem lines add up to the matched dollars,
-- which never exceed what the place buys from the US; the dollars matched directly, through the correlation and not
-- at all add up to what it buys, the first two to the matched dollars. Any row is a failure.
with groups as (
    select as_of, place,
        sum(lines) as lines, sum(ad_valorem_lines) as ad_valorem_lines, sum(unbound_lines) as unbound_lines,
        sum(non_ad_valorem_lines) as non_ad_valorem_lines, sum(exports_usd) as exports_usd,
        sum(matched_usd) as matched_usd, sum(weighted_usd) as weighted_usd, count(*) as n
    from {{ ref('bound_rates_by_group') }}
    where product_group <> 'All Products'
    group by as_of, place
)

select g.place, 'groups' as failed
from groups as g
join {{ ref('bound_rates_by_group') }} as a
  on a.as_of = g.as_of and a.place = g.place and a.product_group = 'All Products'
where g.lines <> a.lines or g.ad_valorem_lines <> a.ad_valorem_lines or g.unbound_lines <> a.unbound_lines
   or g.non_ad_valorem_lines <> a.non_ad_valorem_lines
   or abs(g.exports_usd - a.exports_usd) > 0.01 * g.n
   or abs(g.matched_usd - a.matched_usd) > 0.01 * g.n
   or abs(g.weighted_usd - a.weighted_usd) > 0.01 * g.n

union all

select place, 'dollars' as failed
from {{ ref('bound_rates_by_group') }}
where abs(weighted_usd + unbound_usd + non_ad_valorem_usd - matched_usd) > 0.03
   or matched_usd > exports_usd + 0.01
   or lines <> ad_valorem_lines + non_ad_valorem_lines + unbound_lines
   or abs(direct_usd + correlated_usd + unmatched_usd - exports_usd) > 0.03
   or abs(direct_usd + correlated_usd - matched_usd) > 0.03
   or merged_usd > correlated_usd + 0.01
