-- Two product lists at once. For each partner, WITS product group and pair of live list headings (A before B
-- in number), the dollars of the partner's US imports on list A only, on list B only and on both, worked out
-- code by code on the split of int_list_units, the same split scenario_list_coverage uses:
--
--   both_usd     = sum over the group's codes of value_usd * (weights of the units both lists name)
--   a_only_usd   = list_a_usd - both_usd        list_a_usd = scenario_list_coverage.covered_usd of A
--   b_only_usd   = list_b_usd - both_usd
--   union_usd    = sum of value_usd * (weights of the units either list names), summed on its own, so that the
--                  test a_only + b_only + both = union checks the arithmetic instead of restating it.
--
-- Shares are of the group's imports. A pair appears for a partner only when both headings reach it (the
-- section 301 lists name China) and only for the groups where either list names some trade.
--
-- What a good on both lists pays. First, a rule a proclamation sets beyond the schedule's text (the seed
-- stacking_rules, each with the Federal Register sentence it rests on): where the seed has the pair, its on_both
-- holds, whatever the headings' text and notes would give. Proclamation 10984, clause (12), has a part on both the
-- truck parts list (9903.74.08) and the car parts list (9903.94.05) declared under one of the two duties; read
-- from the notes alone, the pair would have added both. Clause (9) gives passenger vehicles against trucks
-- (9903.94.01 and 9903.74.01) the same: a vehicle of 8704.60.00 pays the duty of its kind.
--
-- A cap is a rule of order. Heading 9903.08.24 holds a drone of the EU (and of Japan, Korea, Switzerland,
-- Liechtenstein and Taiwan) at "no higher than 15 percent ad valorem, including any duty rate under Column 1"
-- (Proclamation 11055, clause (4); note 43(d): the column 1 rate plus this heading's total 15). Applied after an
-- addition the cap would swallow it (15% in all); applied before, the addition comes on top (15% + 25). The
-- proclamation's clause (3) adds the drone duty to any other duty, so the seed says 'cap, then add':
--
--   on_both = 'cap, then add'   a good on both pays max(column 1, cap_points) + after_cap_points, in points
--                               above its column 1 rate max(0, cap_points - column 1) + after_cap_points
--
-- The column 1 rate is the good's own, which the mart does not hold, so on_both_points is blank there and
-- cap_points (A's, the cap) and after_cap_points (B's) say how to work it out; the app and the Power BI measure
-- put in the column 1 rate.
--
-- Otherwise the mart reads it from the headings' own text and from the notes. A heading
-- that begins "Except as provided (for) in headings ..." or "Except for products described in headings ..."
-- does not apply to goods of the headings it names; and a note that ends "... except that entries of <these
-- goods> shall not be subject to:" lists the headings whose duties the goods of its list do not pay
-- (stg_lists.not_subject_to; notes 33(a) and (f), 38(a) and (h), 39(a)). So:
--
--   B names A among its exceptions, or A's note says its goods are not subject to B
--                                         on_both = 'A only'    only A's duty is charged on the overlap
--   A names B among its exceptions, or B's note says its goods are not subject to A
--                                         on_both = 'B only'
--   the note says the two headings are mutually exclusive (note 43(a), stg_lists.exclusive_with)
--                                         on_both = 'one of the two'   one duty only, which one turning on a
--                                                               fact the code does not show (thermal imaging)
--   neither                               on_both = 'both add'  both are additive headings ("the duty provided
--                                                               in the applicable subheading + X%"), so the
--                                                               overlap pays A's points plus B's
--   both directions, or a heading that is not additive          on_both = 'not settled'
--
-- on_both_points: A's plus B's for 'both add', the one heading's for 'A only' and 'B only', and for 'one of the
-- two' the points both headings share (25 for truck and car parts), blank where they differ. Blank too where a
-- side is charged a partner's own rate of kind 'total' (Japan's 15% in all): its points above column 1 depend on the good's column 1 rate,
-- which the mart does not hold, so rate_kind_a and rate_kind_b say how to work it out (the app and the Power BI
-- measure put the column 1 rate in, max(0, points - column 1)). rate_heading_a and rate_heading_b name the heading
-- whose rate each side is charged.
--
-- A list a user has to state a condition for (stg_lists.statement: certified truck parts, chassis, cranes, the
-- certified drones of note 43(d)) is paired only where a proclamation's rule in the seed settles the pair (the
-- EU's and the UK's certified drones against the car parts list); otherwise a scenario takes it as its one list.
-- The pairs and their rule come from int_list_pair_rules, which list_triple_overlap reads as well.
--
-- The goods of such a list that do not meet its condition fall to its paired heading (int_condition_units: an
-- uncertified drone to 9903.08.21 or 9903.08.22). stated_heading names the side given by a condition ('' for none),
-- stated_only_paired_usd and both_paired_usd the dollars of its only part and of the part on both that a paired
-- heading names, with their weighted points (the higher of a 'one of the two' pair; _lower the lower), and
-- paired_on_both what such a good pays beside the other list (int_condition_pair_rules). The app charges a share s
-- meeting the condition by the pair's rule and (1 - s) of the paired dollars by paired_on_both.
--
-- Where one side has a tariff-rate quota for the partner (int_quota_units: the UK's cars under 9903.94.31),
-- quota_only_within_usd and both_within_usd are the dollars within the quota in that list's only part and in the
-- part on both (quota_list names the list), charged at quota_points in place of the list's own rate.
with pairs as (
    select
        r.*,
        case when ca.heading is not null then r.heading_a when cb.heading is not null then r.heading_b end
            as stated_heading
    from {{ ref('int_list_pair_rules') }} as r
    left join {{ ref('int_condition_pairs') }} as ca on ca.heading = r.heading_a
    left join {{ ref('int_condition_pairs') }} as cb on cb.heading = r.heading_b
),

partners as (
    select distinct partner, year from {{ ref('stg_code_trade') }}
),

-- Each side is charged the partner's own rate on its list where a heading sets one (stg_partner_list_rates, as in
-- scenario_list_coverage): Japan's car parts pay 9903.94.43's 15% in all, not 9903.94.05's 25 on top. What a good
-- on both pays (on_both) stays the rule of the two list headings: the agreed rate changes the rate, not whether
-- the two lists add up, exclude each other or cap.
reach as (
    select
        p.heading_a, p.heading_b, p.what_a, p.what_b, p.program_a, p.program_b,
        coalesce(oa.rate_heading, p.heading_a) as rate_heading_a,
        coalesce(ob.rate_heading, p.heading_b) as rate_heading_b,
        coalesce(oa.rate_kind, p.rate_kind_a) as rate_kind_a,
        coalesce(ob.rate_kind, p.rate_kind_b) as rate_kind_b,
        coalesce(oa.points, p.points_a) as points_a,
        coalesce(ob.points, p.points_b) as points_b,
        p.rate_kind_a as list_rate_kind_a, p.rate_kind_b as list_rate_kind_b,
        p.a_excepts_b, p.b_excepts_a, p.a_not_subject_to_b, p.b_not_subject_to_a, p.exclusive,
        p.rule_on_both, p.rule_document, p.rule_basis, p.on_both, p.on_both_basis,
        t.partner, t.year
    from pairs as p
    cross join partners as t
    left join {{ ref('stg_partner_list_rates') }} as oa on oa.heading = p.heading_a and oa.partner = t.partner
    left join {{ ref('stg_partner_list_rates') }} as ob on ob.heading = p.heading_b and ob.partner = t.partner
    where {{ reaches('p.countries_a', 't.partner') }}
      and {{ reaches('p.countries_b', 't.partner') }}
),

