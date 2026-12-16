-- How a tariff-rate quota filled, month by month: for each quota, calendar year and month, the vehicles that came
-- (quota_vehicles_monthly, all lines of the month added up), how many of them fit within the quota and how many
-- came after the quarter's room ran out, and the room left. One row per basis, quota, year and month.
--
-- Note 33(i) (stg_list_quotas, quoted from the stored note): 9903.94.31's 7.5 points are for at most 100,000 of the
-- United Kingdom's passenger vehicles a calendar year from 2026 (65,205 in 2025), and at most 25,000 in each of
-- January to March, April to June, July to September and October to December, "except to the extent of any unused
-- quantity carried forward from a prior quarter": what the first quarter leaves unused is added to the third, what
-- the second leaves to the fourth. Cars beyond the room pay the list's 25 points. CBP fills the quota in the order
-- the cars are entered, so within a quarter each month takes what room the months before it left:
--
--   quarter room   = least(25,000 + carried in, the year's limit less what the quarters before used)
--   within (month) = least(cars so far in the quarter, room) - least(cars before the month, room)
--   beyond (month) = the month's cars - within
--
-- A month in which the room runs out has fill_date, the day it ran out on if the month's cars came evenly over its
-- days (the first day plus floor(days x room before the month / cars of the month)); an entry before that day fit
-- within, on it or after paid 25. Census counts a month, not a day, so the day is an estimate.
--
-- Two bases:
--   'as entered'  the note as it applied: from the day the heading's own words start it (June 30, 2025; June's
--                 cars cannot be told apart by day, so the first month counted is July 2025), 65,205 in 2025 and
--                 100,000 a year after; a quarter before the quota opened had no room to leave unused, so it carries
--                 nothing forward. The shipment page reads this one for an entry date.
--   'standing'    the rule in force since January 1, 2026 (100,000 a year, 25,000 a quarter) over every month of
--                 each year from January, as if it had always run: what the country page charges a year of cars by
--                 (int_list_quotas reads 2025, the last whole year Census has published).
-- Every car Census counts under the quota's subheadings is taken to claim the quota while there is room (an
-- importer who did not claim it would leave room for later cars).
with months as (
    select quota_heading, partner, year, month, sum(vehicles) as vehicles, sum(value_usd) as value_usd
    from {{ ref('quota_vehicles_monthly') }}
    group by quota_heading, partner, year, month
),

bases as (
    select 'as entered' as basis
    union all
    select 'standing' as basis
),

ruled as (
    select
        b.basis, q.quota_heading, q.list_heading, m.partner, m.year, m.month,
        cast(floor((m.month - 1) / 3) + 1 as integer) as quarter,
        {{ month_start('m.year', 'm.month') }} as month_start,
        m.vehicles, m.value_usd,
        q.quarter_limit, q.quota_from,
        case
            when b.basis = 'standing' or m.year >= year(q.annual_from) then q.annual_limit
            when m.year = q.first_year then q.first_year_limit
            else 0
        end as year_limit,
        case
            when b.basis = 'standing' then true
            when q.quota_from is null then m.year >= year(q.annual_from)
            else m.year * 100 + m.month > year(q.quota_from) * 100 + month(q.quota_from)
                 or (m.year * 100 + m.month = year(q.quota_from) * 100 + month(q.quota_from)
                     and day(q.quota_from) = 1)
        end as in_force
    from months as m
    join {{ ref('stg_list_quotas') }} as q on q.quota_heading = m.quota_heading and q.partner = m.partner
    cross join bases as b
),

counted as (
    select *, case when in_force then greatest(vehicles, 0) else 0 end as counted_vehicles
    from ruled
),

quarters as (
    select
        basis, quota_heading, partner, year, quarter,
        max(year_limit) as year_limit,
        case when max(case when in_force then 1 else 0 end) = 1 then max(quarter_limit) else 0 end as own_limit,
        sum(counted_vehicles) as quarter_vehicles
    from counted
    group by basis, quota_heading, partner, year, quarter
),

