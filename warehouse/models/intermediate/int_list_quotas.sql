-- How much of a list's trade from the quota's partner fits within a tariff-rate quota, one row per quota.
--
-- Note 33(i) limits 9903.94.31's 7.5 points to 100,000 of the United Kingdom's passenger vehicles a year from 2026
-- and to 25,000 a quarter, with a quarter's unused quantity carried to the quarter after next (stg_list_quotas); the
-- cars beyond pay the list's 25. The quota counts vehicles, the trade is in dollars, so the share within it comes from
-- the quota's own year, 2026, filled into the quota month by month in order of entry (the mart quota_fill_monthly):
-- each month Census has published with 2026's own cars, each month not yet published with the same month of 2025.
--
--   quota_fill   = dollars within the quota / all the year's dollars of those cars   (quota_fill_monthly, 2026)
--
-- quota_fill is the share of the cars' dollars that enters at the quota's rate; scenario_list_coverage applies it to
-- the partner's trade by code on the quota's subheadings. yearly_share is the share the year's limit alone would give,
-- annual_limit / vehicles at most 1, kept beside it: it takes the quarterly limit never to bind. months_actual counts
-- the months filled with 2026's own cars and actual_through is the last day of the latest of them; the rest stand in.
with filled as (
    select
        quota_heading, partner, year,
        sum(vehicles) as vehicles,
        sum(lines) as lines,
        sum(lines_not_counted) as lines_not_counted,
        sum(census_usd) as census_usd,
        sum(within_vehicles) as within_vehicles,
        sum(beyond_vehicles) as beyond_vehicles,
        sum(within_usd) as within_usd,
        sum(beyond_usd) as beyond_usd,
        sum(case when basis = 'actual' then 1 else 0 end) as months_actual,
        sum(case when basis = 'actual' then vehicles else 0 end) as actual_vehicles,
        max(actual_through) as actual_through
    from {{ ref('quota_fill_monthly') }}
    group by quota_heading, partner, year
)

select
    q.quota_heading, q.list_heading, q.partner, q.subheadings, q.annual_limit, q.annual_from, q.quarter_limit,
    h.rate_kind as quota_rate_kind,
    h.points as quota_points,
    h.status as quota_status,
    f.year as census_year,
    cast(f.lines as bigint) as lines,
    cast(f.lines_not_counted as bigint) as lines_not_counted,
    cast(f.vehicles as bigint) as vehicles,
    f.census_usd,
    f.within_vehicles,
    f.beyond_vehicles,
    f.within_usd,
    f.beyond_usd,
    cast(f.months_actual as bigint) as months_actual,
    cast(f.actual_vehicles as bigint) as actual_vehicles,
    f.actual_through,
    least(1.0, q.annual_limit * 1.0 / f.vehicles) as yearly_share,
    f.within_usd / f.census_usd as quota_fill
from {{ ref('stg_list_quotas') }} as q
join filled as f on f.quota_heading = q.quota_heading and f.partner = q.partner
join {{ ref('stg_headings') }} as h on h.htsno = q.quota_heading