-- One row per pair and unit either list names, with whether each names it. A unit's weight does not depend on
-- the list, so the two rows of a unit both lists name carry the same weight.
pair_units as (
    select
        p.heading_a, p.heading_b, u.hs6, u.unit,
        max(u.weight) as weight,
        max(case when u.heading = p.heading_a then 1 else 0 end) = 1 as on_a,
        max(case when u.heading = p.heading_b then 1 else 0 end) = 1 as on_b
    from pairs as p
    join {{ ref('int_list_units') }} as u on u.heading in (p.heading_a, p.heading_b)
    group by p.heading_a, p.heading_b, u.hs6, u.unit
),

-- Each unit with whether the stated side's paired heading names it (and at what points) and whether it is on the
-- stated side only.
paired_units as (
    select
        u.heading_a, u.heading_b, u.hs6, u.unit, u.weight, u.on_a, u.on_b,
        c.paired_heading is not null as paired,
        coalesce(c.paired_points, 0.0) as paired_points,
        coalesce(c.paired_points_lower, 0.0) as paired_points_lower,
        (p.stated_heading = u.heading_a and u.on_a and not u.on_b)
            or (p.stated_heading = u.heading_b and u.on_b and not u.on_a) as stated_only
    from pair_units as u
    join pairs as p on p.heading_a = u.heading_a and p.heading_b = u.heading_b
    left join {{ ref('int_condition_units') }} as c on c.heading = p.stated_heading and c.unit = u.unit
),

