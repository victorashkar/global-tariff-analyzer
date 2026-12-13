-- Three product lists at once. For each partner, WITS product group and set of three live list headings (A before
-- B before C in number), the dollars of the partner's US imports on each of the seven parts the three lists cut a
-- group's trade into, worked out unit by unit on the split of int_list_units, the split scenario_list_coverage and
-- list_pair_overlap use:
--
--   a_only   on A, not on B nor C        ab_only  on A and B, not on C
--   b_only   on B, not on A nor C        ac_only  on A and C, not on B
--   c_only   on C, not on A nor B        bc_only  on B and C, not on A        abc  on all three
--
-- For each 6-digit code, with the weights of the units each list or set of lists names (int_list_units):
--
--   list_a  = sum of value_usd * weight(on A)              ab  = sum of value_usd * weight(on A and on B)
--   abc     = sum of value_usd * weight(on A, B and C)     and the same for list_b, list_c, ac and bc
--
--   a_only  = list_a - ab - ac + abc       ab_only = ab - abc       abc = abc
--   b_only  = list_b - ab - bc + abc       ac_only = ac - abc
--   c_only  = list_c - ac - bc + abc       bc_only = bc - abc
--
-- union_usd, the dollars on any of the three, is summed on its own from the units any list names, so that the test
-- that the seven parts add up to it checks the arithmetic instead of restating it. A good on two or three lists sits
-- in one part only: its dollars are counted once, and what it pays is the rule of the lists it is on.
--
-- Which sets of three. Each of the three pairs must be a pair list_pair_overlap takes (int_list_pair_rules: live
-- headings, and a list a user states a condition for only where a proclamation settles the pair), all three must
-- reach the partner, and the three lists must name at least one unit in common. Where they name none, the part on
-- all three is empty and the other six are the pairs' and lists' own (list_pair_overlap, scenario_list_coverage);
-- writing every such set out (thousands of them) would add nothing those two marts do not hold. A group appears
-- where any of the three lists names some of its trade.
--
-- What a good on all three pays. Each pair's rule is list_pair_overlap's (int_list_pair_rules: the seed
-- stacking_rules first, then the headings' exceptions and the notes' "not subject to" and mutually exclusive
-- headings): on_ab, on_ac and on_bc. A good on all three is still on each of the three pairs, so:
--
--   a heading is not charged when another of the three leaves it out ('A only' or 'B only' in a pair: car parts
--   are "not subject to" the metals duty of 9903.82.02, so a steel car part of China on the section 301 list 3 pays
--   the car parts and section 301 duties, not the metals duty);
--   the headings left are charged by the rules of their pairs:
--       every pair 'both add'                           'all three add' (three left) or 'two add' (two left)
--       one pair 'one of the two' (truck and car parts, Proclamation 10984, clause (12)), the rest adding
--                                                       'one of two, plus the third' or 'one of the two'
--       one pair 'cap, then add' (the EU's certified drones against car parts), the rest adding
--                                                       'cap, then add': the cap comes first, the others on top
--       one heading left                                'one only'
--   and it is 'not settled' where any pair is, where every heading is left out by another, or where a set has both
--   a 'one of the two' and a 'cap, then add' pair.
--
-- charged names the headings charged ('A B C', 'B C', ...) and one_of the two of a 'one of the two' pair among them,
-- of which a good pays the larger (one heading's points, the same either way for truck and car parts). Each side is
-- charged the partner's own rate on its list (stg_partner_list_rates): rate_heading_x, rate_kind_x and points_x.
-- on_all_three_points is the points a good on all three pays above its column 1 rate where no charged side is a
-- partner's rate of kind 'total' and no cap is charged; otherwise it depends on the good's column 1 rate, which the
-- mart does not hold, and is blank (the app and the Power BI measure put the column 1 rate in).
with rules as (
    select * from {{ ref('int_list_pair_rules') }}
),

-- The units the three lists of a set all name. Only sets whose three pairs are rules are looked at.
named as (
    select distinct heading, unit from {{ ref('int_list_units') }}
),

common as (
    select a.heading as heading_a, b.heading as heading_b, c.heading as heading_c
    from named as a
    join named as b on b.unit = a.unit and a.heading < b.heading
    join named as c on c.unit = a.unit and b.heading < c.heading
    group by a.heading, b.heading, c.heading
),

triples as (
    select
        t.heading_a, t.heading_b, t.heading_c,
        ab.what_a, ab.what_b, ac.what_b as what_c,
        ab.program_a, ab.program_b, ac.program_b as program_c,
        ab.rate_kind_a, ab.rate_kind_b, ac.rate_kind_b as rate_kind_c,
        ab.points_a, ab.points_b, ac.points_b as points_c,
        ab.countries_a, ab.countries_b, ac.countries_b as countries_c,
        ab.on_both as on_ab, ac.on_both as on_ac, bc.on_both as on_bc,
        ab.on_both_basis as basis_ab, ac.on_both_basis as basis_ac, bc.on_both_basis as basis_bc,
        ab.rule_document as document_ab, ac.rule_document as document_ac, bc.rule_document as document_bc
    from common as t
    join rules as ab on ab.heading_a = t.heading_a and ab.heading_b = t.heading_b
    join rules as ac on ac.heading_a = t.heading_a and ac.heading_b = t.heading_c
    join rules as bc on bc.heading_a = t.heading_b and bc.heading_b = t.heading_c
),

-- Which headings a good on all three pays: those no other heading of the set leaves out.
charging as (
    select
        *,
        not (on_ab = 'B only' or on_ac = 'B only') as charged_a,
        not (on_ab = 'A only' or on_bc = 'B only') as charged_b,
        not (on_ac = 'A only' or on_bc = 'A only') as charged_c
    from triples
),

-- The rules of the pairs whose two headings are both charged.
counted as (
    select
        *,
        (case when charged_a then 1 else 0 end) + (case when charged_b then 1 else 0 end)
            + (case when charged_c then 1 else 0 end) as headings_charged,
        (case when charged_a and charged_b and on_ab = 'one of the two' then 1 else 0 end)
            + (case when charged_a and charged_c and on_ac = 'one of the two' then 1 else 0 end)
            + (case when charged_b and charged_c and on_bc = 'one of the two' then 1 else 0 end) as one_of_pairs,
        (case when charged_a and charged_b and on_ab = 'cap, then add' then 1 else 0 end)
            + (case when charged_a and charged_c and on_ac = 'cap, then add' then 1 else 0 end)
            + (case when charged_b and charged_c and on_bc = 'cap, then add' then 1 else 0 end) as cap_pairs,
        'not settled' in (on_ab, on_ac, on_bc) as any_unsettled
    from charging
),

ruled as (
    select
        *,
        case
            when any_unsettled or headings_charged = 0 or one_of_pairs > 1 or cap_pairs > 1
                 or (one_of_pairs = 1 and cap_pairs = 1) then 'not settled'
            when headings_charged = 1 then 'one only'
            when one_of_pairs = 1 and headings_charged = 3 then 'one of two, plus the third'
            when one_of_pairs = 1 then 'one of the two'
            when cap_pairs = 1 then 'cap, then add'
            when headings_charged = 3 then 'all three add'
            else 'two add'
        end as on_all_three,
        trim((case when charged_a then 'A ' else '' end) || (case when charged_b then 'B ' else '' end)
             || (case when charged_c then 'C' else '' end)) as charged,
        case
            when charged_a and charged_b and on_ab = 'one of the two' then 'A B'
            when charged_a and charged_c and on_ac = 'one of the two' then 'A C'
            when charged_b and charged_c and on_bc = 'one of the two' then 'B C'
            else ''
        end as one_of,
        case
            when charged_a and charged_b and on_ab = 'cap, then add' then 'A'
            when charged_a and charged_c and on_ac = 'cap, then add' then 'A'
            when charged_b and charged_c and on_bc = 'cap, then add' then 'B'
            else ''
        end as cap_side
    from counted
),

partners as (
    select distinct partner, year from {{ ref('stg_code_trade') }}
),

reach as (
    select
        r.heading_a, r.heading_b, r.heading_c, r.what_a, r.what_b, r.what_c, r.program_a, r.program_b, r.program_c,
        coalesce(oa.rate_heading, r.heading_a) as rate_heading_a,
        coalesce(ob.rate_heading, r.heading_b) as rate_heading_b,
        coalesce(oc.rate_heading, r.heading_c) as rate_heading_c,
        coalesce(oa.rate_kind, r.rate_kind_a) as rate_kind_a,
        coalesce(ob.rate_kind, r.rate_kind_b) as rate_kind_b,
        coalesce(oc.rate_kind, r.rate_kind_c) as rate_kind_c,
        coalesce(oa.points, r.points_a) as points_a,
        coalesce(ob.points, r.points_b) as points_b,
        coalesce(oc.points, r.points_c) as points_c,
        r.on_ab, r.on_ac, r.on_bc, r.basis_ab, r.basis_ac, r.basis_bc, r.document_ab, r.document_ac, r.document_bc,
        r.charged_a, r.charged_b, r.charged_c, r.on_all_three, r.charged, r.one_of, r.cap_side,
        t.partner, t.year
    from ruled as r
    cross join partners as t
    left join {{ ref('stg_partner_list_rates') }} as oa on oa.heading = r.heading_a and oa.partner = t.partner
    left join {{ ref('stg_partner_list_rates') }} as ob on ob.heading = r.heading_b and ob.partner = t.partner
    left join {{ ref('stg_partner_list_rates') }} as oc on oc.heading = r.heading_c and oc.partner = t.partner
    where {{ reaches('r.countries_a', 't.partner') }}
      and {{ reaches('r.countries_b', 't.partner') }}
      and {{ reaches('r.countries_c', 't.partner') }}
),

-- One row per set and unit any of its lists names, with whether each names it. A unit's weight does not depend on
-- the list.
triple_units as (
    select
        t.heading_a, t.heading_b, t.heading_c, u.hs6, u.unit,
        max(u.weight) as weight,
        max(case when u.heading = t.heading_a then 1 else 0 end) = 1 as on_a,
        max(case when u.heading = t.heading_b then 1 else 0 end) = 1 as on_b,
        max(case when u.heading = t.heading_c then 1 else 0 end) = 1 as on_c
    from triples as t
    join {{ ref('int_list_units') }} as u on u.heading in (t.heading_a, t.heading_b, t.heading_c)
    group by t.heading_a, t.heading_b, t.heading_c, u.hs6, u.unit
),

code_shares as (
    select
        heading_a, heading_b, heading_c, hs6,
        {{ ordered_sum('case when on_a then weight else 0.0 end', 'unit') }} as share_a,
        {{ ordered_sum('case when on_b then weight else 0.0 end', 'unit') }} as share_b,
        {{ ordered_sum('case when on_c then weight else 0.0 end', 'unit') }} as share_c,
        {{ ordered_sum('case when on_a and on_b then weight else 0.0 end', 'unit') }} as share_ab,
        {{ ordered_sum('case when on_a and on_c then weight else 0.0 end', 'unit') }} as share_ac,
        {{ ordered_sum('case when on_b and on_c then weight else 0.0 end', 'unit') }} as share_bc,
        {{ ordered_sum('case when on_a and on_b and on_c then weight else 0.0 end', 'unit') }} as share_abc,
        {{ ordered_sum('weight', 'unit') }} as share_union
    from triple_units
    group by heading_a, heading_b, heading_c, hs6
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

triple_sums as (
    select
        r.heading_a, r.heading_b, r.heading_c, r.partner, r.year, g.product_group,
        {{ ordered_sum('t.value_usd * s.share_a', 't.hs6') }} as list_a_usd,
        {{ ordered_sum('t.value_usd * s.share_b', 't.hs6') }} as list_b_usd,
        {{ ordered_sum('t.value_usd * s.share_c', 't.hs6') }} as list_c_usd,
        {{ ordered_sum('t.value_usd * s.share_ab', 't.hs6') }} as ab_usd,
        {{ ordered_sum('t.value_usd * s.share_ac', 't.hs6') }} as ac_usd,
        {{ ordered_sum('t.value_usd * s.share_bc', 't.hs6') }} as bc_usd,
        {{ ordered_sum('t.value_usd * s.share_abc', 't.hs6') }} as abc_usd,
        {{ ordered_sum('t.value_usd * s.share_union', 't.hs6') }} as union_usd,
        count(distinct case when s.share_abc > 0 then t.hs6 end) as codes_on_all_three
    from reach as r
    join code_shares as s on s.heading_a = r.heading_a and s.heading_b = r.heading_b and s.heading_c = r.heading_c
    join {{ ref('stg_code_trade') }} as t on t.partner = r.partner and t.year = r.year and t.hs6 = s.hs6
    join {{ ref('wits_groups') }} as g on substr(t.hs6, 1, 2) between g.first_chapter and g.last_chapter
    group by r.heading_a, r.heading_b, r.heading_c, r.partner, r.year, g.product_group
),

parts as (
    select
        r.*, i.product_group, i.first_chapter, i.imports_usd,
        s.list_a_usd, s.list_b_usd, s.list_c_usd, s.union_usd, s.codes_on_all_three,
        s.list_a_usd - s.ab_usd - s.ac_usd + s.abc_usd as a_only,
        s.list_b_usd - s.ab_usd - s.bc_usd + s.abc_usd as b_only,
        s.list_c_usd - s.ac_usd - s.bc_usd + s.abc_usd as c_only,
        s.ab_usd - s.abc_usd as ab_only,
        s.ac_usd - s.abc_usd as ac_only,
        s.bc_usd - s.abc_usd as bc_only,
        s.abc_usd as abc
    from reach as r
    join triple_sums as s on s.heading_a = r.heading_a and s.heading_b = r.heading_b and s.heading_c = r.heading_c
                         and s.partner = r.partner and s.year = r.year
    join group_imports as i on i.partner = s.partner and i.year = s.year and i.product_group = s.product_group
)

-- Each part is rounded to the cent and to nine places of the group's imports; adding 0.0 turns a rounded -0.0
-- (a part that is zero but for floating point) into 0.0.
select
    a.as_of,
    heading_a, heading_b, heading_c, what_a, what_b, what_c, program_a, program_b, program_c,
    points_a, points_b, points_c,
    partner, year, product_group,
    round(imports_usd, 2) as imports_usd,
    round(list_a_usd, 2) as list_a_usd,
    round(list_b_usd, 2) as list_b_usd,
    round(list_c_usd, 2) as list_c_usd,
    round(a_only, 2) + 0.0 as a_only_usd,
    round(b_only, 2) + 0.0 as b_only_usd,
    round(c_only, 2) + 0.0 as c_only_usd,
    round(ab_only, 2) + 0.0 as ab_only_usd,
    round(ac_only, 2) + 0.0 as ac_only_usd,
    round(bc_only, 2) + 0.0 as bc_only_usd,
    round(abc, 2) + 0.0 as abc_usd,
    round(union_usd, 2) as union_usd,
    round(a_only / imports_usd, 9) + 0.0 as a_only_share,
    round(b_only / imports_usd, 9) + 0.0 as b_only_share,
    round(c_only / imports_usd, 9) + 0.0 as c_only_share,
    round(ab_only / imports_usd, 9) + 0.0 as ab_only_share,
    round(ac_only / imports_usd, 9) + 0.0 as ac_only_share,
    round(bc_only / imports_usd, 9) + 0.0 as bc_only_share,
    round(abc / imports_usd, 9) + 0.0 as abc_share,
    codes_on_all_three,
    on_ab, on_ac, on_bc,
    on_all_three, charged, one_of,
    case when on_all_three <> 'not settled' and cap_side = ''
          and (not charged_a or rate_heading_a = heading_a or rate_kind_a = 'additive')
          and (not charged_b or rate_heading_b = heading_b or rate_kind_b = 'additive')
          and (not charged_c or rate_heading_c = heading_c or rate_kind_c = 'additive')
          and (one_of = ''
               or (one_of = 'A B' and points_a = points_b)
               or (one_of = 'A C' and points_a = points_c)
               or (one_of = 'B C' and points_b = points_c)) then
        (case when charged_a then points_a else 0 end) + (case when charged_b then points_b else 0 end)
        + (case when charged_c then points_c else 0 end)
        - (case one_of when 'A B' then points_a when 'A C' then points_a when 'B C' then points_b else 0 end)
    end as on_all_three_points,
    case when cap_side = 'A' then points_a when cap_side = 'B' then points_b end as cap_points,
    -- The pairs' rules in short; each pair's full basis, with the quoted sentence, is list_pair_overlap's.
    'A and B: ' || on_ab || '; A and C: ' || on_ac || '; B and C: ' || on_bc as on_all_three_basis,
    trim(document_ab || case when document_ac not in ('', document_ab) then ' ' || document_ac else '' end
         || case when document_bc not in ('', document_ab, document_ac) then ' ' || document_bc else '' end)
        as on_all_three_documents,
    rate_heading_a, rate_heading_b, rate_heading_c,
    rate_kind_a, rate_kind_b, rate_kind_c
from parts
cross join as_of as a
where imports_usd > 0 and union_usd > 0
order by heading_a, heading_b, heading_c, partner, first_chapter
