-- Each list's dollars in a pair (A only + both, B only + both) must be the dollars the mart
-- scenario_list_coverage gives that list alone, for the same date, partner and group: the two marts split the
-- trade alike (int_list_units). Rows returned fail.
{% for side in ['a', 'b'] %}
select o.heading_{{ side }} as heading, o.partner, o.product_group, o.list_{{ side }}_usd as in_pair, c.covered_usd as alone
from {{ ref('list_pair_overlap') }} as o
left join {{ ref('scenario_list_coverage') }} as c
  on c.as_of = o.as_of and c.heading = o.heading_{{ side }} and c.partner = o.partner
 and c.product_group = o.product_group
where c.covered_usd is null
   or abs(o.list_{{ side }}_usd - c.covered_usd) > 0.01
   or abs(o.{{ side }}_only_usd + o.both_usd - c.covered_usd) > 0.02
{% if not loop.last %}union all{% endif %}
{% endfor %}
