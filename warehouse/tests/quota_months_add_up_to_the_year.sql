-- The months of the quota's lines (stg_census_quota_monthly, each file's year to date less the one before) add up,
-- line by line, to the December file's year to date (census_quota_lines) of every year that file holds (2025): the
-- same vehicles and the same dollars, and no line in one file only. A month dropped or read twice, or a line of
-- another unit, shows here. A year with no December file stored (2026, still running) is not compared. Rows
-- returned fail.
with months as (
    select quota_heading, partner, year, hts10, sum(quantity1) as vehicles, sum(value_usd) as value_usd
    from {{ ref('stg_census_quota_monthly') }}
    where year in (select cast(year as integer) from {{ source('stored', 'census_quota_lines') }})
    group by quota_heading, partner, year, hts10
),

year_to_date as (
    select heading as quota_heading, partner, cast(year as integer) as year, hts10,
           cast(quantity1 as bigint) as vehicles, cast(value_usd as bigint) as value_usd
    from {{ source('stored', 'census_quota_lines') }}
)

select
    coalesce(m.quota_heading, y.quota_heading) as quota_heading,
    coalesce(m.hts10, y.hts10) as hts10,
    m.vehicles as month_vehicles, y.vehicles as year_vehicles,
    m.value_usd as month_usd, y.value_usd as year_usd
from months as m
full outer join year_to_date as y
    on y.quota_heading = m.quota_heading and y.partner = m.partner and y.year = m.year and y.hts10 = m.hts10
where m.hts10 is null or y.hts10 is null or m.vehicles <> y.vehicles or m.value_usd <> y.value_usd
