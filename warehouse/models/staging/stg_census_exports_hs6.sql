-- The same exports by 6-digit code, summed by the reader straight from the 10-digit Schedule B numbers
-- (data/census/exports_hs6.csv): Census's 6-digit totals. The test census_exports_sb8_add_up_to_hs6 holds the 8-digit
-- lines to them to the dollar.
select
    partner,
    cast(year as integer) as year,
    hs6,
    cast(value_usd as bigint) as value_usd
from {{ source('stored', 'census_exports_hs6') }}
