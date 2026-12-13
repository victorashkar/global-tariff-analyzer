-- The same Census lines as stg_census_hts10, added up by 6-digit code as scripts/refresh.py read them
-- (data/census/imports_hs6_ch44_87_94.csv): the totals the test hts10_lines_add_up_to_census_hs6 holds the
-- 10-digit lines of int_vehicles_wood_lines to, so that a line the list join drops or counts twice shows.
select
    partner,
    cast(year as integer) as year,
    hs6,
    cast(value_usd as double) as value_usd
from {{ source('stored', 'census_hs6') }}
