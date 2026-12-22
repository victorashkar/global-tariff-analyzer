{#- Whether a group's bound and applied averages can be compared, from its binding coverage (percent of lines
    bound), its MFN simple average and its bound simple average of the same year. Used by the mart
    binding_overhang and by the Tableau fact tableau_rates, so the two judge a group alike:
      unbound          no line is bound.
      partly bound     more than 1 line in 100 is unbound: those lines have no ceiling, and the bound average
                       covers the bound lines only while the applied one covers every line.
      no applied rate  no MFN average for the bound year.
      not comparable   fully bound, but the bound average is below the applied one (most likely duties stated
                       or bound per unit), so the gap is not a negative room.
      fully bound      the overhang is bound_simple - mfn_simple. -#}
{% macro binding_of(bound_lines_share, mfn_simple, bound_simple, fully_bound=99.0) -%}
    case
        when {{ bound_lines_share }} is null or {{ bound_lines_share }} = 0 then 'unbound'
        when {{ bound_lines_share }} < {{ fully_bound }} then 'partly bound'
        when {{ mfn_simple }} is null then 'no applied rate'
        when {{ bound_simple }} < {{ mfn_simple }} then 'not comparable'
        else 'fully bound'
    end
{%- endmacro %}


{#- The duty of a line bound per 100 kg, as a number in the Schedule's currency, or null for any other duty. Only
    Switzerland's Schedule is converted so far, printed "8.00 Fr./100 kg brut" (francs per 100 kg gross);
    tariffatlas/bound_unit_aves.UNIT_SCHEDULES holds the same pattern for the Python and the PySpark job. -#}
{% macro bound_duty_per_100kg(schedule, bound_text) -%}
    case when {{ schedule }} = 'CHE'
          and {{ regex_group(bound_text, '^([0-9]+([.][0-9]+)?) Fr[.]/100 kg brut$', 1) }} <> ''
         then cast({{ regex_group(bound_text, '^([0-9]+([.][0-9]+)?) Fr[.]/100 kg brut$', 1) }} as double) end
{%- endmacro %}
