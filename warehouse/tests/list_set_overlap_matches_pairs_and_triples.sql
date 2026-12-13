-- For two lists the parts must be list_pair_overlap's (part 1 A only, 2 B only, 3 both) and for three lists
-- list_triple_overlap's (1 A only, 2 B only, 4 C only, 3 A and B only, 5 A and C only, 6 B and C only, 7 all three),
-- for the same date, partner and group; a part the set mart has no row for must be zero there. Each side of a
-- comparison is rounded to the cent and worked out differently (by mask here, by adding and taking away overlaps
-- there), so a cent may differ. The rule of a part on two lists must be the pair's ('both add' is 'all add', 'A only'
-- and 'B only' are 'one only' charging the heading kept), and the rule of the part on all three the triple's, with
-- the same headings charged. Rows returned fail.
with parts as (
    select * from {{ ref('list_set_overlap') }}
),

pairs as (
    select p.as_of, p.heading_a || ' ' || p.heading_b as list_set, p.partner, p.product_group, m.mask,
           case m.mask when 1 then p.a_only_usd when 2 then p.b_only_usd else p.both_usd end as usd
    from {{ ref('list_pair_overlap') }} as p
    cross join (select 1 as mask union all select 2 union all select 3) as m
),

triples as (
    select t.as_of, t.heading_a || ' ' || t.heading_b || ' ' || t.heading_c as list_set, t.partner, t.product_group,
           m.mask,
           case m.mask when 1 then t.a_only_usd when 2 then t.b_only_usd when 4 then t.c_only_usd
                       when 3 then t.ab_only_usd when 5 then t.ac_only_usd when 6 then t.bc_only_usd
                       else t.abc_usd end as usd
    from {{ ref('list_triple_overlap') }} as t
    cross join (select 1 as mask union all select 2 union all select 3 union all select 4 union all select 5
                union all select 6 union all select 7) as m
),

expected as (
    select * from pairs
    where exists (select 1 from parts as s where s.as_of = pairs.as_of and s.list_set = pairs.list_set
                  and s.partner = pairs.partner and s.product_group = pairs.product_group)
    union all
    select * from triples
),

pair_rules as (
    select heading_a || ' ' || heading_b as part,
           case on_both when 'both add' then 'all add' when 'A only' then 'one only' when 'B only' then 'one only'
                        else on_both end as on_part,
           case on_both when 'A only' then heading_a when 'B only' then heading_b
                        else heading_a || ' ' || heading_b end as charged_headings
    from {{ ref('int_list_pair_rules') }}
),

triple_rules as (
    select distinct
        as_of, heading_a || ' ' || heading_b || ' ' || heading_c as list_set,
        case on_all_three when 'all three add' then 'all add' when 'two add' then 'the others add'
                          when 'one of two, plus the third' then 'one of two, plus the others'
                          else on_all_three end as on_part,
        replace(replace(replace(charged, 'A', heading_a), 'B', heading_b), 'C', heading_c) as charged_headings
    from {{ ref('list_triple_overlap') }}
)

select e.list_set, e.partner, e.product_group, cast(e.mask as varchar) as failed
from expected as e
left join parts as s
  on s.as_of = e.as_of and s.list_set = e.list_set and s.partner = e.partner and s.product_group = e.product_group
 and s.mask = e.mask
where abs(coalesce(s.part_usd, 0) - e.usd) > 0.011
union all
select s.list_set, s.partner, s.product_group, 'rule of ' || s.part as failed
from parts as s
join pair_rules as r on r.part = s.part
where s.part_lists = 2 and (s.on_part <> r.on_part or (r.on_part <> 'not settled' and s.charged_headings <> r.charged_headings))
union all
select s.list_set, s.partner, s.product_group, 'rule on all three' as failed
from parts as s
join triple_rules as r on r.as_of = s.as_of and r.list_set = s.list_set
where s.lists = 3 and s.mask = 7 and (s.on_part <> r.on_part or s.charged_headings <> r.charged_headings)
union all
select s.list_set, s.partner, s.product_group, 'one list' as failed
from parts as s
where s.part_lists = 1 and (s.on_part <> 'one only' or s.charged_headings <> s.part)
