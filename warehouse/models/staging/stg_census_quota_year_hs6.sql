-- The quota partner's imports by 6-digit code of the quota's subheadings and month of 2026
-- (data/census/quota_monthly_hs6_2026.csv), summed straight from Census's detail lines in the same pass as
-- stg_census_quota_year but on their own, one row per code and month read, 0 included. The months here are the months
-- Census has published: quota_fill_monthly marks them actual and fills the others with 2025's.
select
    heading as quota_heading,
    partner,
    cast(year as integer) as year,
    cast(month as integer) as month,
    hs6,
    cast(value_usd as bigint) as value_usd
from {{ source('stored', 'census_quota_year_hs6') }}
