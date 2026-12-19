-- Each CN code of partner_measure_lines with its status on the day the EU's enacted acts were last read (the
-- manifest's date of `enacted`, stg_refreshes' partner_measures): the period of the code that holds that day. The
-- snapshot partner_measure_lines_history keeps it from refresh to refresh, so data/history/partner_measure_lines.csv
-- shows a line going from 'enacted, pending' to 'in force' (or back) on the refresh after the day it changed.
-- Text columns are '' rather than null, as the history files keep them.
with as_of as (
    select cast(refreshed_on as date) as as_of, refreshed_on
    from {{ ref('stg_refreshes') }}
    where dataset = 'partner_measures'
)

select
    m.member || '/' || m.code as line_key,
    m.member,
    m.code,
    m.status,
    coalesce(m.act, '') as act,
    coalesce(m.annexes, '') as annexes,
    m.enacted_rate,
    coalesce(cast(m.applies_from as varchar), '') as applies_from,
    m.reason,
    coalesce(m.notices, '') as notices,
    m.notified_rate,
    a.refreshed_on
from {{ ref('partner_measure_lines') }} as m
cross join as_of as a
where m.period_from <= a.as_of and (m.period_until is null or a.as_of <= m.period_until)
