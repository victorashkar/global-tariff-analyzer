{#- The windows of months the USMCA claimed share is read over (usmca_claimed_share_recent). Census publishes a
    month at a time, and the share claimed has moved a lot since 2025: pooling every month held gives the old
    months as much say as the latest. Each window gives every month a weight from how many months it lies before
    the latest month held (0 for the latest itself):

      'all months'        weight 1 for every month: the pooled share of usmca_claimed_share
      'latest 12 months'  weight 1 for the latest 12 months, 0 before them: one full year, so every calendar
                          month counts once and a season cannot tilt the share
      'weighted'          weight 0.5 ^ (months before the latest / 6), a half-life of 6 months (half_life()): the
                          latest month 1, three months back 0.71, six months back 0.5, a year back 0.25

    The share of a window is sum(weight x claimed dollars) / sum(weight x imports), a weighted average of the
    monthly shares (each month weighing its weight times its imports), so it always lies between the lowest and
    the highest monthly share it takes in (tests/usmca_recent_share_within_its_months.sql).

    Dates are written differently in DuckDB and Snowflake, so the two pieces of date arithmetic dispatch on the
    adapter like macros/portable.sql. -#}


{#- The first day of a month from its year and month numbers. -#}
{% macro month_start(year, month) -%}
    {{ return(adapter.dispatch('month_start', 'tariff_history')(year, month)) }}
{%- endmacro %}
{% macro duckdb__month_start(year, month) -%}make_date({{ year }}, {{ month }}, 1){%- endmacro %}
{% macro snowflake__month_start(year, month) -%}date_from_parts({{ year }}, {{ month }}, 1){%- endmacro %}


{#- Whole months from one first-of-month to a later one (2025-12-01 to 2026-10-01 is 10). -#}
{% macro months_apart(earlier, later) -%}
    {{ return(adapter.dispatch('months_apart', 'tariff_history')(earlier, later)) }}
{%- endmacro %}
{% macro duckdb__months_apart(earlier, later) -%}date_diff('month', {{ earlier }}, {{ later }}){%- endmacro %}
{% macro snowflake__months_apart(earlier, later) -%}datediff(month, {{ earlier }}, {{ later }}){%- endmacro %}


{#- The half-life of the weighted window, in months. -#}
{% macro half_life() -%}6{%- endmacro %}


{#- The windows, in the order they are shown. -#}
{% macro month_windows() -%}
    {{ return(['all months', 'latest 12 months', 'weighted']) }}
{%- endmacro %}


{#- How each window weighs a month, in words, for the mart's column weighting. -#}
{% macro month_window_rule(window) -%}
    {%- if window == 'all months' -%}
        every month held, each with weight 1
    {%- elif window == 'latest 12 months' -%}
        the latest 12 months held, each with weight 1
    {%- else -%}
        every month held, weighted 0.5 ^ (months before the latest / {{ half_life() }}): half-life {{ half_life() }} months
    {%- endif -%}
{%- endmacro %}


{#- The weight of a month in a window, from the months it lies before the latest (an integer column or
    expression). Plain SQL both engines read alike; the dates it rests on come from months_apart. -#}
{% macro month_window_weight(window, months_back) -%}
    {%- if window == 'all months' -%}
        1.0
    {%- elif window == 'latest 12 months' -%}
        case when {{ months_back }} < 12 then 1.0 else 0.0 end
    {%- else -%}
        power(0.5, {{ months_back }} / {{ half_life() }}.0)
    {%- endif -%}
{%- endmacro %}


{#- The chapters the monthly Census files hold by 10-digit number (the var usmca_line_chapters), as a SQL list of
    two-digit text: ('40', '44', ...). A month that has its 10-digit file is read by line in these chapters and by
    code elsewhere (int_usmca_claims_parts), and its lines are held to its 6-digit file in them
    (usmca_claims_hts10_add_up_to_hs6). -#}
{% macro line_chapters() -%}
    ({% for c in var('usmca_line_chapters') %}'{{ c }}'{% if not loop.last %}, {% endif %}{% endfor %})
{%- endmacro %}
