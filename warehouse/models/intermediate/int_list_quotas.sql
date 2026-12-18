-- How much of a list's trade from the quota's partner fits within a tariff-rate quota, one row per quota.
--
-- Note 33(i) limits 9903.94.31's 7.5 points to 100,000 of the United Kingdom's passenger vehicles a year from 2026
-- and to 25,000 a quarter, with a quarter's unused quantity carried to the quarter after next (stg_list_quotas); the
-- cars beyond pay the list's 25. The quota counts vehicles, the trade is in dollars, so the share within it comes from
-- a year of Census's imports from the partner under the quota's subheadings, filled into the quota month by month in
-- order of entry (the mart quota_fill_monthly):
--
--   quota_fill   = dollars within the quota / all the year's dollars of those cars   (quota_fill_monthly)
--
-- The year is the latest Census has months of (census_year: 2026, the quota's own year), its months not yet
-- published projected from the year before's same months (real_months and projected_months count them, months_basis
-- says which are which). The year before's share (2025, which stood in for the quota's year until 2026's months were
-- out) is kept beside it as stand_in_fill, so the change shows. quota_fill is the share of the cars' dollars that
-- enters at the quota's rate; scenario_list_coverage applies it to the partner's trade by code on the quota's
-- subheadings. yearly_share is the share the year's limit alone would give, annual_limit / vehicles at most 1, kept
-- beside it: it takes the quarterly limit never to bind, which 2025's first quarter (46,747 cars against 25,000)
-- shows it can. 2025's months are held to the December file's year to date (census_quota_lines) by the test
-- quota_months_add_up_to_the_year.
with years as (
    select
        quota_heading, partner, year,
        sum(case when not projected then 1 else 0 end) as real_months,
        sum(case when projected then 1 else 0 end) as projected_months,
        min(case when not projected then month end) as first_real_month,
        max(case when not projected then month end) as last_real_month,
        min(case when projected then month end) as first_projected_month,
        max(case when projected then month end) as last_projected_month,
        max(case when projected then basis_year end) as projected_from_year,
        sum(lines) as lines,
        sum(lines_not_counted) as lines_not_counted,
        sum(vehicles) as vehicles,
        sum(census_usd) as census_usd,
        sum(within_vehicles) as within_vehicles,
        sum(beyond_vehicles) as beyond_vehicles,
        sum(within_usd) as within_usd,
        sum(beyond_usd) as beyond_usd
    from {{ ref('quota_fill_monthly') }}
    group by quota_heading, partner, year
),

latest as (
    select quota_heading, partner, max(year) as year from years where real_months > 0 group by quota_heading, partner
),

{%- set ym = "cast(y.year as varchar) || '-' || lpad(cast(y.%s as varchar), 2, '0')" %}

chosen as (
    select
        y.*,
        {{ ym % 'first_real_month' }} || ' to ' || {{ ym % 'last_real_month' }} || ' from Census'
        || case when y.projected_months > 0
                then '; ' || {{ ym % 'first_projected_month' }} || ' to ' || {{ ym % 'last_projected_month' }}
                     || ' projected from the same months of ' || cast(y.projected_from_year as varchar)
                else '' end as months_basis
    from years as y
    join latest as l on l.quota_heading = y.quota_heading and l.partner = y.partner and l.year = y.year
)

select
    q.quota_heading, q.list_heading, q.partner, q.subheadings, q.annual_limit, q.annual_from, q.quarter_limit,
    h.rate_kind as quota_rate_kind,
    h.points as quota_points,
    h.status as quota_status,
    c.year as census_year,
    c.real_months,
    c.projected_months,
    c.months_basis,
    c.lines,
    c.lines_not_counted,
    c.vehicles,
    c.census_usd,
    c.within_vehicles,
    c.beyond_vehicles,
    c.within_usd,
    c.beyond_usd,
    least(1.0, q.annual_limit * 1.0 / c.vehicles) as yearly_share,
    c.within_usd / c.census_usd as quota_fill,
    s.year as stand_in_year,
    s.within_usd / s.census_usd as stand_in_fill
from {{ ref('stg_list_quotas') }} as q
join chosen as c on c.quota_heading = q.quota_heading and c.partner = q.partner
left join years as s on s.quota_heading = c.quota_heading and s.partner = c.partner and s.year = c.year - 1
join {{ ref('stg_headings') }} as h on h.htsno = q.quota_heading
