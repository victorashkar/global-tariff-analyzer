-- The seven parts of a set of three lists must add up to the dollars on any of the three, which the mart sums on
-- its own from the units any list names; each of the eight is rounded to the cent, so up to 4 cents may differ.
-- Each list's dollars must be its four parts (A: A only, A and B only, A and C only, all three) and equal what
-- scenario_list_coverage gives that list alone. Rows returned fail.
select o.heading_a, o.heading_b, o.heading_c, o.partner, o.product_group, 'seven parts' as failed
from {{ ref('list_triple_overlap') }} as o
where abs(o.a_only_usd + o.b_only_usd + o.c_only_usd + o.ab_only_usd + o.ac_only_usd + o.bc_only_usd + o.abc_usd
          - o.union_usd) > 0.04
   or o.a_only_share + o.b_only_share + o.c_only_share + o.ab_only_share + o.ac_only_share + o.bc_only_share
      + o.abc_share > 1.000000004
{% for side, own, pair_1, pair_2 in [('a', 'a_only', 'ab_only', 'ac_only'), ('b', 'b_only', 'ab_only', 'bc_only'),
                                     ('c', 'c_only', 'ac_only', 'bc_only')] %}
union all
select o.heading_a, o.heading_b, o.heading_c, o.partner, o.product_group, 'list {{ side }}' as failed
from {{ ref('list_triple_overlap') }} as o
left join {{ ref('scenario_list_coverage') }} as c
  on c.as_of = o.as_of and c.heading = o.heading_{{ side }} and c.partner = o.partner
 and c.product_group = o.product_group
where abs(o.{{ own }}_usd + o.{{ pair_1 }}_usd + o.{{ pair_2 }}_usd + o.abc_usd - o.list_{{ side }}_usd) > 0.03
   or abs(o.list_{{ side }}_usd - coalesce(c.covered_usd, 0)) > 0.01
{% endfor %}