code_shares as (
    select
        heading_a, heading_b, hs6,
        {{ ordered_sum('case when on_a then weight else 0.0 end', 'unit') }} as share_a,
        {{ ordered_sum('case when on_b then weight else 0.0 end', 'unit') }} as share_b,
        {{ ordered_sum('case when on_a and on_b then weight else 0.0 end', 'unit') }} as share_both,
        {{ ordered_sum('weight', 'unit') }} as share_union,
        {{ ordered_sum('case when stated_only and paired then weight else 0.0 end', 'unit') }} as share_stated_paired,
        {{ ordered_sum('case when stated_only and paired then weight * paired_points else 0.0 end', 'unit') }}
            as points_stated_paired,
        {{ ordered_sum('case when stated_only and paired then weight * paired_points_lower else 0.0 end', 'unit') }}
            as points_stated_paired_lower,
        {{ ordered_sum('case when on_a and on_b and paired then weight else 0.0 end', 'unit') }} as share_both_paired,
        {{ ordered_sum('case when on_a and on_b and paired then weight * paired_points else 0.0 end', 'unit') }}
            as points_both_paired,
        {{ ordered_sum('case when on_a and on_b and paired then weight * paired_points_lower else 0.0 end', 'unit') }}
            as points_both_paired_lower
    from paired_units
    group by heading_a, heading_b, hs6
),

-- The units of a quota list's partner within the quota's subheadings, by part: the quota list only, or both.
quota_code_shares as (
    select
        u.heading_a, u.heading_b, q.partner, q.quota_heading, q.list_heading, u.hs6,
        {{ ordered_sum('case when u.on_a and u.on_b then 0.0 else u.weight end', 'u.unit') }} as share_quota_only,
        {{ ordered_sum('case when u.on_a and u.on_b then u.weight else 0.0 end', 'u.unit') }} as share_quota_both
    from pair_units as u
    join {{ ref('int_quota_units') }} as q on q.unit = u.unit and q.list_heading in (u.heading_a, u.heading_b)
    group by u.heading_a, u.heading_b, q.partner, q.quota_heading, q.list_heading, u.hs6
),

quota_sums as (
    select
        q.heading_a, q.heading_b, q.partner, t.year, g.product_group, q.quota_heading, q.list_heading,
        {{ ordered_sum('t.value_usd * q.share_quota_only', 't.hs6') }} as quota_only_usd,
        {{ ordered_sum('t.value_usd * q.share_quota_both', 't.hs6') }} as quota_both_usd
    from quota_code_shares as q
    join {{ ref('stg_code_trade') }} as t on t.partner = q.partner and t.hs6 = q.hs6
    join {{ ref('wits_groups') }} as g on substr(t.hs6, 1, 2) between g.first_chapter and g.last_chapter
    group by q.heading_a, q.heading_b, q.partner, t.year, g.product_group, q.quota_heading, q.list_heading
),

