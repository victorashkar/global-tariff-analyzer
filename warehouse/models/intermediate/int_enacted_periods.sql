-- The status of each annex of the EU's measures acts against US goods, period by period. A period starts on every
-- day something changes for the annex: its act enters into force, its duty applies (Article 2's date), a suspension
-- of its act starts or ends, or its act is repealed. Each period is judged on its first day, by the same rule as
-- tariffatlas/enacted.py:
--   before the act enters into force, or from the day it is repealed   not enacted (left out here)
--   on a day a suspension of the act covers                            enacted, pending: suspended by <act>
--   before the day the annex applies from                              enacted, pending: applies from <date>
--   otherwise                                                          in force
-- Neighbouring periods with the same status and reason are joined; period_until is the last day (null: open).
with annexes as (
    select distinct l.act, l.annex, l.applies_from, l.in_force_from, l.repealed_from
    from {{ ref('stg_enacted_lines') }} as l
),

suspensions as (
    select * from {{ ref('stg_enacted_suspensions') }}
),

boundaries as (
    select act, annex, in_force_from as day from annexes
    union select act, annex, applies_from from annexes
    union select act, annex, repealed_from from annexes where repealed_from is not null
    union select a.act, a.annex, s.suspended_from from annexes as a join suspensions as s on s.act = a.act
    union select a.act, a.annex, {{ next_day('s.suspended_until') }}
    from annexes as a join suspensions as s on s.act = a.act
    where s.suspended_until is not null
),

covering as (
    select b.act, b.annex, b.day, min(s.suspending_act) as suspending_act
    from boundaries as b
    join suspensions as s
        on s.act = b.act and s.suspended_from <= b.day and (s.suspended_until is null or b.day <= s.suspended_until)
    group by b.act, b.annex, b.day
),

judged as (
    select
        b.act,
        b.annex,
        b.day,
        case
            when b.day < a.in_force_from or (a.repealed_from is not null and b.day >= a.repealed_from) then 'not enacted'
            when c.suspending_act is not null then 'enacted, pending'
            when b.day < a.applies_from then 'enacted, pending'
            else 'in force'
        end as status,
        case
            when b.day < a.in_force_from or (a.repealed_from is not null and b.day >= a.repealed_from) then ''
            when c.suspending_act is not null then 'suspended by ' || c.suspending_act
            when b.day < a.applies_from then 'applies from ' || cast(a.applies_from as varchar)
            else ''
        end as reason,
        case
            when c.suspending_act is not null then c.suspending_act
            else b.act
        end as reason_act
    from boundaries as b
    join annexes as a on a.act = b.act and a.annex = b.annex
    left join covering as c on c.act = b.act and c.annex = b.annex and c.day = b.day
),

changes as (
    select
        *,
        case when lag(status || '|' || reason) over (partition by act, annex order by day) = status || '|' || reason
             then 0 else 1 end as starts
    from judged
),

numbered as (
    select *, sum(starts) over (partition by act, annex order by day rows unbounded preceding) as period
    from changes
),

periods as (
    select act, annex, period, min(day) as period_from, min(status) as status, min(reason) as reason,
           min(reason_act) as reason_act
    from numbered
    group by act, annex, period
),

bounded as (
    select
        act, annex, period_from,
        lead(period_from) over (partition by act, annex order by period_from) as next_from,
        status, reason, reason_act
    from periods
)

select
    act,
    annex,
    period_from,
    case when next_from is not null then {{ day_before('next_from') }} end as period_until,
    status,
    reason,
    reason_act
from bounded
where status <> 'not enacted'
