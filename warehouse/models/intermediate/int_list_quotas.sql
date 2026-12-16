-- How much of a list's trade from the quota's partner fits within a tariff-rate quota, one row per quota.
--
-- Note 33(i) limits 9903.94.31's 7.5 points to 100,000 of the United Kingdom's passenger vehicles a year from 2026,
-- and to 25,000 in a quarter (stg_list_quotas); the cars beyond pay the list's 25. The quota counts vehicles, the
-- trade is in dollars, so the share within it comes from a year of vehicles as they came, month by month: Census's
-- 2025 imports for consumption from the partner of every 10-digit line under the quota's subheadings, filled under
-- the rule in force since 2026 in the order the months came (quota_fill_monthly, basis 'standing'):
--
--   vehicles    = sum of quantity 1 over those lines (data/census/quota_lines_hts10.csv)   111,723 UK cars in 2025
--   within_usd  = sum over the months of the month's cars within the quota x the month's dollars per car
--   quota_fill  = within_usd / the year's dollars of those cars
--
-- A month after its quarter's room ran out pays 25 on all its cars; one before it 7.5 on all. So the share is that of
-- the cars that fit in each quarter, at the prices of their month, not the yearly 100,000 over the year's cars (the
-- quarterly 25,000 binds first when a quarter brings more than 25,000). The months are tested to add up to the
-- yearly count (quota_months_add_up_to_the_year). A year with fewer cars than every quarter's room fills to 1.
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

months as (
    select
        quota_heading, partner, year,
        count(*) as months,
        sum(vehicles) as month_vehicles,
        sum(within_quota) as within_vehicles,
        sum(value_usd) as month_usd,
        sum(within_quota_usd) as within_usd
    from {{ ref('quota_fill_monthly') }}
    where basis = 'standing'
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
    m.months,
    m.within_vehicles,
    m.within_usd,
    least(1.0, m.within_usd / m.month_usd) as quota_fill
from {{ ref('stg_list_quotas') }} as q
join lines as l on l.quota_heading = q.quota_heading and l.partner = q.partner
join months as m on m.quota_heading = q.quota_heading and m.partner = q.partner and m.year = l.year
join {{ ref('stg_headings') }} as h on h.htsno = q.quota_heading
