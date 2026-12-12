{#- Whether a heading's countries reach a partner: a heading that names none reaches every partner; one that names
    countries reaches those, and one that names "EU" (9903.08.24, drones of the European Union, Japan and others)
    reaches each member nation of the European Union as well. The members are the 27 of EU_MEMBERS in
    tariffatlas/countries.py, which the app's store.applies_to reads; tests/test_drone_cap.py holds the two together. -#}
{% macro eu_members() -%}
    'AUT', 'BEL', 'BGR', 'HRV', 'CYP', 'CZE', 'DNK', 'EST', 'FIN', 'FRA', 'DEU', 'GRC', 'HUN', 'IRL', 'ITA', 'LVA', 'LTU',
    'LUX', 'MLT', 'NLD', 'POL', 'PRT', 'ROU', 'SVK', 'SVN', 'ESP', 'SWE'
{%- endmacro %}

{% macro reaches(countries, partner) -%}
    (coalesce({{ countries }}, '') = ''
     or {{ has_word(countries, partner) }}
     or ({{ has_word(countries, "'EU'") }} and {{ partner }} in ({{ eu_members() }})))
{%- endmacro %}
