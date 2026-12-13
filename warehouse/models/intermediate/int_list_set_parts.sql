-- What a good in each exclusive part of a set of lists pays, one row per set, part and list of the part. A part is
-- the goods on exactly some lists of the set and on no other list of it, written as the sum of its lists' bits
-- (int_list_set_members); only the parts some unit of int_list_units falls in are here.
--
-- The pair rules of int_list_pair_rules (the seed stacking_rules first, then the headings' exceptions and the notes)
-- are folded over the lists of the part, as list_triple_overlap does for three:
--
--   a list of the part is not charged when another list of the part leaves it out (a pair 'A only' or 'B only'):
--   charged is false for it;
--   on_part is 'not settled' when any pair of the part is, when every list is left out, or when the lists charged
--   have more than one 'one of the two' pair, more than one 'cap, then add' pair, or one of each;
--   otherwise 'one only' (one list charged), 'one of the two' or 'one of two, plus the others' (a mutually exclusive
--   pair among those charged: a good pays the larger of the two, the others on top), 'cap, then add' (the cap
--   first, the others on top), 'all add' (every list of the part charged and added) or 'the others add' (a list
--   left out, the rest added).
--
-- A part of one list is 'one only'; a part of two has the pair's rule ('both add' is 'all add', 'A only' and
-- 'B only' are 'one only' with the kept heading charged). charged_headings names the headings charged, one_of the
-- two of a 'one of the two' pair among them (in_one_of marks them), cap_heading the cap of a 'cap, then add' pair.
-- tariffatlas/list_sets.py folds the same rules in Python for the Spark job and the app.
with members as (
    select * from {{ ref('int_list_set_members') }}
),

rules as (
    select * from {{ ref('int_list_pair_rules') }}
),

masks as (
    select distinct m.list_set, u.unit, cast(sum(m.bit) as integer) as mask
    from members as m
    join (select distinct heading, unit from {{ ref('int_list_units') }}) as u on u.heading = m.heading
    group by m.list_set, u.unit
),

part_members as (
    select p.list_set, p.mask, m.heading
    from (select distinct list_set, mask from masks) as p
    join members as m on m.list_set = p.list_set and mod(cast(floor(p.mask / m.bit) as integer), 2) = 1
),

part_pairs as (
    select a.list_set, a.mask, r.heading_a, r.heading_b, r.on_both
    from part_members as a
    join part_members as b on b.list_set = a.list_set and b.mask = a.mask and a.heading < b.heading
    join rules as r on r.heading_a = a.heading and r.heading_b = b.heading
),

charging as (
    select
        m.list_set, m.mask, m.heading,
        not exists (
            select 1 from part_pairs as p
            where p.list_set = m.list_set and p.mask = m.mask
              and ((p.heading_a = m.heading and p.on_both = 'B only')
                   or (p.heading_b = m.heading and p.on_both = 'A only'))
        ) as charged
    from part_members as m
),

charged_pairs as (
    select p.*
    from part_pairs as p
    join charging as a on a.list_set = p.list_set and a.mask = p.mask and a.heading = p.heading_a and a.charged
    join charging as b on b.list_set = p.list_set and b.mask = p.mask and b.heading = p.heading_b and b.charged
),

unsettled as (
    select list_set, mask, max(case when on_both = 'not settled' then 1 else 0 end) as unsettled
    from part_pairs
    group by list_set, mask
),

special as (
    select
        list_set, mask,
        sum(case when on_both = 'one of the two' then 1 else 0 end) as one_of_pairs,
        sum(case when on_both = 'cap, then add' then 1 else 0 end) as cap_pairs,
        max(case when on_both = 'one of the two' then heading_a || ' ' || heading_b end) as one_of,
        max(case when on_both = 'cap, then add' then heading_a end) as cap_heading
    from charged_pairs
    group by list_set, mask
),

part_rules as (
    select
        c.list_set, c.mask,
        count(*) as part_lists,
        sum(case when c.charged then 1 else 0 end) as lists_charged,
        {{ sorted_distinct_agg('c.heading', ' ') }} as part,
        coalesce({{ sorted_distinct_agg('case when c.charged then c.heading end', ' ') }}, '') as charged_headings,
        max(coalesce(u.unsettled, 0)) as unsettled,
        max(coalesce(o.one_of_pairs, 0)) as one_of_pairs,
        max(coalesce(o.cap_pairs, 0)) as cap_pairs,
        max(coalesce(o.one_of, '')) as one_of,
        max(coalesce(o.cap_heading, '')) as cap_heading
    from charging as c
    left join unsettled as u on u.list_set = c.list_set and u.mask = c.mask
    left join special as o on o.list_set = c.list_set and o.mask = c.mask
    group by c.list_set, c.mask
)

select
    c.list_set, m.lists, c.mask, r.part, r.part_lists, c.heading, c.charged,
    {{ has_word('r.one_of', 'c.heading') }} as in_one_of,
    case
        when r.unsettled = 1 or r.lists_charged = 0 or r.one_of_pairs > 1 or r.cap_pairs > 1
             or (r.one_of_pairs = 1 and r.cap_pairs = 1) then 'not settled'
        when r.lists_charged = 1 then 'one only'
        when r.one_of_pairs = 1 and r.lists_charged > 2 then 'one of two, plus the others'
        when r.one_of_pairs = 1 then 'one of the two'
        when r.cap_pairs = 1 then 'cap, then add'
        when r.lists_charged = r.part_lists then 'all add'
        else 'the others add'
    end as on_part,
    r.charged_headings, r.one_of, r.cap_heading
from charging as c
join part_rules as r on r.list_set = c.list_set and r.mask = c.mask
join members as m on m.list_set = c.list_set and m.heading = c.heading
