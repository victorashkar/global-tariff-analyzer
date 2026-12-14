-- The heading each unit of a conditional list falls to when the good does not meet the list's condition: one row
-- per conditional heading (int_condition_pairs) and unit of its list (int_list_units), with the paired heading that
-- names the unit and its rate, or none.
--
-- A paired heading that is a product list names the units of its list; one that names the conditional list's own
-- codes (paired_reach 'the same codes') names every unit of it. A unit two paired headings name is one whose code
-- does not show which (a drone of 8806 with thermal imaging is under 9903.08.21, without under 9903.08.22): the two
-- are a 'one of the two' pair (int_list_pair_rules, note 43(a)), and the importer claims one. paired_heading and
-- paired_points are then the higher of the two, the most the good could owe and what the app charges by default,
-- paired_heading_lower and paired_points_lower the lower, which an importer claiming the lower pays; with one paired
-- heading the two are the same. paired_rule says which: 'one heading', 'one of the two', or 'none' where no paired
-- heading names the unit (an uncertified truck part of 9903.74.09's list: 9903.74.08 names none of them), which then
-- pays only what a good off every list pays.
--
-- The rates are the paired headings' own (stg_headings): every one is additive or charges nothing (9903.91.13 and
-- 9903.91.15, "The duty provided in the applicable subheading"), and none has a partner's own rate
-- (stg_partner_list_rates), both held by tests, so a paired part's points never depend on a column 1 rate.
with pairs as (
    select * from {{ ref('int_condition_pairs') }}
),

paired as (
    select
        p.heading, h.htsno as paired_heading, h.rate_kind as paired_rate_kind, coalesce(h.points, 0.0) as paired_points,
        exists (select 1 from {{ ref('stg_lists') }} as l where l.heading = h.htsno) as has_list
    from pairs as p
    join {{ ref('stg_headings') }} as h on {{ has_word('p.paired_headings', 'h.htsno') }}
),

units as (
    select distinct u.heading, u.hs6, u.sub8, u.unit, u.weight
    from {{ ref('int_list_units') }} as u
    join pairs as p on p.heading = u.heading
),

naming as (
    select
        u.heading, u.unit, a.paired_heading, a.paired_rate_kind, a.paired_points,
        row_number() over (partition by u.heading, u.unit order by a.paired_points desc, a.paired_heading) as high,
        row_number() over (partition by u.heading, u.unit order by a.paired_points, a.paired_heading) as low,
        count(*) over (partition by u.heading, u.unit) as headings_naming
    from units as u
    join paired as a on a.heading = u.heading
    where not a.has_list
       or exists (select 1 from {{ ref('int_list_units') }} as o where o.heading = a.paired_heading and o.unit = u.unit)
)

select
    u.heading, u.hs6, u.sub8, u.unit, u.weight,
    coalesce(h.headings_naming, 0) as headings_naming,
    case when h.headings_naming is null then 'none'
         when h.headings_naming = 1 then 'one heading'
         else 'one of the two' end as paired_rule,
    h.paired_heading,
    h.paired_rate_kind,
    h.paired_points,
    l.paired_heading as paired_heading_lower,
    l.paired_points as paired_points_lower
from units as u
left join naming as h on h.heading = u.heading and h.unit = u.unit and h.high = 1
left join naming as l on l.heading = u.heading and l.unit = u.unit and l.low = 1
