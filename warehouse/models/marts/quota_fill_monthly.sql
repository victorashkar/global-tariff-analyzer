-- A tariff-rate quota filled month by month in order of entry, one row per quota, partner, year and month.
--
-- Note 33(i) (stg_list_quotas) gives the United Kingdom's cars of twelve subheadings of 8703 the 7.5 points of
-- 9903.94.31 on at most 100,000 vehicles a year (annual_limit) and at most 25,000 in each calendar quarter
-- (quarter_limit), "except to the extent of any unused quantity carried forward from a prior quarter": Customs
-- carries the first quarter's unused quantity to the third and the second's to the fourth. "Articles entered in
-- excess of this quantity are subject to all applicable tariffs": the 25 points of the passenger-vehicle list
-- (9903.94.01). The cars come from Census by month (stg_census_quota_monthly; quantity 1 is a number of vehicles).
--
-- Each quarter takes, in order (w1 to w4 the quarters' cars within; v1 to v4 their cars; L and A the limits):
--
--   w1 = least(v1, L,          A)
--   w2 = least(v2, L,          A - w1)
--   w3 = least(v3, L + L - w1, A - w1 - w2)        the first quarter's unused L - w1 carried in
--   w4 = least(v4, L + L - w2, A - w1 - w2 - w3)   the second quarter's unused L - w2 carried in
--
-- and within a quarter the months fill it in order: a month's cars within are what the quarter's within leaves after
-- the earlier months of the quarter, at most its own cars. The rest of the month's cars are beyond. Census does not
-- say in what order the cars of one month entered, so the month's dollars within are its cars within at the month's
-- own value per car. A month Census revised below zero (none in 2025) takes nothing from the quarter: within 0.
--
-- This is the fill of the year's limits as note 33(i) states them from 2026 (100,000 a year, 25,000 a quarter),
-- applied to the months Census reports, as the country page applies it to the trade by code; 2025 itself had a
-- first-year limit of 65,205 from the heading's start on June 30. tariffatlas/quota_fill.py does the same in
-- Python, and tests/test_quota_fill.py holds the two together and works three made-up quarters by hand.
with months as (
    select
        quota_heading, partner, year, month,
        sum(quantity1) as vehicles,
        sum(cast(value_usd as double)) as census_usd,
        count(*) as lines,
        sum(case when unit1 <> 'NO' then 1 else 0 end) as lines_not_counted
    from {{ ref('stg_census_quota_monthly') }}
    group by quota_heading, partner, year, month
),

quarters as (
    select
        m.quota_heading, m.partner, m.year, q.quarter_limit as l, q.annual_limit as a,
        sum(case when m.month between 1 and 3 then greatest(m.vehicles, 0) else 0 end) as v1,
        sum(case when m.month between 4 and 6 then greatest(m.vehicles, 0) else 0 end) as v2,
        sum(case when m.month between 7 and 9 then greatest(m.vehicles, 0) else 0 end) as v3,
        sum(case when m.month between 10 and 12 then greatest(m.vehicles, 0) else 0 end) as v4
    from months as m
    join {{ ref('stg_list_quotas') }} as q on q.quota_heading = m.quota_heading and q.partner = m.partner
    group by m.quota_heading, m.partner, m.year, q.quarter_limit, q.annual_limit
),

first_quarter as (
    select *, least(v1, l, a) as w1 from quarters
),

second_quarter as (
    select *, least(v2, l, a - w1) as w2 from first_quarter
),

third_quarter as (
    select *, least(v3, l + l - w1, a - w1 - w2) as w3 from second_quarter
),

fourth_quarter as (
    select *, least(v4, l + l - w2, a - w1 - w2 - w3) as w4 from third_quarter
),

-- One row per quarter: its own limit, what is carried into it, the room it has (no more than what is left of the
-- year's limit), its cars and its cars within.
by_quarter as (
    select quota_heading, partner, year, 1 as quarter, l as quarter_limit, 0 as carried_in, least(l, a) as room,
           v1 as quarter_vehicles, w1 as quarter_within
    from fourth_quarter
    union all
    select quota_heading, partner, year, 2, l, 0, least(l, a - w1), v2, w2 from fourth_quarter
    union all
    select quota_heading, partner, year, 3, l, l - w1, least(l + l - w1, a - w1 - w2), v3, w3 from fourth_quarter
    union all
    select quota_heading, partner, year, 4, l, l - w2, least(l + l - w2, a - w1 - w2 - w3), v4, w4
    from fourth_quarter
),

filled as (
    select
        m.*,
        b.quarter, b.quarter_limit, b.carried_in, b.room, b.quarter_vehicles, b.quarter_within,
        coalesce(sum(greatest(m.vehicles, 0)) over (
            partition by m.quota_heading, m.partner, m.year, b.quarter order by m.month
            rows between unbounded preceding and 1 preceding), 0) as vehicles_before
    from months as m
    join by_quarter as b
        on b.quota_heading = m.quota_heading and b.partner = m.partner and b.year = m.year
       and b.quarter = cast(floor((m.month - 1) / 3.0) as integer) + 1
),

split as (
    select
        *,
        greatest(0, least(greatest(vehicles, 0), quarter_within - vehicles_before)) as within_vehicles
    from filled
)

select
    s.quota_heading,
    q.list_heading,
    s.partner,
    cast(s.year as bigint) as year,
    cast(s.quarter as bigint) as quarter,
    cast(s.month as bigint) as month,
    cast(cast(s.year as varchar) || '-' || lpad(cast(s.month as varchar), 2, '0') || '-01' as date) as month_start,
    cast(s.lines as bigint) as lines,
    cast(s.lines_not_counted as bigint) as lines_not_counted,
    cast(s.vehicles as bigint) as vehicles,
    round(s.census_usd, 2) as census_usd,
    cast(s.quarter_limit as bigint) as quarter_limit,
    cast(s.carried_in as bigint) as carried_in,
    cast(s.room as bigint) as room,
    cast(s.quarter_vehicles as bigint) as quarter_vehicles,
    cast(s.quarter_within as bigint) as quarter_within,
    cast(s.vehicles_before as bigint) as vehicles_before,
    cast(s.within_vehicles as bigint) as within_vehicles,
    cast(s.vehicles - s.within_vehicles as bigint) as beyond_vehicles,
    round(case when s.vehicles <> 0 then s.census_usd * s.within_vehicles / s.vehicles else 0 end, 2) as within_usd,
    round(s.census_usd - case when s.vehicles <> 0 then s.census_usd * s.within_vehicles / s.vehicles else 0 end, 2)
        as beyond_usd,
    hq.points as quota_points,
    hl.points as list_points
from split as s
join {{ ref('stg_list_quotas') }} as q on q.quota_heading = s.quota_heading
join {{ ref('stg_headings') }} as hq on hq.htsno = q.quota_heading
join {{ ref('stg_headings') }} as hl on hl.htsno = q.list_heading
