-- Each set of lists (int_list_set_members) for each partner every list of it reaches, one row per set, partner and
-- list, with the rate the partner is charged on the list: its own heading's where the list's note names one
-- (stg_partner_list_rates: Japan's car parts at 15% in all, kind 'total'), else the list heading's own.
with members as (
    select * from {{ ref('int_list_set_members') }}
),

partners as (
    select distinct partner, year from {{ ref('stg_code_trade') }}
),

reached as (
    select
        m.list_set, m.lists, m.heading, t.partner, t.year,
        coalesce(o.rate_heading, m.heading) as rate_heading,
        coalesce(o.rate_kind, m.rate_kind) as rate_kind,
        coalesce(o.points, m.points) as points
    from members as m
    cross join partners as t
    left join {{ ref('stg_partner_list_rates') }} as o on o.heading = m.heading and o.partner = t.partner
    where {{ reaches('m.countries', 't.partner') }}
),

whole as (
    select list_set, partner
    from reached
    group by list_set, partner, lists
    having count(*) = lists
)

select r.list_set, r.heading, r.partner, r.year, r.rate_heading, r.rate_kind, r.points
from reached as r
join whole as w on w.list_set = r.list_set and w.partner = r.partner
