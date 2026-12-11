{#- The history lives in data/history/ as CSV, one file per snapshot, so that git keeps it as text.
    The DuckDB file is scratch: restore_history loads the CSV files into it before `dbt build`, and
    export_history writes the snapshots back afterwards. -#}

{% macro history_tables() %}
    {{ return({
        'headings_history': {
            'file': 'headings.csv', 'key': 'htsno', 'dataset': 'headings',
            'columns': ['htsno', 'valid_from', 'valid_to', 'rate_text', 'rate_kind', 'points', 'countries',
                        'status', 'status_basis', 'program_id', 'program_name', 'documents', 'description'],
            'numbers': {'points': 'double'}},
        'ordinary_lines_history': {
            'file': 'ordinary_lines.csv', 'key': 'htsno', 'dataset': 'ordinary_lines',
            'columns': ['htsno', 'valid_from', 'valid_to', 'general', 'special', 'column_2', 'description'],
            'numbers': {}},
        'wits_rates_history': {
            'file': 'wits_rates.csv', 'key': 'rate_key', 'dataset': 'wits_rates',
            'columns': ['reporter', 'partner', 'product_group', 'valid_from', 'valid_to', 'year',
                        'ahs_simple', 'ahs_weighted', 'mfn_simple', 'mfn_weighted',
                        'mfn_duty_free_share', 'ahs_duty_free_share',
                        'bound_year', 'bound_simple', 'bound_lines_share', 'bound_mfn_simple'],
            'numbers': {'year': 'integer', 'ahs_simple': 'double', 'ahs_weighted': 'double',
                        'mfn_simple': 'double', 'mfn_weighted': 'double',
                        'mfn_duty_free_share': 'double', 'ahs_duty_free_share': 'double',
                        'bound_year': 'integer', 'bound_simple': 'double', 'bound_lines_share': 'double',
                        'bound_mfn_simple': 'double'}}
    }) }}
{% endmacro %}


{% macro restore_history() %}
    {%- set dates = {} -%}
    {%- set manifest = "read_json('" ~ var('data_dir') ~ "/manifest.json')" -%}
    {%- for row in run_query(refresh_dates_sql(manifest)) -%}
        {%- do dates.update({row[0]: row[1].strftime('%Y-%m-%d')}) -%}
    {%- endfor -%}
    {%- for table, spec in history_tables().items() -%}
        {%- set path = var('history_dir') ~ '/' ~ spec.file -%}
        {%- set present = run_query("select count(*) from glob('" ~ path ~ "')").columns[0].values()[0] -%}
        {%- if present == 0 -%}
            {{ log('no ' ~ path ~ ' yet: ' ~ table ~ ' starts on ' ~ dates[spec.dataset], info=true) }}
        {%- else -%}
            {%- set columns = [] -%}
            {%- for name in spec.columns if name not in ('valid_from', 'valid_to') -%}
                {%- if name in spec.numbers -%}
                    {%- do columns.append('cast(nullif(' ~ name ~ ", '') as " ~ spec.numbers[name] ~ ') as ' ~ name) -%}
                {%- else -%}
                    {%- do columns.append('coalesce(' ~ name ~ ", '') as " ~ name) -%}
                {%- endif -%}
            {%- endfor -%}
            {%- set key = "reporter || '/' || partner || '/' || product_group" if spec.key == 'rate_key' else spec.key -%}
            {% call statement('restore_' ~ table) %}
                create or replace table {{ target.schema }}.{{ table }} as
                select
                    {% if spec.key == 'rate_key' %}{{ key }} as rate_key,{% endif %}
                    {{ columns | join(', ') }},
                    cast(valid_from as timestamp) as refreshed_on,
                    md5(({{ key }}) || '|' || cast(cast(valid_from as timestamp) as varchar)) as scd_id,
                    cast(valid_from as timestamp) as updated_at,
                    cast(valid_from as timestamp) as valid_from,
                    cast(nullif(valid_to, '') as timestamp) as valid_to
                from read_csv('{{ path }}', header = true, all_varchar = true)
            {% endcall %}
            {#- A second run on the same refresh date replaces that date's record instead of adding a period
                that starts and ends on one day. A refresh date older than the history is refused. -#}
            {%- set latest = run_query('select max(valid_from) from ' ~ target.schema ~ '.' ~ table).columns[0].values()[0] -%}
            {%- set day = dates[spec.dataset] -%}
            {%- if latest is not none and latest.strftime('%Y-%m-%d') > day -%}
                {{ exceptions.raise_compiler_error(table ~ ' already records ' ~ latest.strftime('%Y-%m-%d')
                   ~ ', later than the refresh date ' ~ day ~ ' in the manifest') }}
            {%- endif -%}
            {% call statement('rewind_' ~ table) %}
                delete from {{ target.schema }}.{{ table }} where valid_from = timestamp '{{ day }}';
                update {{ target.schema }}.{{ table }} set valid_to = null where valid_to = timestamp '{{ day }}';
            {% endcall %}
            {{ log('restored ' ~ table ~ ' from ' ~ path, info=true) }}
        {%- endif -%}
    {%- endfor -%}
    {#- run-operation does not commit by itself; without this the tables vanish when it ends. -#}
    {% do adapter.commit() %}
{% endmacro %}


{% macro export_history() %}
    {%- for table, spec in history_tables().items() -%}
        {%- set path = var('history_dir') ~ '/' ~ spec.file -%}
        {%- set columns = [] -%}
        {%- for name in spec.columns -%}
            {%- if name in ('valid_from', 'valid_to') -%}
                {%- do columns.append("strftime(" ~ name ~ ", '%Y-%m-%d') as " ~ name) -%}
            {%- else -%}
                {%- do columns.append(name) -%}
            {%- endif -%}
        {%- endfor -%}
        {% call statement('export_' ~ table) %}
            copy (
                select {{ columns | join(', ') }}
                from {{ target.schema }}.{{ table }}
                order by {{ spec.key }}, valid_from
            ) to '{{ path }}' (format csv, header true)
        {% endcall %}
        {{ log('wrote ' ~ path, info=true) }}
    {%- endfor -%}
    {{ export_list_coverage() }}
{% endmacro %}


{#- The mart scenario_list_coverage is kept in data/history/ with the date of its inputs (as_of): the rows of
    earlier dates stay, the rows of the same date are replaced. -#}
{% macro export_list_coverage() %}
    {%- set path = var('history_dir') ~ '/scenario_list_coverage.csv' -%}
    {%- set present = run_query("select count(*) from glob('" ~ path ~ "')").columns[0].values()[0] -%}
    {% call statement('keep_list_coverage') %}
        create or replace temporary table kept_list_coverage as
        select * from {{ target.schema }}.scenario_list_coverage
        {%- if present %}
        union all by name
        select * from read_csv('{{ path }}', header = true, types = {'as_of': 'date', 'points': 'double',
                    'year': 'integer', 'imports_usd': 'double', 'covered_usd': 'double', 'covered_share': 'double',
                    'codes_named': 'bigint'}, all_varchar = false)
        where as_of not in (select as_of from {{ target.schema }}.scenario_list_coverage)
        {%- endif %}
    {% endcall %}
    {% call statement('export_list_coverage') %}
        copy (
            select * replace (strftime(as_of, '%Y-%m-%d') as as_of)
            from kept_list_coverage
            order by as_of, heading, partner, product_group
        ) to '{{ path }}' (format csv, header true)
    {% endcall %}
    {{ log('wrote ' ~ path, info=true) }}
{% endmacro %}
