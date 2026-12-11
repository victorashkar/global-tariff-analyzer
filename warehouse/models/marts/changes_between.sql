-- What differs between the recorded state on start_date and the recorded state on end_date.
--
--   dbt build --vars '{start_date: 2026-12-01, end_date: 2026-12-09}'
--
-- The state on a date is the period of each heading or line that covers it (valid_from on or before the
-- date, valid_to after it or open). Changes made and undone between the two dates do not show. A dataset
-- whose history starts after start_date has no earlier state to compare, so it is left out rather than
-- listed as entirely new. tariffatlas/history.py gives the same list from data/history/ without dbt.
with bounds as (
    select
        coalesce(
            cast(nullif('{{ var("start_date") }}', '') as timestamp),
            least((select min(valid_from) from {{ ref('headings_history') }}),
                  (select min(valid_from) from {{ ref('ordinary_lines_history') }}))
        ) as start_at,
        coalesce(
            cast(nullif('{{ var("end_date") }}', '') as timestamp),
            greatest((select max(valid_from) from {{ ref('headings_history') }}),
                     (select max(valid_from) from {{ ref('ordinary_lines_history') }}))
        ) as end_at
),

{% for name, table in [('h', 'headings_history'), ('o', 'ordinary_lines_history')] %}
{{ name }}_compared as (
    select (select min(valid_from) from {{ ref(table) }}) <= b.start_at as compared from bounds as b
),
{{ name }}_start as (
    select t.* from {{ ref(table) }} as t, bounds as b, {{ name }}_compared as c
    where c.compared and t.valid_from <= b.start_at and (t.valid_to is null or t.valid_to > b.start_at)
),
{{ name }}_end as (
    select t.* from {{ ref(table) }} as t, bounds as b, {{ name }}_compared as c
    where c.compared and t.valid_from <= b.end_at and (t.valid_to is null or t.valid_to > b.end_at)
),
{% endfor %}

heading_changes as (
    select 'chapter 99' as part, e.htsno, 'added' as change, 'rate' as field,
           '' as before_value, e.rate_text as after_value, null as before_points, e.points as after_points,
           e.status, e.status_basis, e.countries, e.valid_from as effective_on, e.documents, e.description
    from h_end as e left join h_start as s using (htsno)
    where s.htsno is null

    union all
    select 'chapter 99', s.htsno, 'ended', 'rate',
           s.rate_text, '', s.points, null,
           s.status, s.status_basis, s.countries, s.valid_to, s.documents, s.description
    from h_start as s left join h_end as e using (htsno)
    where e.htsno is null

    union all
    select 'chapter 99', e.htsno, 're-rated', 'rate',
           s.rate_text, e.rate_text, s.points, e.points,
           e.status, e.status_basis, e.countries, e.valid_from, e.documents, e.description
    from h_start as s join h_end as e using (htsno)
    where s.rate_text is distinct from e.rate_text
       or s.rate_kind is distinct from e.rate_kind
       or s.points is distinct from e.points

    union all
    select 'chapter 99', e.htsno, 'new status', 'status',
           s.status, e.status, s.points, e.points,
           e.status, e.status_basis, e.countries, e.valid_from, e.documents, e.description
    from h_start as s join h_end as e using (htsno)
    where s.status is distinct from e.status

    union all
    select 'chapter 99', e.htsno, 'new countries', 'countries',
           s.countries, e.countries, s.points, e.points,
           e.status, e.status_basis, e.countries, e.valid_from, e.documents, e.description
    from h_start as s join h_end as e using (htsno)
    where s.countries is distinct from e.countries
),

line_fields as (
    {% for field, column in [('general', 'general'), ('special', 'special'), ('column 2', 'column_2')] %}
    select s.htsno, '{{ field }}' as field, s.{{ column }} as before_value, e.{{ column }} as after_value,
           e.valid_from as effective_on, e.description
    from o_start as s
    join o_end as e using (htsno)
    where s.{{ column }} is distinct from e.{{ column }}
    {% if not loop.last %}union all{% endif %}
    {% endfor %}
),

line_changes as (
    select 'ordinary' as part, e.htsno, 'added' as change, 'general' as field,
           '' as before_value, e.general as after_value, e.valid_from as effective_on, e.description
    from o_end as e left join o_start as s using (htsno)
    where s.htsno is null

    union all
    select 'ordinary', s.htsno, 'ended', 'general', s.general, '', s.valid_to, s.description
    from o_start as s left join o_end as e using (htsno)
    where e.htsno is null

    union all
    select 'ordinary', htsno, 'rate text changed', field, before_value, after_value, effective_on, description
    from line_fields
)

select
    cast(b.start_at as date) as start_date,
    cast(b.end_at as date) as end_date,
    c.part, c.htsno, c.change, c.field, c.before_value, c.after_value,
    cast(c.before_points as double) as before_points, cast(c.after_points as double) as after_points,
    c.status, c.status_basis, c.countries, cast(c.effective_on as date) as effective_on, c.documents, c.description
from (
    select * from heading_changes
    union all
    select part, htsno, change, field, before_value, after_value, null, null, '', '', '', effective_on, '', description
    from line_changes
) as c
cross join bounds as b
order by c.part, c.htsno, c.change, c.field