as_of as (
    select cast(greatest(cast({{ json_field('lists', 'retrieved') }} as date),
                         cast({{ json_field('comtrade', 'retrieved') }} as date)) as date) as as_of
    from {{ source('stored', 'manifest') }}
),

-- A group's imports from a partner do not depend on the pair, so they are summed once here instead of once per
-- pair; the pair sums below then only walk the codes either list names (a code on neither adds 0 to every one of
-- them). Joining every pair to every traded code ran DuckDB out of memory once the lists grew to 24.
group_imports as (
    select
        t.partner, t.year, g.product_group, g.first_chapter,
        {{ ordered_sum('t.value_usd', 't.hs6') }} as imports_usd
    from {{ ref('stg_code_trade') }} as t
    join {{ ref('wits_groups') }} as g on substr(t.hs6, 1, 2) between g.first_chapter and g.last_chapter
    group by t.partner, t.year, g.product_group, g.first_chapter
),

pair_sums as (
    select
        r.heading_a, r.heading_b, r.partner, r.year, g.product_group,
        {{ ordered_sum('t.value_usd * s.share_a', 't.hs6') }} as list_a_usd,
        {{ ordered_sum('t.value_usd * s.share_b', 't.hs6') }} as list_b_usd,
        {{ ordered_sum('t.value_usd * s.share_both', 't.hs6') }} as both_usd,
        {{ ordered_sum('t.value_usd * s.share_union', 't.hs6') }} as union_usd,
        count(distinct case when s.share_both > 0 then t.hs6 end) as codes_on_both,
        {{ ordered_sum('t.value_usd * s.share_stated_paired', 't.hs6') }} as stated_only_paired_usd,
        {{ ordered_sum('t.value_usd * s.points_stated_paired', 't.hs6') }} as stated_only_paired_point_usd,
        {{ ordered_sum('t.value_usd * s.points_stated_paired_lower', 't.hs6') }} as stated_only_paired_point_usd_lower,
        {{ ordered_sum('t.value_usd * s.share_both_paired', 't.hs6') }} as both_paired_usd,
        {{ ordered_sum('t.value_usd * s.points_both_paired', 't.hs6') }} as both_paired_point_usd,
        {{ ordered_sum('t.value_usd * s.points_both_paired_lower', 't.hs6') }} as both_paired_point_usd_lower
    from reach as r
    join code_shares as s on s.heading_a = r.heading_a and s.heading_b = r.heading_b
    join {{ ref('stg_code_trade') }} as t on t.partner = r.partner and t.year = r.year and t.hs6 = s.hs6
    join {{ ref('wits_groups') }} as g on substr(t.hs6, 1, 2) between g.first_chapter and g.last_chapter
    group by r.heading_a, r.heading_b, r.partner, r.year, g.product_group
),

