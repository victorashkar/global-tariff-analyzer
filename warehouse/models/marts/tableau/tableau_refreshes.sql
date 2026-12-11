-- Dimension of the Tableau extract: one row per refresh date, that is every date on which the dated history
-- starts or ends a period of a heading, an ordinary line or a WITS series. For the headings and the ordinary
-- lines it counts how many were in the schedule that day, how many were added and how many ended.
--
-- A part's first recorded date has no "added" count (everything in it is new to the record, not to the
-- schedule), and every count is blank before that date, when the part was not yet recorded.
{% set parts = {'headings': 'headings_history', 'ordinary_lines': 'ordinary_lines_history'} %}
with periods as (
    {% for part, snapshot in parts.items() %}
    select '{{ part }}' as part, htsno as item, cast(valid_from as date) as valid_from,
           cast(valid_to as date) as valid_to
    from {{ ref(snapshot) }}
    union all
    {% endfor %}
    select 'wits_rates' as part, rate_key as item, cast(valid_from as date) as valid_from,
           cast(valid_to as date) as valid_to
    from {{ ref('wits_rates_history') }}
),

dates as (
    select valid_from as refreshed_on from periods
    union
    select valid_to from periods where valid_to is not null
),

items as (
    -- An item ends where its last period ends; one with an open period has not ended.
    select part, item, min(valid_from) as first_seen,
           case when count(*) = count(valid_to) then max(valid_to) end as ended_on
    from periods
    group by part, item
),

firsts as (
    select part, min(valid_from) as first_date from periods group by part
)

select
    d.refreshed_on,
    d.refreshed_on = (select min(refreshed_on) from dates) as is_first_record
    {%- for part in parts %},
    case when d.refreshed_on >= f_{{ part }}.first_date then (
        select count(*) from periods as p
        where p.part = '{{ part }}' and p.valid_from <= d.refreshed_on
          and (p.valid_to is null or p.valid_to > d.refreshed_on)) end as {{ part }}_in_schedule,
    case when d.refreshed_on > f_{{ part }}.first_date then (
        select count(*) from items as i
        where i.part = '{{ part }}' and i.first_seen = d.refreshed_on) end as {{ part }}_added,
    case when d.refreshed_on > f_{{ part }}.first_date then (
        select count(*) from items as i
        where i.part = '{{ part }}' and i.ended_on = d.refreshed_on) end as {{ part }}_ended
    {%- endfor %}
from dates as d
{%- for part in parts %}
left join firsts as f_{{ part }} on f_{{ part }}.part = '{{ part }}'
{%- endfor %}
order by d.refreshed_on
