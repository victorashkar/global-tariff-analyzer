{{ config(materialized='table') }}
-- Each 10-digit line Canada or Mexico sold the US in any month usmca_claims_monthly_hts10 holds (the chapters of
-- the var usmca_line_chapters), marked on or off:
--
--   on_vehicles      the passenger-vehicle list (9903.94.01, US note 33(b)), by the rule of int_vehicles_wood_lines
--   on_wood          the wood-product lists (9903.76.01 to 9903.76.03, note 37(b), (d) and (f)), the same rule
--                    (the macro mark_vehicles_wood: an entry of the list is a prefix of the line's number, while the
--                    heading is in force)
--   on_metals        the steel, aluminum and copper articles and their derivatives (9903.82.02, note 16(c))
--   on_trucks        medium- and heavy-duty vehicles and buses (9903.74.01 and 9903.74.02, note 38(b) and (c))
--   on_truck_parts   parts of medium- and heavy-duty vehicles (9903.74.08, note 38(i))
--   lists            every list heading that names the line, sorted, separated by spaces
--                    (int_usmca_hts10_list_marks), '' for none
--   on_note52        note 52's unconditional lists, by the rule of int_note52_line_shares (an entry of 2, 4, 6 or 8
--                    digits lifting the partner's country-wide heading is a prefix of the line's number, or an entry
--                    of 10 digits is the number itself, such as 4407.99.0295 and 8505.11.0070 of subdivision (b)), the
--                    same mark the covered shares the scenarios set the claimed share against are measured by
--
-- int_usmca_scopes reads the marks to give each line its own part in each scope, so a 6-digit code that holds goods
-- on a list and goods off it keeps the claims of each as filed. A table, not a view: it is read for every scope.
with lines as (
    select distinct partner, hts10, hs6 from {{ ref('usmca_claims_monthly_hts10') }}
),

marked as (
    {{ mark_vehicles_wood('lines', ['partner', 'hts10']) }}
),

list_marks as (
    select
        partner, hts10,
        {{ sorted_distinct_agg('heading', ' ') }} as lists,
        max(case when heading = '9903.82.02' then 1 else 0 end) = 1 as on_metals,
        max(case when heading in ('9903.74.01', '9903.74.02') then 1 else 0 end) = 1 as on_trucks,
        max(case when heading = '9903.74.08' then 1 else 0 end) = 1 as on_truck_parts
    from {{ ref('int_usmca_hts10_list_marks') }}
    group by partner, hts10
),

partner_headings as (
    select p.partner, h.htsno as heading
    from (select distinct partner from lines) as p
    join {{ ref('stg_headings') }} as h
      on h.htsno between '9903.05.20' and '9903.05.84' and {{ has_word('h.countries', 'p.partner') }}
),

on_note52 as (
    select distinct t.partner, t.hts10
    from lines as t
    join partner_headings as ph on ph.partner = t.partner
    join {{ ref('stg_note52_lists') }} as l
      on l.digits <= 10 and substr(t.hts10, 1, l.digits) = l.hts_prefix and {{ has_word('l.lifts', 'ph.heading') }}
)

select
    m.partner, m.hts10, m.hs6, m.vehicles_heading, m.wood_heading, m.on_vehicles, m.on_wood,
    coalesce(k.on_metals, false) as on_metals,
    coalesce(k.on_trucks, false) as on_trucks,
    coalesce(k.on_truck_parts, false) as on_truck_parts,
    coalesce(k.lists, '') as lists,
    n.hts10 is not null as on_note52
from marked as m
left join list_marks as k on k.partner = m.partner and k.hts10 = m.hts10
left join on_note52 as n on n.partner = m.partner and n.hts10 = m.hts10
