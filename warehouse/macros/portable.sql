{#- SQL that DuckDB and Snowflake write differently. Each macro dispatches on the target's adapter
    (adapter.dispatch): the duckdb__ version is what the local build has always run, the snowflake__ version is
    the same thing in Snowflake's dialect. Models call only these, so that `dbt compile --target snowflake` gives
    SQL with no DuckDB-only function (tests/test_snowflake_target.py checks every compiled model).

    The Snowflake versions are written from Snowflake's documentation and compiled in CI; they have never run
    against a Snowflake account. -#}


{#- A field of a JSON object read from a stored file: a STRUCT column in DuckDB (read_json), a VARIANT column in
    Snowflake (COPY INTO from JSON). Cast it to the type wanted where it is used. -#}
{% macro json_field(column, field) -%}
    {{ return(adapter.dispatch('json_field', 'tariff_history')(column, field)) }}
{%- endmacro %}
{% macro duckdb__json_field(column, field) -%}{{ column }}.{{ field }}{%- endmacro %}
{% macro snowflake__json_field(column, field) -%}{{ column }}:"{{ field }}"{%- endmacro %}


{#- One row per element of a JSON array column, the element named `alias`, with the other columns of the
    relation kept beside it as `<relation alias>.<column>`. -#}
{% macro explode(relation, relation_alias, column, alias) -%}
    {{ return(adapter.dispatch('explode', 'tariff_history')(relation, relation_alias, column, alias)) }}
{%- endmacro %}
{% macro duckdb__explode(relation, relation_alias, column, alias) -%}
    {{ relation }} as {{ relation_alias }}, unnest({{ relation_alias }}.{{ column }}) as _exploded({{ alias }})
{%- endmacro %}
{% macro snowflake__explode(relation, relation_alias, column, alias) -%}
    {{ relation }} as {{ relation_alias }},
    lateral flatten(input => {{ relation_alias }}.{{ column }}) as _exploded_{{ alias }}
{%- endmacro %}
{#- The element itself, after explode(). -#}
{% macro exploded(alias) -%}
    {{ return(adapter.dispatch('exploded', 'tariff_history')(alias)) }}
{%- endmacro %}
{% macro duckdb__exploded(alias) -%}{{ alias }}{%- endmacro %}
{% macro snowflake__exploded(alias) -%}_exploded_{{ alias }}.value{%- endmacro %}


{#- The n-th element (counted from 1) of an array. DuckDB counts from 1, Snowflake from 0. -#}
{% macro array_item(array, n) -%}
    {{ return(adapter.dispatch('array_item', 'tariff_history')(array, n)) }}
{%- endmacro %}
{% macro duckdb__array_item(array, n) -%}{{ array }}[{{ n }}]{%- endmacro %}
{% macro snowflake__array_item(array, n) -%}{{ array }}[{{ n - 1 }}]{%- endmacro %}


{#- The elements of an array of words, sorted and joined by single spaces ('' for an empty array). -#}
{% macro sorted_words(array) -%}
    {{ return(adapter.dispatch('sorted_words', 'tariff_history')(array)) }}
{%- endmacro %}
{% macro duckdb__sorted_words(array) -%}array_to_string(list_sort({{ array }}), ' '){%- endmacro %}
{% macro snowflake__sorted_words(array) -%}array_to_string(array_sort({{ array }}::array), ' '){%- endmacro %}


{#- Whether a word is one of the space-separated words of a text ('CHN HKG' holds 'CHN'). -#}
{% macro has_word(words, word) -%}
    {{ return(adapter.dispatch('has_word', 'tariff_history')(words, word)) }}
{%- endmacro %}
{% macro duckdb__has_word(words, word) -%}list_contains(string_split({{ words }}, ' '), {{ word }}){%- endmacro %}
{% macro snowflake__has_word(words, word) -%}array_contains({{ word }}::variant, split({{ words }}, ' ')){%- endmacro %}


{#- The distinct values of a text column in a group, sorted and joined by a separator. -#}
{% macro sorted_distinct_agg(column, separator) -%}
    {{ return(adapter.dispatch('sorted_distinct_agg', 'tariff_history')(column, separator)) }}
{%- endmacro %}
{% macro duckdb__sorted_distinct_agg(column, separator) -%}
    string_agg(distinct {{ column }}, '{{ separator }}' order by {{ column }})
{%- endmacro %}
{% macro snowflake__sorted_distinct_agg(column, separator) -%}
    listagg(distinct {{ column }}, '{{ separator }}') within group (order by {{ column }})
{%- endmacro %}


{#- A sum taken in a fixed order, so that floating point gives the same cents on every run (CI rebuilds the
    committed CSV and fails on any difference). Snowflake's SUM takes no ORDER BY; there the order is the
    engine's, which can move the last cent of a large sum. -#}
{% macro ordered_sum(expression, order_by) -%}
    {{ return(adapter.dispatch('ordered_sum', 'tariff_history')(expression, order_by)) }}
{%- endmacro %}
{% macro duckdb__ordered_sum(expression, order_by) -%}sum({{ expression }} order by {{ order_by }}){%- endmacro %}
{% macro snowflake__ordered_sum(expression, order_by) -%}sum({{ expression }}){%- endmacro %}


{#- The first match of a regular expression's capture group, '' when the text does not match. flags: 'i' for a
    match that ignores case. Snowflake reads a backslash in a quoted string as an escape, so the pattern goes
    in a $$ string there. -#}
{% macro regex_group(text, pattern, group, flags='') -%}
    {{ return(adapter.dispatch('regex_group', 'tariff_history')(text, pattern, group, flags)) }}
{%- endmacro %}
{% macro duckdb__regex_group(text, pattern, group, flags='') -%}
    regexp_extract({{ text }}, '{{ pattern }}', {{ group }}{% if flags %}, '{{ flags }}'{% endif %})
{%- endmacro %}
{% macro snowflake__regex_group(text, pattern, group, flags='') -%}
    coalesce(regexp_substr({{ text }}, $${{ pattern }}$$, 1, 1, 'e{{ flags }}', {{ group }}), '')
{%- endmacro %}


{#- A date written out in words, 'March 2, 2026'. -#}
{% macro date_in_words(text) -%}
    {{ return(adapter.dispatch('date_in_words', 'tariff_history')(text)) }}
{%- endmacro %}
{% macro duckdb__date_in_words(text) -%}cast(strptime({{ text }}, '%B %d, %Y') as date){%- endmacro %}
{% macro snowflake__date_in_words(text) -%}to_date({{ text }}, 'MMMM DD, YYYY'){%- endmacro %}


{#- A timestamp constant from a date 'YYYY-MM-DD'. -#}
{% macro timestamp_of(day) -%}
    {{ return(adapter.dispatch('timestamp_of', 'tariff_history')(day)) }}
{%- endmacro %}
{% macro duckdb__timestamp_of(day) -%}timestamp '{{ day }}'{%- endmacro %}
{% macro snowflake__timestamp_of(day) -%}to_timestamp_ntz('{{ day }}'){%- endmacro %}


{#- A timestamp later than any date of the history: the end of a period that has not ended. -#}
{% macro far_future() -%}
    {{ return(adapter.dispatch('far_future', 'tariff_history')()) }}
{%- endmacro %}
{% macro duckdb__far_future() -%}'infinity'::timestamp{%- endmacro %}
{% macro snowflake__far_future() -%}to_timestamp_ntz('9999-12-31'){%- endmacro %}


{#- The day after and the day before a date, as a date. -#}
{% macro next_day(day) -%}
    {{ return(adapter.dispatch('next_day', 'tariff_history')(day)) }}
{%- endmacro %}
{% macro duckdb__next_day(day) -%}cast({{ day }} + interval 1 day as date){%- endmacro %}
{% macro snowflake__next_day(day) -%}dateadd(day, 1, {{ day }}){%- endmacro %}
{% macro day_before(day) -%}
    {{ return(adapter.dispatch('day_before', 'tariff_history')(day)) }}
{%- endmacro %}
{% macro duckdb__day_before(day) -%}cast({{ day }} - interval 1 day as date){%- endmacro %}
{% macro snowflake__day_before(day) -%}dateadd(day, -1, {{ day }}){%- endmacro %}


{#- One row per day from first_day to last_day (both dates, both kept), the day in a column named `alias`. -#}
{% macro day_series(first_day, last_day, alias) -%}
    {{ return(adapter.dispatch('day_series', 'tariff_history')(first_day, last_day, alias)) }}
{%- endmacro %}
{% macro duckdb__day_series(first_day, last_day, alias) -%}
    select cast(d as date) as {{ alias }}
    from generate_series(cast({{ first_day }} as timestamp), cast({{ last_day }} as timestamp), interval 1 day) as _days(d)
{%- endmacro %}
{#- GENERATOR needs a constant row count; ten thousand days is 27 years. ROW_NUMBER, not SEQ4 alone, because SEQ4
    may leave gaps. -#}
{% macro snowflake__day_series(first_day, last_day, alias) -%}
    select dateadd(day, row_number() over (order by seq4()) - 1, {{ first_day }}) as {{ alias }}
    from table(generator(rowcount => 10000))
    qualify {{ alias }} <= {{ last_day }}
{%- endmacro %}


{#- How an incremental model writes the months it takes in over the rows it already holds with the same unique key.
    DuckDB (dbt-duckdb) deletes those rows and inserts the new ones; Snowflake merges on the key, its default. Either
    way a month taken in again replaces its rows instead of adding them twice. -#}
{% macro month_strategy() -%}
    {{ return(adapter.dispatch('month_strategy', 'tariff_history')()) }}
{%- endmacro %}
{% macro duckdb__month_strategy() -%}{{ return('delete+insert') }}{%- endmacro %}
{% macro snowflake__month_strategy() -%}{{ return('merge') }}{%- endmacro %}
{% macro default__month_strategy() -%}{{ return('delete+insert') }}{%- endmacro %}


{#- is_incremental(), unless dbt was told not to look at the warehouse (--no-introspect, as CI compiles for Snowflake
    with dummy credentials): then it cannot ask whether the table exists, and the model compiles as a first build of
    every month. -#}
{% macro takes_new_months_only() %}
    {{ return(flags.INTROSPECT and is_incremental()) }}
{% endmacro %}


{#- A date written as the Federal Register writes it in words: 'August 1, 2024'. -#}
{% macro month_day_year(day) -%}
    {{ return(adapter.dispatch('month_day_year', 'tariff_history')(day)) }}
{%- endmacro %}
{% macro duckdb__month_day_year(day) -%}strftime({{ day }}, '%B %-d, %Y'){%- endmacro %}
{% macro snowflake__month_day_year(day) -%}
    to_char({{ day }}, 'MMMM') || ' ' || cast(day({{ day }}) as varchar) || ', ' || cast(year({{ day }}) as varchar)
{%- endmacro %}
