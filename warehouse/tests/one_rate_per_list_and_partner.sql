-- One rate per list heading and partner. In scenario_list_coverage every product group of a heading and partner
-- carries the same rate heading, kind and points; that rate is the partner's own heading's where
-- stg_partner_list_rates has one and the list heading's elsewhere; and list_pair_overlap charges each side of a
-- pair the same rate the coverage mart gives that list and partner. Rows returned fail.
with coverage as (
    select as_of, heading, partner,
           count(distinct rate_heading || '|' || coalesce(rate_kind, '') || '|' || coalesce(cast(points as varchar), '')) as rates,
           min(rate_heading) as rate_heading, min(rate_kind) as rate_kind, min(points) as points,
           min(list_rate_kind) as list_rate_kind, min(list_points) as list_points
    from {{ ref('scenario_list_coverage') }}
    group by as_of, heading, partner
)

select c.heading, c.partner, 'more than one rate across groups' as problem
from coverage as c
where c.rates <> 1

union all

select c.heading, c.partner, 'not the partner''s own heading' as problem
from coverage as c
join {{ ref('stg_partner_list_rates') }} as o on o.heading = c.heading and o.partner = c.partner
where c.rate_heading <> o.rate_heading or c.rate_kind <> o.rate_kind or c.points <> o.points

union all

select c.heading, c.partner, 'not the list heading''s rate' as problem
from coverage as c
left join {{ ref('stg_partner_list_rates') }} as o on o.heading = c.heading and o.partner = c.partner
where o.heading is null
  and (c.rate_heading <> c.heading or c.rate_kind is distinct from c.list_rate_kind
       or c.points is distinct from c.list_points)

{% for side in ['a', 'b'] %}
union all

select o.heading_{{ side }}, o.partner, 'pair side {{ side }} at another rate' as problem
from {{ ref('list_pair_overlap') }} as o
join coverage as c on c.as_of = o.as_of and c.heading = o.heading_{{ side }} and c.partner = o.partner
where o.rate_heading_{{ side }} <> c.rate_heading or o.rate_kind_{{ side }} is distinct from c.rate_kind
   or o.points_{{ side }} is distinct from c.points
{% endfor %}
