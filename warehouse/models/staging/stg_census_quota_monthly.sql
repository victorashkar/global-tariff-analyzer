-- The vehicles of each tariff-rate quota by month and 10-digit line (US Census Bureau,
-- data/census/quota_monthly/YYYY-MM.csv, written by scripts/refresh.py census_quota_monthly): the quota partner's
-- imports for consumption of every line under the subheadings the quota names (note 33(i): the United Kingdom's
-- passenger vehicles of twelve subheadings of 8703 under 9903.94.31), each month its file's year to date less the
-- file before it. vehicles is quantity 1, a number of vehicles (unit NO) on every line of 8703.
select
    heading as quota_heading,
    partner,
    cast(year as integer) as year,
    cast(month as integer) as month,
    hts10,
    unit1,
    cast(vehicles as bigint) as vehicles,
    cast(value_usd as double) as value_usd
from {{ source('stored', 'census_quota_monthly') }}
