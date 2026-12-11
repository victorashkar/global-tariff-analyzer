{#- The column never exceeds another column of the same row (covered dollars never above the group's
    imports). A cent of rounding is allowed. Missing values pass. -#}
{% test not_above(model, column_name, ceiling) %}

select {{ column_name }} as value, {{ ceiling }} as ceiling
from {{ model }}
where {{ column_name }} > {{ ceiling }} + 0.01

{% endtest %}
