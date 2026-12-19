-- Fact of the Tableau extract and the Power BI model: partner_measure_lines, one row per CN code a partner has
-- notified or enacted against US goods and period, with as_of, the day the enacted acts were last read. A code's
-- status on a chosen day is the row whose period holds it: period_from <= day and (period_until is null or day <=
-- period_until). The Power BI measure 'Lines on chosen date' counts those rows; Tableau's Gantt sheet draws each
-- period from period_from for its number of days (to as_of where it is open).
select
    m.member,
    m.code,
    m.hs6,
    m.period_from,
    m.period_until,
    m.status,
    m.act,
    m.annexes,
    m.enacted_rate,
    m.applies_from,
    m.reason,
    m.notices,
    m.notified_rate,
    m.rate_gap,
    cast(r.refreshed_on as date) as as_of
from {{ ref('partner_measure_lines') }} as m
cross join (select refreshed_on from {{ ref('stg_refreshes') }} where dataset = 'partner_measures') as r
