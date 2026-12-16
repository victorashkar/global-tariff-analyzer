-- No quarter takes more of the quota than note 33(i) allows and no year more than its limit. A quarter's cars within
-- are at most 25,000 (quarter_limit) plus the unused quantity carried into it (none into the first and second
-- quarters, so those are at most 25,000 flat), never more than the quarter's own cars, and the months of a quarter
-- add up to its cars within; a year's cars within are at most 100,000 (annual_limit). Rows returned fail.
with quarters as (
    select
        quota_heading, partner, year, quarter,
        max(quarter_limit) as quarter_limit,
        max(carried_in) as carried_in,
        max(quarter_within) as quarter_within,
        max(quarter_vehicles) as quarter_vehicles,
        sum(within_vehicles) as months_within
    from {{ ref('quota_fill_monthly') }}
    group by quota_heading, partner, year, quarter
),

years as (
    select f.quota_heading, f.partner, f.year, max(q.annual_limit) as annual_limit, sum(f.within_vehicles) as within
    from {{ ref('quota_fill_monthly') }} as f
    join {{ ref('stg_list_quotas') }} as q on q.quota_heading = f.quota_heading
    group by f.quota_heading, f.partner, f.year
)

select quota_heading, partner, year, quarter, 'quarter beyond 25,000 and what is carried into it' as failure
from quarters
where quarter_within > quarter_limit + carried_in
   or (quarter in (1, 2) and (carried_in <> 0 or quarter_within > quarter_limit))
union all
select quota_heading, partner, year, quarter, 'quarter within beyond its cars, or its months not adding up'
from quarters
where quarter_within > quarter_vehicles or months_within <> quarter_within
union all
select quota_heading, partner, year, null, 'year beyond its limit'
from years
where within > annual_limit
