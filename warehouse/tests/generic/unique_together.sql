{#- No two rows share the values of all the columns given: one row per heading and code, for example. -#}
{% test unique_together(model, columns) %}

select {{ columns | join(', ') }}, count(*) as rows_with_these_values
from {{ model }}
group by {{ columns | join(', ') }}
having count(*) > 1

{% endtest %}
