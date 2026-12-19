-- Each CN code a partner has notified to the WTO against US goods or enacted against them, period by period: on
-- every day of a period the code is 'notified only', 'enacted, pending' or 'in force', with the enacted rate and the
-- act and annexes it comes from, beside the notified rate and the notices that list the code. The same rule as
-- tariffatlas/enacted.py (Enacted.code_status), which the app answers with; tests/test_enacted_measures.py holds the
-- two together on every code and every period's first day.
--
-- A period starts on each day something changes for the code: a period of one of its annexes starts or ends
-- (int_enacted_periods) or a notice listing it is circulated. On that day:
--   status          the best status among the annexes that hold the code (in force, then enacted pending); where
--                   none holds it, 'notified only' if a notice circulated by then lists it; neither: no row
--   act             of the annexes with that status, the newest act (2025/1564 over 2025/778)
--   annexes         that act's annexes holding the code, joined by ' '
--   enacted_rate    the sum of their duties: an act listing a code in two annexes lays both duties on it
--                   (9504 40 00 in 2025/1564's Annexes I and II, 10% + 4%); a code printed as two TARIC lines at
--                   one rate (aircraft, Annex XI) counts that rate once
--   applies_from    the earliest date those annexes apply from
--   reason          'suspended by <act>' or 'applies from <date>' for a pending code
--   notices         the notices circulated by then that list the code; notified_rate the highest rate they print
--   rate_gap        enacted_rate - notified_rate, where both are known (negative: enacted lower than notified)
-- Neighbouring periods alike in all of these are joined; period_until is the last day, null when open.
with annex_lines as (
    select member, act, annex, code, max(extra_rate) as extra_rate, max(applies_from) as applies_from
    from {{ ref('stg_enacted_lines') }}
    group by member, act, annex, code
),

entries as (
    select
        l.member, l.code, l.act, l.annex, l.extra_rate, l.applies_from,
        p.period_from, p.period_until, p.status, p.reason,
        cast(split_part(l.act, '/', 1) as integer) * 100000 + cast(split_part(l.act, '/', 2) as integer) as act_order
    from annex_lines as l
    join {{ ref('int_enacted_periods') }} as p on p.act = l.act and p.annex = l.annex
),

notified as (
    select l.member, l.code, l.symbol, l.extra_rate, n.circulated
    from {{ ref('stg_wto_notice_lines') }} as l
    join {{ ref('stg_wto_notices') }} as n on n.symbol = l.symbol
),

boundaries as (
    select member, code, period_from as day from entries
    union select member, code, {{ next_day('period_until') }} from entries where period_until is not null
    union select member, code, circulated from notified
),

held as (
    select
        b.member, b.code, b.day, e.act, e.act_order, e.annex, e.extra_rate, e.applies_from, e.status, e.reason,
        case e.status when 'in force' then 0 else 1 end as rank_
    from boundaries as b
    join entries as e
        on e.member = b.member and e.code = b.code and e.period_from <= b.day
        and (e.period_until is null or b.day <= e.period_until)
),

best_rank as (
    select member, code, day, min(rank_) as rank_ from held group by member, code, day
),

best_act as (
    select h.member, h.code, h.day, h.rank_, max(h.act_order) as act_order
    from held as h
    join best_rank as r on r.member = h.member and r.code = h.code and r.day = h.day and r.rank_ = h.rank_
    group by h.member, h.code, h.day, h.rank_
),

enacted_on as (
    select
        h.member, h.code, h.day,
        min(h.status) as status,
        min(h.act) as act,
        {{ sorted_distinct_agg('h.annex', ' ') }} as annexes,
        sum(h.extra_rate) as enacted_rate,
        min(h.applies_from) as applies_from,
        min(h.reason) as reason
    from held as h
    join best_act as a
        on a.member = h.member and a.code = h.code and a.day = h.day and a.rank_ = h.rank_
        and a.act_order = h.act_order
    group by h.member, h.code, h.day
),

notified_on as (
    select
        b.member, b.code, b.day,
        {{ sorted_distinct_agg('n.symbol', ' ') }} as notices,
        max(n.extra_rate) as notified_rate,
        min(n.circulated) as first_notified
    from boundaries as b
    join notified as n on n.member = b.member and n.code = b.code and n.circulated <= b.day
    group by b.member, b.code, b.day
),

judged as (
    select
        b.member, b.code, b.day,
        coalesce(e.status, case when n.notices is not null then 'notified only' end) as status,
        e.act, e.annexes, e.enacted_rate, e.applies_from, coalesce(e.reason, '') as reason,
        n.notices, n.notified_rate, n.first_notified
    from boundaries as b
    left join enacted_on as e on e.member = b.member and e.code = b.code and e.day = b.day
    left join notified_on as n on n.member = b.member and n.code = b.code and n.day = b.day
),

keyed as (
    select
        *,
        coalesce(status, '') || '|' || coalesce(act, '') || '|' || coalesce(annexes, '') || '|'
            || coalesce(cast(enacted_rate as varchar), '') || '|' || reason || '|' || coalesce(notices, '') || '|'
            || coalesce(cast(notified_rate as varchar), '') as state
    from judged
),

changes as (
    select
        *,
        case when lag(state) over (partition by member, code order by day) = state then 0 else 1 end as starts
    from keyed
),

numbered as (
    select *, sum(starts) over (partition by member, code order by day rows unbounded preceding) as period
    from changes
),

periods as (
    select
        member, code, period, min(day) as period_from, min(status) as status, min(act) as act,
        min(annexes) as annexes, min(enacted_rate) as enacted_rate, min(applies_from) as applies_from,
        min(reason) as reason, min(notices) as notices, min(notified_rate) as notified_rate,
        min(first_notified) as first_notified
    from numbered
    group by member, code, period
),

bounded as (
    select *, lead(period_from) over (partition by member, code order by period_from) as next_from
    from periods
)

select
    member,
    code,
    substr(code, 1, 6) as hs6,
    period_from,
    case when next_from is not null then {{ day_before('next_from') }} end as period_until,
    status,
    act,
    annexes,
    enacted_rate,
    applies_from,
    case
        when reason like 'suspended by %' then substr(reason, 14)
        when act is not null then act
    end as reason_act,
    reason,
    notices,
    notified_rate,
    first_notified,
    notices is not null as notified,
    enacted_rate - notified_rate as rate_gap
from bounded
where status is not null
