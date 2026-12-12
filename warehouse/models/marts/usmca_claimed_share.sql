-- How much of Canada's and Mexico's US imports, per WITS product group, entered free of duty under USMCA: the
-- condition of headings 9903.05.93 and 9903.05.94 (US note 52(g) and (h)), which lift the country-wide duty from
-- those goods. Census imports for consumption, every month from April 2025 that usmca_claims_monthly holds (the
-- months column names the first and the last); a new month's file changes the sums without any month before it
-- being read again.
--
-- Each dollar has a program indicator (what the importer claimed) and a rate provision (on what terms it entered;
-- its kind from Census's list, the seed rate_provisions):
--
--   claimed_usd           USMCA claimed (program S or S+) and entered free (rate provision of kind free or
--                         program): the dollars the condition frees
--   claimed_dutiable_usd  USMCA claimed but dutiable all the same (mostly section 232 goods, whose duty a
--                         USMCA claim does not lift); not counted as claimed
--   program_free_usd      rate provision 18 or 19 (free under a special program or a free rate of chapter 99),
--                         whatever the program: the figure if a free entry under a program is taken to be a claim
--   dutiable_usd          every dutiable rate provision
--   claimed_share         claimed_usd / imports_usd; program_free_share likewise
--
-- scope 'all' is the group's whole trade. scope 'note52' is the trade off the unconditional lists of US note 52
-- (stg_note52_lists, mostly subdivision (b)): each code's dollars times one minus the share of the code those lists
-- take out (int_note52_code_shares, the rule of the covered shares). Goods on those lists owe no country-wide duty
-- whether or not they are claimed, so a claim matters only off them: the share meeting the USMCA condition that
-- the diversion pages apply to the trade the covered share leaves is this scope's claimed_share, not the whole
-- group's. A scope that is a product-list heading is the trade off that list: each code's dollars times one minus
-- the share of the code the list names, the share being the weights of int_list_units, the same split over 8-digit
-- subheadings (and 10-digit lines) as scenario_list_coverage. Census gives claims by code, not by subheading, so
-- within a code a claim is taken to fall evenly, as trade does in those splits. A scenario with a list part applies
-- the country-wide duty, and so its USMCA condition, to that rest.
--
-- Chapters 98 and 99 are left out: they are the schedule's special provisions (US goods returned, repairs abroad,
-- the chapter 99 lines themselves), not goods by HS chapter, and the WITS and Comtrade trade the scenarios scale
-- stops at chapter 97.
--
-- A group a list names whole (note 38(j) names every chapter but three) leaves no trade off the list, but floating
-- point can leave a fraction of a cent, which would give a meaningless share: rows under half a cent are dropped.
--
-- The sums are ordered by code (and the monthly model's by program and rate provision), so that floating point
-- gives the same cents on every run (CI rebuilds the committed CSV and fails on any difference).
with codes as (
    select
        partner, hs6,
        {{ ordered_sum('imports_usd', 'year, month') }} as imports_usd,
        {{ ordered_sum('claimed_usd', 'year, month') }} as claimed_usd,
        {{ ordered_sum('claimed_dutiable_usd', 'year, month') }} as claimed_dutiable_usd,
        {{ ordered_sum('program_free_usd', 'year, month') }} as program_free_usd,
        {{ ordered_sum('dutiable_usd', 'year, month') }} as dutiable_usd
    from {{ ref('usmca_claims_monthly') }}
    group by partner, hs6
),

imports as (
    select c.*, g.product_group, g.first_chapter
    from codes as c
    join {{ ref('wits_groups') }} as g on substr(c.hs6, 1, 2) between g.first_chapter and g.last_chapter
    where substr(c.hs6, 1, 2) <= '97'
),

partners as (
    select distinct partner from imports
),

-- The trade off the unconditional lists of note 52, and the product-list headings whose list reaches each partner
-- (no country named, or the partner named), as in scenario_list_coverage.
scopes as (
    select partner, 'all' as scope, '' as list_key, '' as what from partners
    union all
    select partner, 'note52', '52', 'Off the unconditional lists of US note 52' from partners
    union all
    select p.partner, l.heading, l.list_key, l.what
    from {{ ref('stg_lists') }} as l
    join {{ ref('stg_headings') }} as h on h.htsno = l.heading
    cross join partners as p
    where coalesce(h.countries, '') = '' or {{ has_word('h.countries', 'p.partner') }}
),

code_shares as (
    select heading, hs6, {{ ordered_sum('weight', 'unit') }} as share
    from {{ ref('int_list_units') }}
    group by heading, hs6
),

off_list as (
    select
        s.partner, s.scope, s.list_key, s.what, i.product_group, i.first_chapter, i.hs6,
        case when s.scope = 'all' then 1.0
             when s.scope = 'note52' then 1.0 - coalesce(n.listed_share, 0)
             else 1.0 - coalesce(c.share, 0) end as kept,
        i.imports_usd, i.claimed_usd, i.claimed_dutiable_usd, i.program_free_usd, i.dutiable_usd
    from scopes as s
    join imports as i on i.partner = s.partner
    left join code_shares as c on c.heading = s.scope and c.hs6 = i.hs6
    left join {{ ref('int_note52_code_shares') }} as n
      on s.scope = 'note52' and n.partner = i.partner and n.hs6 = i.hs6
),

grouped as (
    select
        partner, scope, list_key, what, product_group, first_chapter,
        {{ ordered_sum('imports_usd * kept', 'hs6') }} as imports_usd,
        {{ ordered_sum('claimed_usd * kept', 'hs6') }} as claimed_usd,
        {{ ordered_sum('claimed_dutiable_usd * kept', 'hs6') }} as claimed_dutiable_usd,
        {{ ordered_sum('program_free_usd * kept', 'hs6') }} as program_free_usd,
        {{ ordered_sum('dutiable_usd * kept', 'hs6') }} as dutiable_usd,
        count(distinct case when claimed_usd * kept > 0 then hs6 end) as codes_claimed,
        count(distinct case when kept > 0 then hs6 end) as codes
    from off_list
    group by partner, scope, list_key, what, product_group, first_chapter
),

-- The first and the last month held, as text ('2025-04').
months as (
    select
        min(cast(year as varchar) || '-' || lpad(cast(month as varchar), 2, '0')) as first_month,
        max(cast(year as varchar) || '-' || lpad(cast(month as varchar), 2, '0')) as last_month
    from {{ ref('usmca_claims_monthly') }}
),

as_of as (
    select
        cast(greatest(cast({{ json_field('census', 'retrieved') }} as date),
                      cast({{ json_field('lists', 'retrieved') }} as date)) as date) as as_of,
        m.first_month || ' to ' || m.last_month as months
    from {{ source('stored', 'manifest') }}
    cross join months as m
)

select
    a.as_of, a.months,
    partner, scope, list_key, what, product_group,
    round(imports_usd, 2) as imports_usd,
    round(claimed_usd, 2) as claimed_usd,
    round(claimed_dutiable_usd, 2) as claimed_dutiable_usd,
    round(program_free_usd, 2) as program_free_usd,
    round(dutiable_usd, 2) as dutiable_usd,
    round(case when imports_usd > 0 then claimed_usd / imports_usd end, 9) as claimed_share,
    round(case when imports_usd > 0 then program_free_usd / imports_usd end, 9) as program_free_share,
    codes_claimed,
    codes
from grouped
cross join as_of as a
where round(imports_usd, 2) > 0
order by partner, scope, first_chapter
