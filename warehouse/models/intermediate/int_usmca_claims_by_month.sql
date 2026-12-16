{{ config(materialized='table') }}
-- The USMCA claims of int_usmca_claims_parts (usmca_claims_monthly, by 10-digit line in the chapters of
-- usmca_line_chapters) added up by month, partner, scope and WITS product group, for the two scopes the country
-- page and the diversion pages start from, 'all' (the whole group) and 'note52' (off the unconditional lists of US
-- note 52), and the two the country page reads when the steel and aluminum derivatives or the truck parts are the
-- list chosen: '9903.82.02' (off note 16(c)'s list) and '9903.74.08' (off note 38(i)'s), each read line by line. Each code's dollars count times the part of the code the scope keeps
-- (int_usmca_scopes), as in usmca_claimed_share. The Tableau fact tableau_usmca_claims is these rows, and
-- usmca_claimed_share_recent takes from them the lowest and highest monthly share of each window. Every scope
-- by month (with the 78 pairs of lists) ran the local DuckDB build out of memory; the windows themselves are
-- summed code by code in usmca_claimed_share_recent instead. A table,
-- not a view: two models read it.
--
-- months_back is how many months the row's month lies before the latest month held (0 for the latest), from the
-- dispatched date macros of macros/month_windows.sql.
with codes as (
    select m.*, g.product_group, g.first_chapter
    from {{ ref('int_usmca_claims_parts') }} as m
    join {{ ref('wits_groups') }} as g on substr(m.hs6, 1, 2) between g.first_chapter and g.last_chapter
    where substr(m.hs6, 1, 2) <= '97'
),

monthly as (
    select
        s.partner, s.scope, s.list_key, s.what, c.product_group, c.first_chapter, c.year, c.month,
        {{ ordered_sum('c.imports_usd * s.kept', 'c.part') }} as imports_usd,
        {{ ordered_sum('c.claimed_usd * s.kept', 'c.part') }} as claimed_usd,
        {{ ordered_sum('c.claimed_dutiable_usd * s.kept', 'c.part') }} as claimed_dutiable_usd,
        {{ ordered_sum('c.program_free_usd * s.kept', 'c.part') }} as program_free_usd,
        {{ ordered_sum('c.dutiable_usd * s.kept', 'c.part') }} as dutiable_usd
    from {{ ref('int_usmca_scopes') }} as s
    join codes as c on c.partner = s.partner and c.part = s.part
    where s.scope in ('all', 'note52', '9903.82.02', '9903.74.08')
    group by s.partner, s.scope, s.list_key, s.what, c.product_group, c.first_chapter, c.year, c.month
),

latest as (
    select max({{ month_start('year', 'month') }}) as last_month from {{ ref('usmca_claims_monthly') }}
)

select
    m.*,
    {{ month_start('m.year', 'm.month') }} as month_start,
    {{ months_apart(month_start('m.year', 'm.month'), 'l.last_month') }} as months_back
from monthly as m
cross join latest as l
