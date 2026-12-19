{{ config(materialized='table') }}
-- The trade each scope of the USMCA claimed share is measured on: for Canada and Mexico, every part of their Census
-- imports in chapters 1 to 97 and the share of its dollars a scope keeps (kept, 0 to 1). A part is a 6-digit code
-- (part = hs6), or, in the chapters of the var usmca_line_chapters (where the car, wood, steel and aluminum
-- derivative and truck lists name lines of 8 and 10 digits), a 10-digit line of the code (part = hts10, from
-- usmca_claims_monthly_hts10), and so is each code of the other chapters that note 52's unconditional lists name only
-- in part, in the latest 12 months (int_usmca_note52_split_lines, from usmca_claims_monthly_hts10_all). int_usmca_claims_parts gives each month's claims by part, the line where the month
-- has the code's lines and the code where it has not. The marts usmca_claimed_share (every month pooled) and
-- usmca_claimed_share_recent (by window of months) both take their scopes from here, so the two cannot drift apart.
--
-- A code:
--   'all'          the whole code                                            kept = 1
--   'note52'       off the unconditional lists of US note 52                 kept = 1 - int_note52_code_shares
--                  (goods on them owe no country-wide duty, claimed or not)
--   a heading      off that product list                                     kept = 1 - share of the code it names
--   'A+B'          off both lists of a pair of headings (A before B)         kept = 1 - share of the code either
--                  names, on the units of int_list_units, as list_pair_overlap's union_usd
--
-- A line (int_usmca_hts10_lines) is on a list or off it, so its kept is 1 or 0: 1 for 'all'; for every other scope
-- 1 only when the line is off the scope's lists (int_usmca_hts10_list_marks: an entry is a prefix of its number; a
-- list whose note leaves out the codes of another list, stg_lists.excludes, does not name the lines that list
-- names) and off the passenger-
-- vehicle and wood lists (heading 9903.05.90, US note 52(f), leaves their goods to their own section 232 heading,
-- so no country-wide duty reaches them and a claim on them frees nothing; the scenarios already take that trade
-- out by vehicles_wood_off_lists, so the share meeting the condition is read on the rest). A 6-digit code split
-- between a list and the goods off it (8704.21: light trucks on the car list, heavier trucks off it) so has the
-- claims of each part as filed, where the code alone could only take the claimed share and the share off the list
-- as independent, splitting the code's claims evenly over its subheadings. The same holds for the steel and
-- aluminum derivatives (7326.90.86: the line .88, other articles of steel, on 9903.82.02,
-- the line .60, ladders, off it) and the truck parts (8708.99:
-- some subheadings on 9903.74.08, others not).
--
-- The pairs are those list_pair_overlap gives: two live list headings that need no statement and both reach the
-- partner. A scenario with two lists charges the country-wide duty, and so its USMCA condition, on the trade
-- neither list takes. A table, not a view: two marts and int_usmca_claims_by_month read it.
with codes as (
    select distinct partner, hs6
    from {{ ref('usmca_claims_monthly') }}
    where substr(hs6, 1, 2) <= '97'
),

partners as (
    select distinct partner from codes
),

reaching as (
    select p.partner, l.heading, l.list_key, l.what, h.status, l.needs_statement
    from {{ ref('stg_lists') }} as l
    join {{ ref('stg_headings') }} as h on h.htsno = l.heading
    cross join partners as p
    where coalesce(h.countries, '') = '' or {{ has_word('h.countries', 'p.partner') }}
),

pairs as (
    select a.partner, a.heading as heading_a, b.heading as heading_b,
           a.heading || '+' || b.heading as scope,
           a.list_key || '+' || b.list_key as list_key,
           a.what || ' + ' || b.what as what
    from reaching as a
    join reaching as b on b.partner = a.partner and a.heading < b.heading
    where a.status = 'in force' and b.status = 'in force' and not a.needs_statement and not b.needs_statement
),

scopes as (
    select partner, 'all' as scope, '' as list_key, '' as what from partners
    union all
    select partner, 'note52', '52', 'Off the unconditional lists of US note 52' from partners
    union all
    select partner, heading, list_key, what from reaching
    union all
    select partner, scope, list_key, what from pairs
),

code_shares as (
    select heading, hs6, {{ ordered_sum('weight', 'unit') }} as share
    from {{ ref('int_list_units') }}
    group by heading, hs6
),

-- Each unit once, whichever of the two lists names it.
pair_units as (
    select distinct p.scope, u.hs6, u.unit, u.weight
    from (select distinct scope, heading_a, heading_b from pairs) as p
    join {{ ref('int_list_units') }} as u on u.heading in (p.heading_a, p.heading_b)
),

pair_shares as (
    select scope, hs6, {{ ordered_sum('weight', 'unit') }} as share
    from pair_units
    group by scope, hs6
),

-- The lines of the chapters of usmca_line_chapters and of the codes note 52 lists in part, each on the lists whose
-- entries are prefixes of its number (int_usmca_hts10_list_marks).
lines as (
    select * from {{ ref('int_usmca_hts10_lines') }} where substr(hs6, 1, 2) <= '97'
),

line_on as (
    select partner, hts10, heading from {{ ref('int_usmca_hts10_list_marks') }}
),

line_pairs_on as (
    select distinct p.scope, o.partner, o.hts10
    from (select distinct scope, heading_a, heading_b from pairs) as p
    join line_on as o on o.heading in (p.heading_a, p.heading_b)
)

select
    s.partner, s.scope, s.list_key, s.what, c.hs6, c.hs6 as part,
    case when s.scope = 'all' then 1.0
         when s.scope = 'note52' then 1.0 - coalesce(n.listed_share, 0)
         when s.scope like '%+%' then 1.0 - coalesce(ps.share, 0)
         else 1.0 - coalesce(cs.share, 0) end as kept
from scopes as s
join codes as c on c.partner = s.partner
left join code_shares as cs on cs.heading = s.scope and cs.hs6 = c.hs6
left join pair_shares as ps on ps.scope = s.scope and ps.hs6 = c.hs6
left join {{ ref('int_note52_code_shares') }} as n
  on s.scope = 'note52' and n.partner = c.partner and n.hs6 = c.hs6

union all

select
    s.partner, s.scope, s.list_key, s.what, t.hs6, t.hts10 as part,
    case when s.scope = 'all' then 1.0
         when t.on_vehicles or t.on_wood then 0.0
         when s.scope = 'note52' then case when t.on_note52 then 0.0 else 1.0 end
         when s.scope like '%+%' then case when lp.hts10 is not null then 0.0 else 1.0 end
         else case when lo.hts10 is not null then 0.0 else 1.0 end end as kept
from scopes as s
join lines as t on t.partner = s.partner
left join line_on as lo on lo.partner = t.partner and lo.hts10 = t.hts10 and lo.heading = s.scope
left join line_pairs_on as lp on lp.partner = t.partner and lp.hts10 = t.hts10 and lp.scope = s.scope
