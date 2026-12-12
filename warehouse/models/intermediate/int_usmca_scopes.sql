{{ config(materialized='table') }}
-- The trade each scope of the USMCA claimed share is measured on: for Canada and Mexico, every 6-digit code of
-- their Census imports in chapters 1 to 97 and the part of its dollars a scope keeps (kept, 0 to 1). The marts
-- usmca_claimed_share (every month pooled) and usmca_claimed_share_recent (by window of months) both take their
-- scopes from here, so the two cannot drift apart.
--
--   'all'          the whole code                                            kept = 1
--   'note52'       off the unconditional lists of US note 52                 kept = 1 - int_note52_code_shares
--                  (goods on them owe no country-wide duty, claimed or not)
--   a heading      off that product list                                     kept = 1 - share of the code it names
--   'A+B'          off both lists of a pair of headings (A before B)         kept = 1 - share of the code either
--                  names, on the units of int_list_units, as list_pair_overlap's union_usd
--
-- The pairs are those list_pair_overlap gives: two live list headings that need no statement and both reach the
-- partner. A scenario with two lists charges the country-wide duty, and so its USMCA condition, on the trade
-- neither list takes. A table, not a view: two marts read its 842,555 rows.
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
)

select
    s.partner, s.scope, s.list_key, s.what, c.hs6,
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
