-- Any number of product lists at once. For each set of live list headings that all name some unit in common, each
-- partner they all reach and each WITS product group, the dollars of the partner's US imports on each exclusive
-- part of the set: the goods on exactly those lists of the set and on no other list of it. A set of n lists has
-- 2^n - 1 such parts (3 for two lists, 7 for three, 15 for four, 31 for five), and every listed dollar sits in
-- exactly one of them, so the parts add up to the dollars on any list of the set (union_usd) with nothing counted
-- twice. One row per set, partner, group and part the group's trade has units in.
--
-- The split is int_list_units', the one scenario_list_coverage, list_pair_overlap and list_triple_overlap use. A
-- part is written as a bitmask over the set's lists in number order: list 1 (the lowest heading) is bit 1, list 2
-- bit 2, list 3 bit 4, list 4 bit 8. A unit's mask is the sum of the bits of the lists of the set that name it, so a
-- unit on lists 1, 2 and 4 of a set of four is in part 1 + 2 + 8 = 11, whatever else it is. For each 6-digit code:
--
--   share of part m  = sum of the weights of the code's units whose mask is m
--   part_usd         = sum over the group's codes of value_usd * share of part m
--
-- where list_pair_overlap and list_triple_overlap add and take away overlaps (A only = A - AB - AC + ABC), this
-- counts each unit straight into its one part, which is what lets n be any size. union_usd is summed on its own,
-- from every unit any list of the set names, so that the test that the parts add up to it checks the arithmetic.
--
-- Which sets. The sets are those of int_list_units: every set of two or more live headings that one unit is
-- named by (all of a unit's lists, and every smaller set of them), each of whose pairs is a row of
-- int_list_pair_rules (a list a user states a condition for only where a proclamation settles the pair), and that
-- all reach the partner. A set whose lists name no unit in common would have an empty part on all of them, and its
-- smaller parts are the smaller sets' own; so for two lists this holds the pairs of list_pair_overlap that share a
-- unit, for three the sets of list_triple_overlap, and the larger sets beside them.
--
-- What a good in a part pays: the pair rules of int_list_pair_rules folded over the lists of the part (the seed
-- stacking_rules first, then the headings' exceptions and the notes), as list_triple_overlap does for three:
--
--   a list of the part is not charged when another list of the part leaves it out ('A only' or 'B only');
--   'not settled' when any pair of the part is, when every list is left out, or when the part has more than one
--   'one of the two' pair, more than one 'cap, then add' pair, or one of each among the lists charged;
--   otherwise 'one only' (one list charged), 'one of the two' or 'one of two, plus the others' (a mutually
--   exclusive pair among those charged: a good pays the larger of the two, the rest on top), 'cap, then add' (the
--   cap first, the others on top), 'all add' (every list of the part charged and added) or 'the others add' (a
--   list left out, the rest added).
--
-- charged names the headings charged, one_of the two of a 'one of the two' pair among them, cap_heading the cap of
-- a 'cap, then add' pair (int_list_set_parts). Each list is charged the partner's own rate on it
-- (int_list_set_reach). part_points is what a good in the part pays above its column 1 rate where that does not
-- depend on the column 1 rate: the points of the lists charged added, less the smaller of a mutually exclusive
-- pair, whose two must then be equal. It is blank where a charged list is a partner's rate of kind 'total' (Japan's
-- car parts, 15% in all), a cap is charged, the mutually exclusive pair differs or the part is 'not settled'; the
-- mart list_set_rates gives each list of a part with the partner's rate, from which the app and the Power BI measure
-- work the points out for a column 1 rate, max(0, points - column 1) for a rate of kind 'total'.
with parts as (
    select * from {{ ref('int_list_set_parts') }}
),

part_rules as (
    select distinct list_set, lists, mask, part, part_lists, on_part, charged_headings, one_of, cap_heading
    from parts
),

reach as (
    select * from {{ ref('int_list_set_reach') }}
),

set_partners as (
    select distinct list_set, partner, year from reach
),

part_points as (
    select
        p.list_set, p.mask, r.partner,
        sum(case when p.charged then r.points else 0 end)
            - coalesce(min(case when p.in_one_of then r.points end), 0) as points,
        sum(case when p.charged and r.rate_kind <> 'additive' then 1 else 0 end) as not_additive,
        coalesce(max(case when p.in_one_of then r.points end) - min(case when p.in_one_of then r.points end), 0)
            as one_of_spread
    from parts as p
    join reach as r on r.list_set = p.list_set and r.heading = p.heading
    group by p.list_set, p.mask, r.partner
),

-- Each unit any list of a set names, with its part: the sum of the bits of the set's lists that name it.
unit_masks as (
    select m.list_set, u.hs6, u.unit, max(u.weight) as weight, cast(sum(m.bit) as integer) as mask
    from {{ ref('int_list_set_members') }} as m
    join (select distinct heading, hs6, unit, weight from {{ ref('int_list_units') }}) as u on u.heading = m.heading
    group by m.list_set, u.hs6, u.unit
),

code_parts as (
    select list_set, hs6, mask, {{ ordered_sum('weight', 'unit') }} as share
    from unit_masks
    group by list_set, hs6, mask
),

code_union as (
    select list_set, hs6, {{ ordered_sum('weight', 'unit') }} as share
    from unit_masks
    group by list_set, hs6
),

as_of as (
    select cast(greatest(cast({{ json_field('lists', 'retrieved') }} as date),
                         cast({{ json_field('comtrade', 'retrieved') }} as date)) as date) as as_of
    from {{ source('stored', 'manifest') }}
),

group_imports as (
    select
        t.partner, t.year, g.product_group, g.first_chapter,
        {{ ordered_sum('t.value_usd', 't.hs6') }} as imports_usd
    from {{ ref('stg_code_trade') }} as t
    join {{ ref('wits_groups') }} as g on substr(t.hs6, 1, 2) between g.first_chapter and g.last_chapter
    group by t.partner, t.year, g.product_group, g.first_chapter
),

group_union as (
    select
        r.list_set, r.partner, r.year, g.product_group,
        {{ ordered_sum('t.value_usd * s.share', 't.hs6') }} as union_usd
    from set_partners as r
    join code_union as s on s.list_set = r.list_set
    join {{ ref('stg_code_trade') }} as t on t.partner = r.partner and t.year = r.year and t.hs6 = s.hs6
    join {{ ref('wits_groups') }} as g on substr(t.hs6, 1, 2) between g.first_chapter and g.last_chapter
    group by r.list_set, r.partner, r.year, g.product_group
),

group_parts as (
    select
        r.list_set, r.partner, r.year, g.product_group, s.mask,
        {{ ordered_sum('t.value_usd * s.share', 't.hs6') }} as part_usd,
        count(distinct case when s.share > 0 then t.hs6 end) as codes
    from set_partners as r
    join code_parts as s on s.list_set = r.list_set
    join {{ ref('stg_code_trade') }} as t on t.partner = r.partner and t.year = r.year and t.hs6 = s.hs6
    join {{ ref('wits_groups') }} as g on substr(t.hs6, 1, 2) between g.first_chapter and g.last_chapter
    group by r.list_set, r.partner, r.year, g.product_group, s.mask
)

-- Each part is rounded to the cent and to nine places of the group's imports; adding 0.0 turns a rounded -0.0
-- into 0.0.
select
    a.as_of,
    p.list_set, rp.lists, p.partner, p.year, p.product_group,
    p.mask, rp.part, rp.part_lists,
    round(i.imports_usd, 2) as imports_usd,
    round(u.union_usd, 2) as union_usd,
    round(p.part_usd, 2) + 0.0 as part_usd,
    round(p.part_usd / i.imports_usd, 9) + 0.0 as part_share,
    p.codes,
    rp.on_part, rp.charged_headings, rp.one_of, rp.cap_heading,
    case when rp.on_part <> 'not settled' and rp.cap_heading = '' and pp.not_additive = 0 and pp.one_of_spread = 0
         then pp.points end as part_points
from group_parts as p
join part_rules as rp on rp.list_set = p.list_set and rp.mask = p.mask
join part_points as pp on pp.list_set = p.list_set and pp.mask = p.mask and pp.partner = p.partner
join group_union as u on u.list_set = p.list_set and u.partner = p.partner and u.year = p.year
                     and u.product_group = p.product_group
join group_imports as i on i.partner = p.partner and i.year = p.year and i.product_group = p.product_group
cross join as_of as a
where i.imports_usd > 0 and u.union_usd > 0
order by p.list_set, p.partner, i.first_chapter, p.mask
