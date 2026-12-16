-- The months of a quota's cars add up to the year Census's December file counts: for every year of
-- data/census/quota_lines_hts10.csv (2025: 111,723 UK cars), the vehicles and dollars of its twelve months in
-- quota_vehicles_monthly equal the year to date of the December file, line by line and in all, and the twelve months
-- are all there; quota_fill_monthly keeps every car of each month once, within, beyond or before the quota. Rows
-- returned fail.
with year_lines as (
    select heading as quota_heading, partner, cast(year as integer) as year, hts10,
           cast(quantity1 as bigint) as vehicles, cast(value_usd as double) as value_usd
    from {{ source('stored', 'census_quota_lines') }}
),

month_lines as (
    select quota_heading, partner, year, hts10, sum(vehicles) as vehicles, sum(value_usd) as value_usd,
           count(distinct month) as months
    from {{ ref('quota_vehicles_monthly') }}
    where year in (select year from year_lines)
    group by quota_heading, partner, year, hts10
),

years as (
    select quota_heading, partner, year, count(distinct month) as months
    from {{ ref('quota_vehicles_monthly') }}
    where year in (select year from year_lines)
    group by quota_heading, partner, year
)

select coalesce(y.quota_heading, m.quota_heading) as quota_heading, coalesce(y.hts10, m.hts10) as hts10,
       'a line whose months do not add up to its year' as failure
from year_lines as y
full outer join month_lines as m
    on m.quota_heading = y.quota_heading and m.partner = y.partner and m.year = y.year and m.hts10 = y.hts10
where coalesce(y.vehicles, 0) <> coalesce(m.vehicles, 0) or abs(coalesce(y.value_usd, 0) - coalesce(m.value_usd, 0)) > 0.5
union all
select quota_heading, cast(year as varchar), 'a year without its twelve months'
from years
where months <> 12
union all
select quota_heading, basis || ' ' || cast(year as varchar) || '-' || cast(month as varchar),
       'a month whose cars are not all within, beyond or before the quota'
from {{ ref('quota_fill_monthly') }}
where within_quota + beyond_quota + before_quota <> vehicles or within_quota < 0 or beyond_quota < 0
   or before_quota < 0
