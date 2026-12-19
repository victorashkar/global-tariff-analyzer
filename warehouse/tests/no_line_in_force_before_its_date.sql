-- No line is in force before its date: no period of partner_measure_lines (or of int_enacted_periods, the annex
-- periods it is built from) marked 'in force' starts before the day its act entered into force or the day its
-- annex applies from, runs on or past the day its act is repealed, or shares a day with a suspension of its act.
-- Any row is a failure.
with in_force as (
    select p.act, p.annex, p.period_from, p.period_until
    from {{ ref('int_enacted_periods') }} as p
    where p.status = 'in force'
    union all
    select m.act, l.annex, m.period_from, m.period_until
    from {{ ref('partner_measure_lines') }} as m
    join {{ ref('stg_enacted_lines') }} as l on l.member = m.member and l.act = m.act and l.code = m.code
    where m.status = 'in force'
),

dated as (
    select distinct i.*, l.applies_from, l.in_force_from, l.repealed_from
    from in_force as i
    join {{ ref('stg_enacted_lines') }} as l on l.act = i.act and l.annex = i.annex
)

select 'in force before its annex applies' as problem, act, annex, period_from
from dated where period_from < applies_from

union all

select 'in force before its act' as problem, act, annex, period_from
from dated where period_from < in_force_from

union all

select 'in force after its act is repealed' as problem, act, annex, period_from
from dated
where repealed_from is not null and (period_until is null or period_until >= repealed_from)

union all

select 'in force while suspended by ' || s.suspending_act as problem, d.act, d.annex, d.period_from
from dated as d
join {{ ref('stg_enacted_suspensions') }} as s
    on s.act = d.act
    and s.suspended_from <= coalesce(d.period_until, cast('9999-12-31' as date))
    and (s.suspended_until is null or d.period_from <= s.suspended_until)
