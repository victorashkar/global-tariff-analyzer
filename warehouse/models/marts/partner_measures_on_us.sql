-- Per partner, WTO notice and WITS product group: how much of the US goods the partner buys a notified measure
-- reaches, and how many points of duty it would add to them. US exports to the partner are known by 6-digit HS code
-- (UN Comtrade); the EU's lists print 8-digit CN lines (HS and CN agree to 6 digits). A code is listed at 6 digits
-- when one of its lines is printed; where the partner's own imports from the US by CN line are stored (Eurostat, the
-- EU's 27 members: int_eu_listed_codes), only the printed lines' part of the code is counted. The same split is read
-- on the US side too, from US exports to the member by 8-digit Schedule B line (Census: int_eu_listed_codes_us_side,
-- each Schedule B line put on the CN lines its goods can fall in by the seed schedule_b_cn_lines):
--
--   exports_usd         US exports to the partner in the group (UN Comtrade, FOB)
--   listed_usd          the dollars the list reaches: each listed code's dollars times the share of the code's
--                       euros (Eurostat) under the printed lines; the whole code where Eurostat has no line of it
--   covered_share       listed_usd / exports_usd * 100
--   basis               'CN lines, partner side' for a partner with Eurostat's lines, '6-digit upper bound' for any
--                       other (rows kept from before 17 December 2026 say '8-digit lines' for the first)
--   codes_on_lines      listed codes measured by their lines (the rest of codes_listed are counted whole)
--   listed_usd_upper    every listed code's dollars whole: the 6-digit match, an upper bound
--   covered_share_upper listed_usd_upper / exports_usd * 100
--   extra_duty_usd      sum over the listed codes of dollars * the share of the code's euros the rates fall on *
--                       rate / 100 (the code's rate on its whole dollars where it has no line); null when the notice
--                       names no rate (EU/3 lists products "from among" which it may choose, at no stated rate)
--   extra_points        extra_duty_usd / exports_usd * 100: the notice's duty spread over all the group's US goods,
--                       what adds to the group's trade-weighted applied rate (WITS)
--   extra_points_upper  the same on listed_usd_upper
--   listed_rate         extra_duty_usd / listed_usd * 100: the trade-weighted rate on the goods listed
--   listed_usd_us       the dollars the list reaches read on the US side: each listed code's dollars times the share
--                       of its Census dollars under listed Schedule B lines, those that span listed and unlisted CN
--                       lines counted whole; the whole code where Census has no line of it
--   covered_share_us    listed_usd_us / exports_usd * 100
--   basis_us            'Schedule B lines, US side' for a partner with Census's lines, '6-digit upper bound' for any
--                       other
--   codes_on_sb_lines   listed codes measured by their Schedule B lines
--   undecided_usd_us    of listed_usd_us, the dollars of Schedule B lines that span listed and unlisted CN lines,
--                       counted whole because a Schedule B number cannot show which CN line a good falls in
--   share_gap           covered_share_us - covered_share, in points: how far the two borders' figures differ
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

lined as (
    select distinct partner from {{ ref('stg_eurostat_cn8') }}
),

sb_lined as (
    select distinct partner from {{ ref('stg_census_exports_sb8') }}
),

coded as (
    select
        p.partner, p.symbol, p.member, p.circulated, p.status, x.year, x.product_group, x.hs6, x.value_usd,
        l.hs6 is not null as is_listed,
        l.extra_rate,
        c.hs6 is not null as on_lines,
        c.listed_share,
        c.rated_eur / c.imports_eur as rated_share,
        u.hs6 is not null as on_sb_lines,
        u.listed_share as listed_share_us,
        cast(u.undecided_usd as double) / u.exports_usd as undecided_share_us
    from places as p
    join exports as x on x.partner = p.partner
    left join listed as l on l.symbol = p.symbol and l.hs6 = x.hs6
    left join {{ ref('int_eu_listed_codes') }} as c on c.symbol = p.symbol and c.partner = p.partner and c.hs6 = x.hs6
    left join {{ ref('int_eu_listed_codes_us_side') }} as u
        on u.symbol = p.symbol and u.partner = p.partner and u.hs6 = x.hs6
),

matched as (
    select
        *,
        case when not is_listed then 0.0 when on_lines then value_usd * listed_share else value_usd end as exact_usd,
        case when not is_listed then 0.0 when on_lines then value_usd * rated_share
             else value_usd * extra_rate / 100 end as exact_duty_usd,
        case when not is_listed then 0.0 when on_sb_lines then value_usd * listed_share_us else value_usd end
            as us_side_usd,
        case when is_listed and on_sb_lines then value_usd * undecided_share_us else 0.0 end as undecided_us_usd
    from coded
),

grouped as (
    select
        partner, symbol, member, circulated, status, year, product_group,
        {{ ordered_sum('value_usd', 'hs6') }} as exports_usd,
        {{ ordered_sum('exact_usd', 'hs6') }} as listed_usd,
        {{ ordered_sum('case when is_listed then value_usd else 0.0 end', 'hs6') }} as listed_usd_upper,
        {{ ordered_sum('exact_duty_usd', 'hs6') }} as extra_duty_usd,
        {{ ordered_sum('case when is_listed then value_usd * extra_rate / 100 else 0.0 end', 'hs6') }}
            as extra_duty_usd_upper,
        count(case when is_listed then 1 end) as codes_listed,
        count(case when is_listed and on_lines then 1 end) as codes_on_lines,
        count(case when is_listed and extra_rate is null then 1 end) as codes_unrated,
        {{ ordered_sum('us_side_usd', 'hs6') }} as listed_usd_us,
        {{ ordered_sum('undecided_us_usd', 'hs6') }} as undecided_usd_us,
        count(case when is_listed and on_sb_lines then 1 end) as codes_on_sb_lines
    from matched
    group by partner, symbol, member, circulated, status, year, product_group
    union all
    select
        partner, symbol, member, circulated, status, year, 'All Products' as product_group,
        {{ ordered_sum('value_usd', 'hs6') }} as exports_usd,
        {{ ordered_sum('exact_usd', 'hs6') }} as listed_usd,
        {{ ordered_sum('case when is_listed then value_usd else 0.0 end', 'hs6') }} as listed_usd_upper,
        {{ ordered_sum('exact_duty_usd', 'hs6') }} as extra_duty_usd,
        {{ ordered_sum('case when is_listed then value_usd * extra_rate / 100 else 0.0 end', 'hs6') }}
            as extra_duty_usd_upper,
        count(case when is_listed then 1 end) as codes_listed,
        count(case when is_listed and on_lines then 1 end) as codes_on_lines,
        count(case when is_listed and extra_rate is null then 1 end) as codes_unrated,
        {{ ordered_sum('us_side_usd', 'hs6') }} as listed_usd_us,
        {{ ordered_sum('undecided_us_usd', 'hs6') }} as undecided_usd_us,
        count(case when is_listed and on_sb_lines then 1 end) as codes_on_sb_lines
    from matched
    group by partner, symbol, member, circulated, status, year
),

as_of as (
    select cast(greatest(cast({{ json_field('wto_notifications', 'retrieved') }} as date),
                         cast({{ json_field('us_exports', 'retrieved') }} as date),
                         cast({{ json_field('eurostat_cn8', 'retrieved') }} as date),
                         cast({{ json_field('census_exports_sb8', 'retrieved') }} as date)) as date) as as_of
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
        as listed_rate,
    case when d.partner is not null then 'CN lines, partner side' else '6-digit upper bound' end as basis,
    g.codes_on_lines,
    round(g.listed_usd_upper, 2) as listed_usd_upper,
    round(g.listed_usd_upper / g.exports_usd * 100, 6) as covered_share_upper,
    case when g.codes_unrated = 0 then round(g.extra_duty_usd_upper / g.exports_usd * 100, 6) end
        as extra_points_upper,
    round(g.listed_usd_us, 2) as listed_usd_us,
    round(g.listed_usd_us / g.exports_usd * 100, 6) as covered_share_us,
    case when s.partner is not null then 'Schedule B lines, US side' else '6-digit upper bound' end as basis_us,
    g.codes_on_sb_lines,
    round(g.undecided_usd_us, 2) as undecided_usd_us,
    round((g.listed_usd_us - g.listed_usd) / g.exports_usd * 100, 6) as share_gap
from grouped as g
join {{ ref('stg_wto_notices') }} as n on n.symbol = g.symbol
left join lined as d on d.partner = g.partner
left join sb_lined as s on s.partner = g.partner
cross join as_of as a
where g.exports_usd > 0
order by g.partner, g.symbol, g.product_group
