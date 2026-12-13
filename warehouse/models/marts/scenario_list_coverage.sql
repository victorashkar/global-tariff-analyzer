-- How much of each partner's US imports, per WITS product group, the code list of each product-list heading
-- really names: the dollars and the share. A scenario applies the heading's duty to that share only.
--
-- Trade is known by 6-digit code; the lists name codes of 4, 6, 8 or 10 digits. int_list_units splits each
-- code's trade evenly over its 8-digit subheadings, and a subheading's evenly over its statistical lines:
--
--   a subheading is named whole   when a list entry of 4, 6 or 8 digits is one of its prefixes   share 1
--   a subheading is named in part when entries of 10 digits name some of its statistical lines:
--                                 share = lines named / lines it has
--   otherwise                                                                                    share 0
--   a 6-digit code with no subheading in chapters 1 to 97 counts as named when a 4- or 6-digit entry is its
--   prefix.
--
--   code share     = average of its subheadings' shares
--   covered_usd    = sum over the group's codes of value_usd * code share
--   covered_share  = covered_usd / imports_usd
--
-- The sums are ordered by code, so that floating point gives the same cents on every run (CI rebuilds the
-- committed CSV and fails on any difference).
--
-- A heading that names countries (the Section 301 lists name China) reaches only those partners; one that
-- names none reaches every partner, and one that names "EU" each member nation (macro reaches). The heading's
-- status and rate come from stg_headings.
--
-- needs_statement: the list's note gives a condition no code can show (certified truck parts, intermodal chassis,
-- ship-to-shore cranes; stg_lists.statement), so the share is of the trade the condition could reach, and a
-- scenario takes the list only when the user states the condition.
with lists as (
    select
        l.list_key, l.heading, l.note, l.subdivision, l.what, l.needs_statement,
        h.rate_kind, h.points, h.countries, h.program_id, h.program_name, h.status
    from {{ ref('stg_lists') }} as l
    join {{ ref('stg_headings') }} as h on h.htsno = l.heading
),

partners as (
    select distinct partner, year from {{ ref('stg_code_trade') }}
),

reach as (
    select l.*, p.partner, p.year
    from lists as l
    cross join partners as p
    where {{ reaches('l.countries', 'p.partner') }}
),

-- The share of each code a list names: the weights of the units it names (int_list_units).
code_shares as (
    select heading, hs6, {{ ordered_sum('weight', 'unit') }} as share
    from {{ ref('int_list_units') }}
    group by heading, hs6
),

as_of as (
    select cast(greatest(cast({{ json_field('lists', 'retrieved') }} as date),
                         cast({{ json_field('comtrade', 'retrieved') }} as date)) as date) as as_of
    from {{ source('stored', 'manifest') }}
),

-- The sums are split so that no ordered sum holds more than it needs: an ordered sum keeps every value of its group
-- until it is done, and summing every code of every partner once per list needed more than 3.5 GB once 217
-- partners were stored. A group's imports do not depend on the list, so they are summed once per partner and group;
-- the covered dollars are summed over the codes the list names only. The codes it does not name add 0.0, and adding
-- 0.0 leaves a floating-point sum unchanged, so the result is the same to the cent as one sum over every code.
imports as (
    select
        t.partner, t.year, g.product_group, g.first_chapter,
        {{ ordered_sum('t.value_usd', 't.hs6') }} as imports_usd
    from {{ ref('stg_code_trade') }} as t
    join {{ ref('wits_groups') }} as g on substr(t.hs6, 1, 2) between g.first_chapter and g.last_chapter
    group by t.partner, t.year, g.product_group, g.first_chapter
),

named as (
    select
        r.heading, r.partner, r.year, g.product_group,
        {{ ordered_sum('t.value_usd * s.share', 't.hs6') }} as covered_usd,
        count(distinct case when s.share > 0 then t.hs6 end) as codes_named
    from (select distinct heading, partner, year from reach) as r
    join code_shares as s on s.heading = r.heading
    join {{ ref('stg_code_trade') }} as t on t.partner = r.partner and t.year = r.year and t.hs6 = s.hs6
    join {{ ref('wits_groups') }} as g on substr(t.hs6, 1, 2) between g.first_chapter and g.last_chapter
    group by r.heading, r.partner, r.year, g.product_group
),

grouped as (
    select
        r.heading, r.list_key, r.note, r.subdivision, r.what, r.program_id, r.program_name, r.status,
        coalesce(o.rate_heading, r.heading) as rate_heading,
        coalesce(o.rate_kind, r.rate_kind) as rate_kind,
        coalesce(o.points, r.points) as points,
        r.rate_kind as list_rate_kind, r.points as list_points,
        r.needs_statement, r.partner, r.year, i.product_group, i.first_chapter,
        i.imports_usd, coalesce(n.covered_usd, 0.0) as covered_usd, coalesce(n.codes_named, 0) as codes_named
    from reach as r
    join imports as i on i.partner = r.partner and i.year = r.year
    left join named as n
        on n.heading = r.heading and n.partner = r.partner and n.year = r.year and n.product_group = i.product_group
    left join {{ ref('stg_partner_list_rates') }} as o on o.heading = r.heading and o.partner = r.partner
)

select
    a.as_of,
    heading, list_key, note, subdivision, what, program_id, program_name, status, rate_kind, points,
    partner, year, product_group,
    round(imports_usd, 2) as imports_usd,
    round(covered_usd, 2) as covered_usd,
    round(case when imports_usd > 0 then covered_usd / imports_usd end, 9) as covered_share,
    codes_named,
    needs_statement,
    rate_heading,
    list_rate_kind,
    list_points,
    heading || '/' || rate_heading as rate_key
from grouped
cross join as_of as a
where imports_usd > 0
order by heading, partner, first_chapter