-- Each year's four quarters side by side, so the third and fourth can take what the first and second left unused.
years as (
    select
        basis, quota_heading, partner, year, max(year_limit) as year_limit,
        coalesce(max(case when quarter = 1 then own_limit end), 0) as limit_1,
        coalesce(max(case when quarter = 1 then quarter_vehicles end), 0) as vehicles_1,
        coalesce(max(case when quarter = 2 then own_limit end), 0) as limit_2,
        coalesce(max(case when quarter = 2 then quarter_vehicles end), 0) as vehicles_2
    from quarters
    group by basis, quota_heading, partner, year
),

limited as (
    select
        q.basis, q.quota_heading, q.partner, q.year, q.quarter, q.quarter_vehicles, q.own_limit,
        case
            when q.own_limit = 0 then 0
            when q.quarter = 3 then y.limit_1 - least(y.vehicles_1, y.limit_1)
            when q.quarter = 4 then y.limit_2 - least(y.vehicles_2, y.limit_2)
            else 0
        end as carried_in,
        y.year_limit
    from quarters as q
    join years as y on y.basis = q.basis and y.quota_heading = q.quota_heading and y.partner = q.partner
                   and y.year = q.year
),

roomed as (
    select
        *,
        least(own_limit + carried_in, quarter_vehicles) as quarter_used_uncapped
    from limited
),

-- The year's limit: a quarter's room is also at most what the year's limit leaves after the quarters before it.
capped as (
    select
        *,
        greatest(0, least(own_limit + carried_in,
                          year_limit - least(year_limit, coalesce(sum(quarter_used_uncapped) over (
                              partition by basis, quota_heading, partner, year order by quarter
                              rows between unbounded preceding and 1 preceding), 0)))) as quarter_room
    from roomed
),

filled as (
    select
        c.basis, c.quota_heading, c.list_heading, c.partner, c.year, c.month, c.quarter, c.month_start,
        day(last_day(c.month_start)) as days_in_month,
        c.in_force, c.vehicles, c.value_usd, c.year_limit, c.quarter_limit,
        r.carried_in, r.quarter_room, c.counted_vehicles,
        coalesce(sum(c.counted_vehicles) over (
            partition by c.basis, c.quota_heading, c.partner, c.year, c.quarter order by c.month
            rows between unbounded preceding and 1 preceding), 0) as before_in_quarter
    from counted as c
    join capped as r on r.basis = c.basis and r.quota_heading = c.quota_heading and r.partner = c.partner
                    and r.year = c.year and r.quarter = c.quarter
),

split as (
    select
        *,
        least(before_in_quarter + counted_vehicles, quarter_room) - least(before_in_quarter, quarter_room)
            as within_quota,
        greatest(0, quarter_room - before_in_quarter) as room_before
    from filled
),

-- The date of the data: the newest of the note's and the monthly files' retrieval.
as_of as (
    select cast(greatest(cast({{ json_field('lists', 'retrieved') }} as date),
                         cast({{ json_field('census_quota_monthly', 'retrieved') }} as date)) as date) as as_of
    from {{ source('stored', 'manifest') }}
)

select
    a.as_of, basis, quota_heading, list_heading, partner, year, month, quarter, month_start, days_in_month, in_force,
    vehicles, value_usd, year_limit, quarter_limit, carried_in, quarter_room,
    room_before,
    room_before - within_quota as room_after,
    within_quota,
    counted_vehicles - within_quota as beyond_quota,
    vehicles - counted_vehicles as before_quota,
    round(case when vehicles > 0 then value_usd * within_quota / vehicles else 0 end, 2) as within_quota_usd,
    round(case when vehicles > 0 then value_usd * (vehicles - within_quota) / vehicles else value_usd end, 2)
        as outside_quota_usd,
    case
        when in_force and room_before > 0 and counted_vehicles >= room_before
            then {{ add_days('month_start', 'floor(days_in_month * room_before * 1.0 / counted_vehicles)') }}
    end as fill_date
from split
cross join as_of as a
