-- How much of a list's trade from the quota's partner fits within a tariff-rate quota, one row per quota.
--
-- Note 33(i) limits 9903.94.31's 7.5 points to 100,000 of the United Kingdom's passenger vehicles a year from 2026
-- and to 25,000 a quarter, with a quarter's unused quantity carried to the quarter after next (stg_list_quotas); the
-- cars beyond pay the list's 25. The quota counts vehicles, the trade is in dollars, so the share within it comes from
-- a year of Census's imports from the partner under the quota's subheadings, filled into the quota month by month in
-- order of entry (the mart quota_fill_monthly):
--
--   quota_fill   = dollars within the quota / all the year's dollars of those cars   (quota_fill_monthly, 2025)
--
-- quota_fill is the share of the cars' dollars that enters at the quota's rate; scenario_list_coverage applies it to
-- the partner's trade by code on the quota's subheadings. yearly_share is the share the year's limit alone would give,
-- annual_limit / vehicles at most 1 (100,000 / 111,723 for 2025), kept beside it: it takes the quarterly limit never
-- to bind, which 2025's first quarter (46,747 cars against 25,000) shows it does. The vehicles are counted from the
-- December file's year to date (census_quota_lines) and from the months, which the test
-- quota_months_add_up_to_the_year holds equal.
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
),

filled as (
    select
        quota_heading, partner, year,
        sum(vehicles) as filled_vehicles,
        sum(within_vehicles) as within_vehicles,
        sum(beyond_vehicles) as beyond_vehicles,
        sum(census_usd) as filled_usd,
        sum(within_usd) as within_usd,
        sum(beyond_usd) as beyond_usd
    from {{ ref('quota_fill_monthly') }}
    group by quota_heading, partner, year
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
    f.within_vehicles,
    f.beyond_vehicles,
    f.within_usd,
    f.beyond_usd,
    least(1.0, q.annual_limit * 1.0 / l.vehicles) as yearly_share,
    f.within_usd / f.filled_usd as quota_fill
from {{ ref('stg_list_quotas') }} as q
join lines as l on l.quota_heading = q.quota_heading and l.partner = q.partner
join filled as f on f.quota_heading = q.quota_heading and f.partner = q.partner and f.year = l.year
join {{ ref('stg_headings') }} as h on h.htsno = q.quota_heading
