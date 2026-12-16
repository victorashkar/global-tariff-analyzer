-- The quota partner's US imports for consumption of every 10-digit line under the subheadings a tariff-rate quota
-- names, month by month (data/census/quota_monthly_hts10.csv, written by scripts/refresh.py census_quota_monthly):
-- each monthly IMDB file's year to date less the file before it, January alone, so a revision Census prints in a
-- later file lands in that month and the months add up to the December file's year (census_quota_lines; the test
-- quota_months_add_up_to_the_year holds them together line by line). Quantity 1 of every line of 8703 is a number
-- of vehicles (unit NO). On Snowflake the file is the table raw.census_quota_monthly from infra/snowflake.tf.
select
    heading as quota_heading,
    partner,
    cast(year as integer) as year,
    cast(month as integer) as month,
    hts10,
    unit1,
    cast(quantity1 as bigint) as quantity1,
    cast(value_usd as bigint) as value_usd
from {{ source('stored', 'census_quota_monthly') }}
