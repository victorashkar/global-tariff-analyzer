{#- The entries of the passenger-vehicle and wood-product lists whose goods the country-wide headings leave out
    (heading 9903.05.90, US note 52(f)), as int_vehicles_wood_lines reads them: one row per heading and code prefix
    of stg_list_codes, while the heading is in force, with list_name 'vehicles' or 'wood'.

      vehicles  9903.94.01  US note 33(b), passenger vehicles and light trucks (8 digits, chapter 87)
      wood      9903.76.01  note 37(b), softwood timber and lumber (chapter 44)
                9903.76.02  note 37(d), upholstered wooden furniture (10 digits, chapter 94)
                9903.76.03  note 37(f), kitchen cabinets and vanities and their parts (10 digits, chapter 94) -#}
{% macro vehicles_wood_list_codes() -%}
    select
        c.heading,
        c.hts_prefix,
        case when c.heading = '9903.94.01' then 'vehicles' else 'wood' end as list_name
    from {{ ref('stg_list_codes') }} as c
    join {{ ref('stg_headings') }} as h on h.htsno = c.heading
    where c.heading in ('9903.94.01', '9903.76.01', '9903.76.02', '9903.76.03') and h.status = 'in force'
{%- endmacro %}


{#- The rule of int_vehicles_wood_lines for any relation of 10-digit lines: each row of `lines` (keyed on the
    columns `keys`, one of them hts10) with vehicles_heading and wood_heading (the lowest heading of each list one of
    whose entries is a prefix of the line's number, null when none is) and on_vehicles and on_wood. One row per
    line at most, however many entries of a list are prefixes of it. -#}
{% macro mark_vehicles_wood(lines, keys) -%}
    with vw_lists as (
        {{ vehicles_wood_list_codes() }}
    ),

    vw_matched as (
        select
            {% for k in keys %}t.{{ k }}, {% endfor %}
            min(case when l.list_name = 'vehicles' then l.heading end) as vehicles_heading,
            min(case when l.list_name = 'wood' then l.heading end) as wood_heading
        from {{ lines }} as t
        join vw_lists as l on substr(t.hts10, 1, length(l.hts_prefix)) = l.hts_prefix
        group by {% for k in keys %}t.{{ k }}{% if not loop.last %}, {% endif %}{% endfor %}
    )

    select
        t.*,
        m.vehicles_heading,
        m.wood_heading,
        m.vehicles_heading is not null as on_vehicles,
        m.wood_heading is not null as on_wood
    from {{ lines }} as t
    left join vw_matched as m on {% for k in keys %}m.{{ k }} = t.{{ k }}{% if not loop.last %} and {% endif %}{% endfor %}
{%- endmacro %}


{#- The lines of `lines` (a relation with the columns partner and hts10) that note 52's unconditional lists take out
    of the partner's country-wide heading (9903.05.20 to 9903.05.84, the one naming the partner): an entry lifting
    that heading is the first 2, 4, 6 or 8 digits of the line's number, or the whole 10-digit number (the entries of
    note 52(b) that name one statistical line). One row (partner, hts10) per listed line. int_usmca_hts10_lines marks
    on_note52 by it and int_usmca_note52_split_lines finds the codes listed in part by it, so the claims read one rule;
    int_note52_line_shares, which the covered shares rest on, applies the same. -#}
{% macro note52_listed_lines(lines) -%}
    select distinct t.partner, t.hts10
    from {{ lines }} as t
    join (
        select p.partner, h.htsno as heading
        from (select distinct partner from {{ lines }}) as p
        join {{ ref('stg_headings') }} as h
          on h.htsno between '9903.05.20' and '9903.05.84' and {{ has_word('h.countries', 'p.partner') }}
    ) as ph on ph.partner = t.partner
    join {{ ref('stg_note52_lists') }} as l
      on l.digits <= 10 and substr(t.hts10, 1, l.digits) = l.hts_prefix and {{ has_word('l.lifts', 'ph.heading') }}
{%- endmacro %}
