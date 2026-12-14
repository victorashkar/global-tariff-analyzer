-- How much of a list's trade from the quota's partner fits within a tariff-rate quota, one row per quota.
--
-- Note 33(i) limits 9903.94.31's 7.5 points to 100,000 of the United Kingdom's passenger vehicles a year from 2026
-- (stg_list_quotas); the cars beyond pay the list's 25. The quota counts vehicles, the trade is in dollars, so the
-- share within it comes from a year of vehicles: Census's 2025 imports for consumption from the partner of every
-- 10-digit line under the quota's subheadings (data/census/quota_lines_hts10.csv; quantity 1 of 8703 is a number of
-- vehicles, unit NO):
--
--   vehicles    = sum of quantity 1 over those lines                         111,723 UK cars in 2025
--   quota_fill  = least(1, annual_limit / vehicles)                          100,000 / 111,723 = 0.895070...
--
-- quota_fill is the share of the year's cars, and of their dollars, that enters at the quota's rate: it takes every
-- car to be worth the year's average, the quarterly limit of 25,000 (with unused quantity carried forward) never to
-- bind before the yearly one, and next year's cars to come in 2025's number. A year with fewer cars than the limit
-- fills it to 1, all within.
with lines as (
    select
        heading as quota_heading,
        partner,
        cast(year as integer) as year,
        sum(case when unit1 = 'NO' then cast(quantity1 as bigint) else 0 end) as vehicles,
        sum(case when unit1 <> 'NO' then 1 else 0 end) as lines_not_counted,
        count(*) as lines,
        sum(cast(value_usd as double)) as census_usd
    from {{ source('stored', 'census_quota_lines') }}
    group by heading, partner, cast(year as integer)
)

select
    q.quota_heading, q.list_heading, q.partner, q.subheadings, q.annual_limit, q.annual_from, q.quarter_limit,
    h.rate_kind as quota_rate_kind,
    h.points as quota_points,
    h.status as quota_status,
    l.year as census_year,
    l.lines,
    l.lines_not_counted,
    l.vehicles,
    l.census_usd,
    least(1.0, q.annual_limit * 1.0 / l.vehicles) as quota_fill
from {{ ref('stg_list_quotas') }} as q
join lines as l on l.quota_heading = q.quota_heading and l.partner = q.partner
join {{ ref('stg_headings') }} as h on h.htsno = q.quota_heading
