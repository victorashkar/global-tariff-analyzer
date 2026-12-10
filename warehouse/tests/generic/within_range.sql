{#- Every value of the column lies between low and high, both included. Missing values pass; not_null is a
    separate test. -#}
{% test within_range(model, column_name, low, high) %}

select {{ column_name }} as value
from {{ model }}
where {{ column_name }} < {{ low }} or {{ column_name }} > {{ high }}

{% endtest %}
