-- The units of a list that a tariff-rate quota of it names, for the quota's partner: one row per quota and unit of
-- int_list_units under the list heading whose subheading is one the quota names (note 33(i): the twelve subheadings
-- of 8703 of the United Kingdom's cars under 9903.94.31, on the passenger-vehicle list 9903.94.01), with the share of
-- them that fits within the quota (int_list_quotas.quota_fill) and the quota heading's rate.
select
    q.quota_heading, q.list_heading, q.partner, u.hs6, u.sub8, u.unit, u.weight,
    q.quota_fill, q.quota_rate_kind, q.quota_points
from {{ ref('int_list_quotas') }} as q
join (select distinct heading, hs6, sub8, unit, weight from {{ ref('int_list_units') }}) as u
    on u.heading = q.list_heading and {{ has_word('q.subheadings', 'u.sub8') }}