grouped as (
    select
        r.heading_a, r.heading_b, r.what_a, r.what_b, r.program_a, r.program_b, r.rate_kind_a, r.rate_kind_b,
        r.list_rate_kind_a, r.list_rate_kind_b, r.rate_heading_a, r.rate_heading_b,
        r.points_a, r.points_b, r.a_excepts_b, r.b_excepts_a, r.a_not_subject_to_b, r.b_not_subject_to_a,
        r.exclusive, r.rule_on_both, r.rule_document, r.rule_basis, r.on_both, r.on_both_basis,
        r.partner, r.year, i.product_group, i.first_chapter, i.imports_usd,
        p.list_a_usd, p.list_b_usd, p.both_usd, p.union_usd, p.codes_on_both,
        coalesce(pr.stated_heading, '') as stated_heading,
        coalesce(cp.paired_headings, '') as paired_headings,
        coalesce(cr.paired_on_both, '') as paired_on_both,
        p.stated_only_paired_usd, p.both_paired_usd,
        case when p.stated_only_paired_usd > 0 then p.stated_only_paired_point_usd / p.stated_only_paired_usd end
            as stated_only_paired_points,
        case when p.stated_only_paired_usd > 0 then p.stated_only_paired_point_usd_lower / p.stated_only_paired_usd end
            as stated_only_paired_points_lower,
        case when p.both_paired_usd > 0 then p.both_paired_point_usd / p.both_paired_usd end as both_paired_points,
        case when p.both_paired_usd > 0 then p.both_paired_point_usd_lower / p.both_paired_usd end
            as both_paired_points_lower,
        coalesce(q.quota_heading, '') as quota_heading,
        coalesce(q.list_heading, '') as quota_list,
        lq.quota_points, lq.quota_fill,
        coalesce(q.quota_only_usd, 0.0) * coalesce(lq.quota_fill, 0.0) as quota_only_within_usd,
        coalesce(q.quota_both_usd, 0.0) * coalesce(lq.quota_fill, 0.0) as both_within_usd
    from reach as r
    join pairs as pr on pr.heading_a = r.heading_a and pr.heading_b = r.heading_b
    join pair_sums as p on p.heading_a = r.heading_a and p.heading_b = r.heading_b
                       and p.partner = r.partner and p.year = r.year
    join group_imports as i on i.partner = p.partner and i.year = p.year and i.product_group = p.product_group
    left join {{ ref('int_condition_pairs') }} as cp on cp.heading = pr.stated_heading
    left join {{ ref('int_condition_pair_rules') }} as cr
        on cr.stated_heading = pr.stated_heading
       and cr.other_heading = case when pr.stated_heading = r.heading_a then r.heading_b else r.heading_a end
    left join quota_sums as q
        on q.heading_a = r.heading_a and q.heading_b = r.heading_b and q.partner = r.partner and q.year = r.year
       and q.product_group = i.product_group
    left join {{ ref('int_list_quotas') }} as lq on lq.quota_heading = q.quota_heading
)

select
    a.as_of,
    heading_a, heading_b, what_a, what_b, program_a, program_b, points_a, points_b,
    partner, year, product_group,
    round(imports_usd, 2) as imports_usd,
    round(list_a_usd, 2) as list_a_usd,
    round(list_b_usd, 2) as list_b_usd,
    round(list_a_usd - both_usd, 2) as a_only_usd,
    round(list_b_usd - both_usd, 2) as b_only_usd,
    round(both_usd, 2) as both_usd,
    round(union_usd, 2) as union_usd,
    round((list_a_usd - both_usd) / imports_usd, 9) as a_only_share,
    round((list_b_usd - both_usd) / imports_usd, 9) as b_only_share,
    round(both_usd / imports_usd, 9) as both_share,
    codes_on_both,
    on_both,
    case when (rate_heading_a = heading_a or rate_kind_a = 'additive')
          and (rate_heading_b = heading_b or rate_kind_b = 'additive') then
        case on_both
            when 'both add' then points_a + points_b
            when 'A only' then points_a
            when 'B only' then points_b
            when 'one of the two' then case when points_a = points_b then points_a end
        end
    end as on_both_points,
    case when on_both = 'cap, then add' then points_a end as cap_points,
    case when on_both = 'cap, then add' then points_b end as after_cap_points,
    on_both_basis,
    rule_document as on_both_document,
    rate_heading_a,
    rate_heading_b,
    rate_kind_a,
    rate_kind_b,
    stated_heading,
    paired_headings,
    round(stated_only_paired_usd, 2) + 0.0 as stated_only_paired_usd,
    round(both_paired_usd, 2) + 0.0 as both_paired_usd,
    round(stated_only_paired_points, 9) as stated_only_paired_points,
    round(stated_only_paired_points_lower, 9) as stated_only_paired_points_lower,
    round(both_paired_points, 9) as both_paired_points,
    round(both_paired_points_lower, 9) as both_paired_points_lower,
    paired_on_both,
    quota_heading,
    quota_list,
    quota_points,
    round(quota_fill, 9) as quota_fill,
    round(quota_only_within_usd, 2) + 0.0 as quota_only_within_usd,
    round(both_within_usd, 2) + 0.0 as both_within_usd
from grouped
cross join as_of as a
where imports_usd > 0 and union_usd > 0
order by heading_a, heading_b, partner, first_chapter
