-- The quota partner's US imports for consumption of every 10-digit line under the subheadings a tariff-rate quota
-- names, month by month of the quota's own year, 2026 (data/census/quota_monthly_hts10_2026.csv, written by
-- scripts/refresh.py census_quota_year): each monthly IMDB file's year to date less the file before it, January
-- alone, through the latest month Census has published. Quantity 1 of every line of 8703 is a number of vehicles
-- (unit NO). The test quota_year_lines_add_up_to_census_hs6 holds the lines to the 6-digit totals read in the same
-- pass, month by month to the dollar. On Snowflake the file is the table raw.census_quota_year from infra/snowflake.tf.
select
    heading as quota_heading,
    partner,
    cast(year as integer) as year,
    cast(month as integer) as month,
    hts10,
    unit1,
    cast(quantity1 as bigint) as quantity1,
    cast(value_usd as bigint) as value_usd
from {{ source('stored', 'census_quota_year') }}
