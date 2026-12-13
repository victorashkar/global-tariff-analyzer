-- The exclusive parts of a set must add up to the dollars on any list of the set, which the mart sums on its own
-- from every unit any list names. Each part and the union are rounded to the cent, so half a cent per figure may
-- differ. Each list's dollars, the parts it is in added up, must be what scenario_list_coverage gives that list
-- alone, for the same date, partner and group. Rows returned fail.
with sums as (
    select as_of, list_set, partner, product_group, max(union_usd) as union_usd, max(imports_usd) as imports_usd,
           sum(part_usd) as parts_usd, sum(part_share) as parts_share, count(*) as parts
    from {{ ref('list_set_overlap') }}
    group by as_of, list_set, partner, product_group
),

lists as (
    select o.as_of, o.list_set, o.partner, o.product_group, m.heading, sum(o.part_usd) as list_usd, count(*) as parts
    from {{ ref('list_set_overlap') }} as o
    join {{ ref('int_list_set_members') }} as m
      on m.list_set = o.list_set and mod(cast(floor(o.mask / m.bit) as integer), 2) = 1
    group by o.as_of, o.list_set, o.partner, o.product_group, m.heading
)

select list_set, partner, product_group, 'parts' as failed
from sums
where abs(parts_usd - union_usd) > 0.005 * (parts + 1)
   or parts_share > 1.000000005
   or union_usd > imports_usd + 0.01
union all
select l.list_set, l.partner, l.product_group, 'list ' || l.heading as failed
from lists as l
left join {{ ref('scenario_list_coverage') }} as c
  on c.as_of = l.as_of and c.heading = l.heading and c.partner = l.partner and c.product_group = l.product_group
where abs(l.list_usd - coalesce(c.covered_usd, 0)) > 0.005 * (l.parts + 1)
