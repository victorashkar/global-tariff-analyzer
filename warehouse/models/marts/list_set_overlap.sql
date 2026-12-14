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
--
-- A set holding a list given by a condition (only two-list sets do, a list of int_condition_pairs being paired only
-- where a proclamation settles it) carries, on the parts with that list, stated_heading, paired_usd (the part's
-- dollars its paired heading names, int_condition_units), paired_points and paired_points_lower (weighted, at the
-- higher and the lower of a 'one of the two' pair) and paired_on_part: what a good there pays if it does not meet the
-- condition, 'one only' on the list alone (the paired heading's points) and int_condition_pair_rules' rule beside
-- one other list. A set with a list that has a tariff-rate quota for the partner (int_quota_units) carries, on that
-- partner's parts with the list, quota_heading, quota_list (the list), quota_points and within_quota_usd, the
-- dollars charged at the quota's rate in place of the list's.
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

-- The list of a set given by a condition, if any (the test list_set_condition_parts holds at most one per set).
set_stated as (
    select m.list_set, m.heading
    from {{ ref('int_list_set_members') }} as m
    join {{ ref('int_condition_pairs') }} as c on c.heading = m.heading
),

paired_units as (
    select
        u.list_set, u.hs6, u.unit, u.weight, u.mask,
        c.paired_heading is not null as paired,
        coalesce(c.paired_points, 0.0) as paired_points,
        coalesce(c.paired_points_lower, 0.0) as paired_points_lower
    from unit_masks as u
    left join set_stated as ss on ss.list_set = u.list_set
    left join {{ ref('int_condition_units') }} as c on c.heading = ss.heading and c.unit = u.unit
),

code_parts as (
    select
        list_set, hs6, mask, {{ ordered_sum('weight', 'unit') }} as share,
        {{ ordered_sum('case when paired then weight else 0.0 end', 'unit') }} as paired_share,
        {{ ordered_sum('case when paired then weight * paired_points else 0.0 end', 'unit') }} as paired_point_share,
        {{ ordered_sum('case when paired then weight * paired_points_lower else 0.0 end', 'unit') }}
            as paired_point_share_lower
    from paired_units
    group by list_set, hs6, mask
),

-- What a good of a part with the conditional list pays when it does not meet the condition.
part_paired as (
    select
        p.list_set, p.mask, ss.heading as stated_heading,
        case
            when max(p.part_lists) = 1 then 'one only'
            when max(p.part_lists) = 2 then coalesce(max(cr.paired_on_both), 'not settled')
            else 'not settled'
        end as paired_on_part
    from parts as p
    join set_stated as ss on ss.list_set = p.list_set
    left join {{ ref('int_condition_pair_rules') }} as cr
        on cr.stated_heading = ss.heading and cr.other_heading = p.heading
    group by p.list_set, p.mask, ss.heading
    having max(case when p.heading = ss.heading then 1 else 0 end) = 1
),

-- The quota list's units within the quota's subheadings, by part, for the quota's partner.
quota_parts as (
    select
        u.list_set, q.partner, q.quota_heading, q.list_heading, q.quota_points, q.quota_fill, u.hs6, u.mask,
        {{ ordered_sum('u.weight', 'u.unit') }} as share
    from unit_masks as u
    join {{ ref('int_quota_units') }} as q on q.unit = u.unit and {{ has_word('u.list_set', 'q.list_heading') }}
    group by u.list_set, q.partner, q.quota_heading, q.list_heading, q.quota_points, q.quota_fill, u.hs6, u.mask
),

quota_sums as (
    select
        q.list_set, q.partner, t.year, g.product_group, q.mask, q.quota_heading, q.list_heading, q.quota_points,
        q.quota_fill, {{ ordered_sum('t.value_usd * q.share', 't.hs6') }} as quota_usd
    from quota_parts as q
    join {{ ref('stg_code_trade') }} as t on t.partner = q.partner and t.hs6 = q.hs6
    join {{ ref('wits_groups') }} as g on substr(t.hs6, 1, 2) between g.first_chapter and g.last_chapter
    group by q.list_set, q.partner, t.year, g.product_group, q.mask, q.quota_heading, q.list_heading, q.quota_points,
             q.quota_fill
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
        count(distinct case when s.share > 0 then t.hs6 end) as codes,
        {{ ordered_sum('t.value_usd * s.paired_share', 't.hs6') }} as paired_usd,
        {{ ordered_sum('t.value_usd * s.paired_point_share', 't.hs6') }} as paired_point_usd,
        {{ ordered_sum('t.value_usd * s.paired_point_share_lower', 't.hs6') }} as paired_point_usd_lower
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
         then pp.points end as part_points,
    coalesce(ap.stated_heading, '') as stated_heading,
    case when ap.stated_heading is not null then round(p.paired_usd, 2) + 0.0 end as paired_usd,
    case when ap.stated_heading is not null and p.paired_usd > 0
         then round(p.paired_point_usd / p.paired_usd, 9) end as paired_points,
    case when ap.stated_heading is not null and p.paired_usd > 0
         then round(p.paired_point_usd_lower / p.paired_usd, 9) end as paired_points_lower,
    coalesce(ap.paired_on_part, '') as paired_on_part,
    coalesce(qs.quota_heading, '') as quota_heading,
    coalesce(qs.list_heading, '') as quota_list,
    qs.quota_points,
    round(qs.quota_usd * qs.quota_fill, 2) + 0.0 as within_quota_usd
from group_parts as p
join part_rules as rp on rp.list_set = p.list_set and rp.mask = p.mask
join part_points as pp on pp.list_set = p.list_set and pp.mask = p.mask and pp.partner = p.partner
join group_union as u on u.list_set = p.list_set and u.partner = p.partner and u.year = p.year
                     and u.product_group = p.product_group
join group_imports as i on i.partner = p.partner and i.year = p.year and i.product_group = p.product_group
left join part_paired as ap on ap.list_set = p.list_set and ap.mask = p.mask
left join quota_sums as qs
    on qs.list_set = p.list_set and qs.partner = p.partner and qs.year = p.year
   and qs.product_group = p.product_group and qs.mask = p.mask
cross join as_of as a
where i.imports_usd > 0 and u.union_usd > 0
order by p.list_set, p.partner, i.first_chapter, p.mask
