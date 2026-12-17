-- bound_rates_by_group agrees with the PySpark job tariffatlas/spark/bound_rates.py (data/wto/bound_groups.csv) on
-- every place and group: the same lines by kind, and averages and dollars (matched directly, through the correlation
-- of HS editions and not at all) within 0.01. A row on one side only, or
-- any difference, is a failure.
with mart as (
    select * from {{ ref('bound_rates_by_group') }}
    where as_of = (select max(as_of) from {{ ref('bound_rates_by_group') }})
)

select coalesce(m.place, s.place) as place, coalesce(m.product_group, s.product_group) as product_group
from mart as m
full outer join {{ ref('stg_bound_groups') }} as s on s.place = m.place and s.product_group = m.product_group
where m.place is null or s.place is null
   or m.lines <> s.lines or m.ad_valorem_lines <> s.ad_valorem_lines
   or m.non_ad_valorem_lines <> s.non_ad_valorem_lines or m.unbound_lines <> s.unbound_lines
   or abs(coalesce(m.bound_simple, -1) - coalesce(s.bound_simple, -1)) > 0.01
   or abs(coalesce(m.bound_weighted, -1) - coalesce(s.bound_weighted, -1)) > 0.01
   or abs(m.exports_usd - s.exports_usd) > 0.01
   or abs(m.matched_usd - s.matched_usd) > 0.01
   or abs(m.weighted_usd - s.weighted_usd) > 0.01
   or abs(m.unbound_usd - s.unbound_usd) > 0.01
   or abs(m.non_ad_valorem_usd - s.non_ad_valorem_usd) > 0.01
   or abs(m.direct_usd - s.direct_usd) > 0.01
   or abs(m.correlated_usd - s.correlated_usd) > 0.01
   or abs(m.unmatched_usd - s.unmatched_usd) > 0.01
   or abs(m.merged_usd - s.merged_usd) > 0.01
   or abs(coalesce(m.bound_weighted_direct, -1) - coalesce(s.bound_weighted_direct, -1)) > 0.01
