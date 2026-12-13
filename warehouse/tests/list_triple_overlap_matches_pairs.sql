-- Each pair of a set of three must agree with list_pair_overlap, for the same date, partner and group: the dollars
-- on both lists of the pair are its part on those two only plus the part on all three, and the dollars on one list
-- of the pair but not the other are that list's part alone plus its part with the third list only. Where the pair
-- mart has no row (neither list of the pair names the group's trade) those dollars must be zero. Each side of a
-- comparison adds up to three rounded figures, so up to 3 cents may differ. Each pair's rule must be the pair mart's.
-- Rows returned fail.
{% for x, y, z in [('a', 'b', 'c'), ('a', 'c', 'b'), ('b', 'c', 'a')] %}
{%- set xy = x ~ y -%}{%- set xz = [x, z] | sort | join -%}{%- set yz = [y, z] | sort | join -%}
select o.heading_a, o.heading_b, o.heading_c, o.partner, o.product_group, '{{ x }} and {{ y }}' as pair
from {{ ref('list_triple_overlap') }} as o
left join {{ ref('list_pair_overlap') }} as p
  on p.as_of = o.as_of and p.heading_a = o.heading_{{ x }} and p.heading_b = o.heading_{{ y }}
 and p.partner = o.partner and p.product_group = o.product_group
where abs(o.{{ xy }}_only_usd + o.abc_usd - coalesce(p.both_usd, 0)) > 0.03
   or abs(o.{{ x }}_only_usd + o.{{ xz }}_only_usd - coalesce(p.a_only_usd, 0)) > 0.03
   or abs(o.{{ y }}_only_usd + o.{{ yz }}_only_usd - coalesce(p.b_only_usd, 0)) > 0.03
   or (p.on_both is not null and p.on_both <> o.on_{{ xy }})
{% if not loop.last %}union all{% endif %}
{% endfor %}
