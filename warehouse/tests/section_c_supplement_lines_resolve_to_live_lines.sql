-- Every US line the seed section_c_supplement gives the three items Section C leaves out (the lines HTSUS General
-- Note 11 prints for 8483.50.aa, 8529.90.cc and 8702.90.bb) is a line of today's stored schedule, or is renumbered in
-- the row's own renumbered column to one that is. Rows returned fail. Only a whole schedule is judged, as in
-- section_c_lines_resolve_to_live_lines. split_part is written alike in DuckDB and Snowflake; no row has more than
-- three lines or two renumberings.
with whole as (
    select count(distinct substr(code, 1, 2)) >= 96 as judged
    from {{ ref('stg_tariff_lines') }}
),

lines_of_today as (
    select distinct substr(code, 1, 8) as line
    from {{ ref('stg_tariff_lines') }}
),

printed as (
    {% for n in range(1, 5) %}
    select item, split_part(us_lines, ' ', {{ n }}) as line from {{ ref('section_c_supplement') }}
    {% if not loop.last %}union all{% endif %}
    {% endfor %}
),

pairs as (
    {% for n in range(1, 3) %}
    select item, split_part(renumbered, ' | ', {{ n }}) as pair from {{ ref('section_c_supplement') }}
    {% if not loop.last %}union all{% endif %}
    {% endfor %}
),

renumbered as (
    select item, split_part(pair, ' > ', 1) as old_line, split_part(pair, ' > ', 2) as new_line
    from pairs
    where pair != ''
),

ends as (
    select p.item, p.line, coalesce(r.new_line, p.line) as today_line
    from printed as p
    left join renumbered as r on r.item = p.item and r.old_line = p.line
    where p.line != ''
)

select e.item, e.line, e.today_line
from ends as e, whole as w
where w.judged and replace(e.today_line, '.', '') not in (select line from lines_of_today)
