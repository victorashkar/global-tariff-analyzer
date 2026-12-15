-- Per partner, WTO notice and WITS product group: how much of the US goods the partner buys a notified measure
-- reaches, and how many points of duty it would add to them. A notice's product list is matched to US exports to
-- the partner by 6-digit HS code (the EU lists 8-digit CN codes; HS and CN agree to 6 digits):
--
--   exports_usd       US exports to the partner in the group (UN Comtrade, FOB)
--   listed_usd        those under a 6-digit code the notice lists (one 8-digit line of the code is enough, so where
--                     the list names only some lines of a code the share is an upper bound)
--   covered_share     listed_usd / exports_usd * 100
--   extra_duty_usd    sum over the listed codes of dollars * the code's extra rate / 100; null when the notice
--                     names no rate (EU/3 lists products "from among" which it may choose, at no stated rate)
--   extra_points      extra_duty_usd / exports_usd * 100: the notice's duty spread over all the group's US goods,
--                     what adds to the group's trade-weighted applied rate (WITS)
--   listed_rate       extra_duty_usd / listed_usd * 100: the trade-weighted rate on the goods listed
--
-- One row per group with US exports, and one for 'All Products'. Only notices with a product list have rows; the
-- partners whose notice lists nothing, and those with no notice, are given with the reason by the app
-- (tariffatlas/measures.py). Sums are ordered by code so that a rebuild gives the same cents.
with places as (
    select n.symbol, n.member, n.circulated, n.status, n.rate, m.iso3 as partner
    from {{ ref('stg_wto_notices') }} as n
    join {{ ref('notifying_members') }} as m on m.member = n.member
    where n.product_lines > 0
),

listed as (
    select symbol, hs6, max(extra_rate) as extra_rate, count(*) as lines
    from {{ ref('stg_wto_notice_lines') }}
    group by symbol, hs6
),

exports as (
    select e.partner, e.year, e.hs6, e.value_usd, g.product_group
    from {{ ref('stg_us_exports_hs6') }} as e
    join {{ ref('wits_groups') }} as g on substr(e.hs6, 1, 2) between g.first_chapter and g.last_chapter
    where e.value_usd > 0
),

matched as (
    select
        p.partner, p.symbol, p.member, p.circulated, p.status, x.year, x.product_group, x.hs6, x.value_usd,
        l.hs6 is not null as is_listed,
        l.extra_rate
    from places as p
    join exports as x on x.partner = p.partner
    left join listed as l on l.symbol = p.symbol and l.hs6 = x.hs6
),

grouped as (
    select
        partner, symbol, member, circulated, status, year, product_group,
        {{ ordered_sum('value_usd', 'hs6') }} as exports_usd,
        {{ ordered_sum('case when is_listed then value_usd else 0.0 end', 'hs6') }} as listed_usd,
        {{ ordered_sum('case when is_listed then value_usd * extra_rate / 100 else 0.0 end', 'hs6') }} as extra_duty_usd,
        count(case when is_listed then 1 end) as codes_listed,
        count(case when is_listed and extra_rate is null then 1 end) as codes_unrated
    from matched
    group by partner, symbol, member, circulated, status, year, product_group
    union all
    select
        partner, symbol, member, circulated, status, year, 'All Products' as product_group,
        {{ ordered_sum('value_usd', 'hs6') }} as exports_usd,
        {{ ordered_sum('case when is_listed then value_usd else 0.0 end', 'hs6') }} as listed_usd,
        {{ ordered_sum('case when is_listed then value_usd * extra_rate / 100 else 0.0 end', 'hs6') }} as extra_duty_usd,
        count(case when is_listed then 1 end) as codes_listed,
        count(case when is_listed and extra_rate is null then 1 end) as codes_unrated
    from matched
    group by partner, symbol, member, circulated, status, year
),

as_of as (
    select cast(greatest(cast({{ json_field('wto_notifications', 'retrieved') }} as date),
                         cast({{ json_field('us_exports', 'retrieved') }} as date)) as date) as as_of
    from {{ source('stored', 'manifest') }}
)

select
    a.as_of,
    g.partner,
    g.symbol,
    g.member,
    g.circulated,
    g.status,
    g.year,
    g.product_group,
    round(g.exports_usd, 2) as exports_usd,
    round(g.listed_usd, 2) as listed_usd,
    round(g.listed_usd / g.exports_usd * 100, 6) as covered_share,
    g.codes_listed,
    n.rate as notice_rate,
    case when g.codes_unrated = 0 then round(g.extra_duty_usd, 2) end as extra_duty_usd,
    case when g.codes_unrated = 0 then round(g.extra_duty_usd / g.exports_usd * 100, 6) end as extra_points,
    case when g.codes_unrated = 0 and g.listed_usd > 0 then round(g.extra_duty_usd / g.listed_usd * 100, 6) end
        as listed_rate
from grouped as g
join {{ ref('stg_wto_notices') }} as n on n.symbol = g.symbol
cross join as_of as a
where g.exports_usd > 0
order by g.partner, g.symbol, g.product_group
