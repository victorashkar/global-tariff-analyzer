-- Every car of each month of stg_census_quota_monthly is in quota_vehicles_monthly once: the incremental model
-- neither drops a month nor holds one twice, and a month's stored file changed after the model took it in fails here
-- until census_reload_from takes that month in again. Rows returned fail.
with stored as (
    select year, month, quota_heading, sum(vehicles) as vehicles, sum(value_usd) as value_usd
    from {{ ref('stg_census_quota_monthly') }}
    group by year, month, quota_heading
),

built as (
    select year, month, quota_heading, sum(vehicles) as vehicles, sum(value_usd) as value_usd
    from {{ ref('quota_vehicles_monthly') }}
    group by year, month, quota_heading
)

select coalesce(s.year, b.year) as year, coalesce(s.month, b.month) as month,
       coalesce(s.quota_heading, b.quota_heading) as quota_heading
from stored as s
full outer join built as b on b.year = s.year and b.month = s.month and b.quota_heading = s.quota_heading
where s.year is null or b.year is null or s.vehicles <> b.vehicles or abs(s.value_usd - b.value_usd) > 0.5
