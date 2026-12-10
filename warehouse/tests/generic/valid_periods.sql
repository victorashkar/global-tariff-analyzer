{#- Every period of one key starts before it ends, and no two periods of the same key overlap, so on any
    date a heading or a line has at most one recorded state. -#}
{% test valid_periods(model, key) %}

select {{ key }}, valid_from, valid_to, 'starts on or after its end' as problem
from {{ model }}
where valid_to is not null and valid_from >= valid_to

union all

select a.{{ key }}, a.valid_from, a.valid_to, 'overlaps another period' as problem
from {{ model }} as a
join {{ model }} as b
  on a.{{ key }} = b.{{ key }}
 and a.scd_id <> b.scd_id
 and a.valid_from < coalesce(b.valid_to, 'infinity'::timestamp)
 and b.valid_from < coalesce(a.valid_to, 'infinity'::timestamp)

{% endtest %}
