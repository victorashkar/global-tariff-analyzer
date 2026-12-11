-- How much of Canada's and Mexico's US imports, per WITS product group, entered free of duty under USMCA: the
-- condition of headings 9903.05.93 and 9903.05.94 (US note 52(g) and (h)), which lift the country-wide duty from
-- those goods. Census imports for consumption, April to December 2025 (stg_census_imports).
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
-- scope 'all' is the group's whole trade. A scope that is a product-list heading is the trade off that list: each
-- code's dollars times one minus the share of the code the list names, the share being the weights of
-- int_list_units, the same split over 8-digit subheadings (and 10-digit lines) as scenario_list_coverage. Census
-- gives claims by code, not by subheading, so within a code a claim is taken to fall evenly, as trade does in that
-- split. A scenario with a list part applies the country-wide duty, and so its USMCA condition, to that rest.
--
-- Chapters 98 and 99 are left out: they are the schedule's special provisions (US goods returned, repairs abroad,
-- the chapter 99 lines themselves), not goods by HS chapter, and the WITS and Comtrade trade the scenarios scale
-- stops at chapter 97.
--
-- The sums are ordered by code, program and rate provision, so that floating point gives the same cents on every
-- run (CI rebuilds the committed CSV and fails on any difference).
with imports as (
    select
        i.partner, i.hs6, i.program, i.rate_provision, i.kind, i.usmca, i.value_usd,
        g.product_group, g.first_chapter
    from {{ ref('stg_census_imports') }} as i
    join {{ ref('wits_groups') }} as g on substr(i.hs6, 1, 2) between g.first_chapter and g.last_chapter
    where substr(i.hs6, 1, 2) <= '97'
),

partners as (
    select distinct partner from imports
),

-- The product-list headings whose list reaches each partner (no country named, or the partner named), as in
-- scenario_list_coverage.
scopes as (
    select partner, 'all' as scope, '' as list_key, '' as what from partners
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
        s.partner, s.scope, s.list_key, s.what, i.product_group, i.first_chapter, i.hs6, i.program,
        i.rate_provision, i.kind, i.usmca,
        i.value_usd * (case when s.scope = 'all' then 1.0 else 1.0 - coalesce(c.share, 0) end) as value_usd
    from scopes as s
    join imports as i on i.partner = s.partner
    left join code_shares as c on c.heading = s.scope and c.hs6 = i.hs6
),

grouped as (
    select
        partner, scope, list_key, what, product_group, first_chapter,
        {{ ordered_sum('value_usd', 'hs6, program, rate_provision') }} as imports_usd,
        {{ ordered_sum("case when usmca and kind <> 'dutiable' then value_usd else 0 end",
                       'hs6, program, rate_provision') }} as claimed_usd,
        {{ ordered_sum("case when usmca and kind = 'dutiable' then value_usd else 0 end",
                       'hs6, program, rate_provision') }} as claimed_dutiable_usd,
        {{ ordered_sum("case when kind = 'program' then value_usd else 0 end",
                       'hs6, program, rate_provision') }} as program_free_usd,
        {{ ordered_sum("case when kind = 'dutiable' then value_usd else 0 end",
                       'hs6, program, rate_provision') }} as dutiable_usd,
        count(distinct case when usmca and kind <> 'dutiable' then hs6 end) as codes_claimed,
        count(distinct hs6) as codes
    from off_list
    group by partner, scope, list_key, what, product_group, first_chapter
),

as_of as (
    select
        cast(greatest(cast({{ json_field('census', 'retrieved') }} as date),
                      cast({{ json_field('lists', 'retrieved') }} as date)) as date) as as_of,
        cast({{ json_field('census', 'months') }} as varchar) as months
    from {{ source('stored', 'manifest') }}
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
where imports_usd > 0
order by partner, scope, first_chapter
