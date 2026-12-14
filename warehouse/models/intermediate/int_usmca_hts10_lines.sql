{{ config(materialized='table') }}
-- Each 10-digit line Canada or Mexico sold the US in chapters 44, 87 and 94 in any month usmca_claims_monthly_hts10
-- holds, marked on or off the passenger-vehicle list (9903.94.01, US note 33(b)) and the wood-product lists
-- (9903.76.01 to 9903.76.03, note 37(b), (d) and (f)) by the rule of int_vehicles_wood_lines (the macro
-- mark_vehicles_wood: an entry of the list is a prefix of the line's number, while the heading is in force), and
-- on or off note 52's unconditional lists by the rule of int_note52_code_shares (an entry of 2, 4, 6 or 8 digits
-- lifting the partner's country-wide heading is a prefix of the line's subheading; an entry of 10 digits is left
-- out, as it is in the covered shares the scenarios set the claimed share against). int_usmca_scopes reads these
-- marks to give each line of a split code its own part in each scope. A table, not a view: it is read for every
-- scope.
with lines as (
    select distinct partner, hts10, hs6 from {{ ref('usmca_claims_monthly_hts10') }}
),

marked as (
    {{ mark_vehicles_wood('lines', ['partner', 'hts10']) }}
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
      on l.digits <= 8 and substr(t.hts10, 1, l.digits) = l.hts_prefix and {{ has_word('l.lifts', 'ph.heading') }}
)

select
    m.partner, m.hts10, m.hs6, m.vehicles_heading, m.wood_heading, m.on_vehicles, m.on_wood,
    n.hts10 is not null as on_note52
from marked as m
left join on_note52 as n on n.partner = m.partner and n.hts10 = m.hts10
