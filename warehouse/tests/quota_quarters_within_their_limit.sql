-- No quarter lets more cars in at the quota's rate than note 33(i) allows: 25,000 a quarter plus only what the first
-- quarter left unused (carried to the third) or the second (carried to the fourth), so a first or second quarter
-- holds at most 25,000; no year more than its limit (100,000; 65,205 in 2025); the room left never rises within a
-- quarter; and a quarter whose room ran out has one month with the day it ran out, the months after it none within.
-- Rows returned fail.
with quarters as (
    select basis, quota_heading, year, quarter, max(quarter_limit) as quarter_limit, max(carried_in) as carried_in,
           max(year_limit) as year_limit, sum(within_quota) as within_quota,
           sum(case when fill_date is not null then 1 else 0 end) as fill_months,
           min(room_after) as room_left
    from {{ ref('quota_fill_monthly') }}
    group by basis, quota_heading, year, quarter
),

years as (
    select basis, quota_heading, year, max(year_limit) as year_limit, sum(within_quota) as within_quota
    from {{ ref('quota_fill_monthly') }}
    group by basis, quota_heading, year
)

select basis, quota_heading, year, quarter, 'more within than the quarter allows' as failure
from quarters
where within_quota > quarter_limit + carried_in
   or (quarter in (1, 2) and (carried_in <> 0 or within_quota > quarter_limit))
union all
select basis, quota_heading, year, quarter, 'a carry into the third or fourth quarter beyond what the first or second left'
from quarters as q
where quarter in (3, 4) and carried_in > quarter_limit - coalesce((
    select p.within_quota from quarters as p
    where p.basis = q.basis and p.quota_heading = q.quota_heading and p.year = q.year and p.quarter = q.quarter - 2),
    0)
union all
select basis, quota_heading, year, 0, 'more within than the year allows'
from years
where within_quota > year_limit
union all
select basis, quota_heading, year, quarter, 'room ran out with no fill day, or more than one'
from quarters
where fill_months > 1 or (room_left = 0 and within_quota > 0 and fill_months = 0)
union all
select f.basis, f.quota_heading, f.year, f.quarter, 'cars within after the quarter filled, or room rising'
from {{ ref('quota_fill_monthly') }} as f
join {{ ref('quota_fill_monthly') }} as later
    on later.basis = f.basis and later.quota_heading = f.quota_heading and later.year = f.year
   and later.quarter = f.quarter and later.month > f.month
where (f.room_after = 0 and later.within_quota > 0) or later.room_before > f.room_after
