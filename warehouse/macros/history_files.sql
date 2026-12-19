{#- The history lives in data/history/ as CSV, one file per snapshot, so that git keeps it as text.
    The DuckDB file is scratch: restore_history loads the CSV files into it before `dbt build`, and
    export_history writes the snapshots back afterwards.

    restore_history dispatches on the adapter. duckdb__restore_history reads the files where they are
    (read_csv); snowflake__restore_history (macros/snowflake_stage.sql) copies them from a Snowflake stage with
    COPY INTO first. Both then build the snapshot tables with history_select below, so the two give the same
    columns and types. -#}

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
                        'bound_mfn_simple': 'double'}},
        'partner_measure_lines_history': {
            'file': 'partner_measure_lines.csv', 'key': 'line_key', 'dataset': 'partner_measures',
            'columns': ['line_key', 'member', 'code', 'valid_from', 'valid_to', 'status', 'act', 'annexes',
                        'enacted_rate', 'applies_from', 'reason', 'notices', 'notified_rate'],
            'numbers': {'enacted_rate': 'double', 'notified_rate': 'double'}}
    }) }}
{% endmacro %}


{#- The select that turns the text columns of one history file (read from `relation`) into its snapshot table:
    numbers cast, blanks kept as '', and the columns dbt's snapshots add (scd_id, updated_at, refreshed_on). -#}
{% macro history_select(spec, relation) -%}
    {%- set columns = [] -%}
    {%- for name in spec.columns if name not in ('valid_from', 'valid_to') -%}
        {%- if name in spec.numbers -%}
            {%- do columns.append('cast(nullif(' ~ name ~ ", '') as " ~ spec.numbers[name] ~ ') as ' ~ name) -%}
        {%- else -%}
            {%- do columns.append('coalesce(' ~ name ~ ", '') as " ~ name) -%}
        {%- endif -%}
    {%- endfor -%}
    {%- set key = "reporter || '/' || partner || '/' || product_group" if spec.key == 'rate_key' else spec.key -%}
    select
        {% if spec.key == 'rate_key' %}{{ key }} as rate_key,{% endif %}
        {{ columns | join(', ') }},
        cast(valid_from as timestamp) as refreshed_on,
        md5(({{ key }}) || '|' || cast(cast(valid_from as timestamp) as varchar)) as scd_id,
        cast(valid_from as timestamp) as updated_at,
        cast(valid_from as timestamp) as valid_from,
        cast(nullif(valid_to, '') as timestamp) as valid_to
    from {{ relation }}
{%- endmacro %}


{% macro restore_history() %}
    {{ return(adapter.dispatch('restore_history', 'tariff_history')()) }}
{% endmacro %}


{% macro duckdb__restore_history() %}
    {%- set dates = refresh_dates("read_json('" ~ var('data_dir') ~ "/manifest.json')") -%}
    {%- for table, spec in history_tables().items() -%}
        {%- set path = var('history_dir') ~ '/' ~ spec.file -%}
        {%- set present = run_query("select count(*) from glob('" ~ path ~ "')").columns[0].values()[0] -%}
        {%- if present == 0 -%}
            {{ log('no ' ~ path ~ ' yet: ' ~ table ~ ' starts on ' ~ dates[spec.dataset], info=true) }}
        {%- else -%}
            {% call statement('restore_' ~ table) %}
                create or replace table {{ target.schema }}.{{ table }} as
                {{ history_select(spec, "read_csv('" ~ path ~ "', header = true, all_varchar = true)") }}
            {% endcall %}
            {{ rewind_history(table, dates[spec.dataset]) }}
            {{ log('restored ' ~ table ~ ' from ' ~ path, info=true) }}
        {%- endif -%}
    {%- endfor -%}
    {#- run-operation does not commit by itself; without this the tables vanish when it ends. -#}
    {% do adapter.commit() %}
{% endmacro %}


{#- {dataset: 'YYYY-MM-DD'} of the refresh dates in the manifest (a relation or a table function). -#}
{% macro refresh_dates(manifest) %}
    {%- set dates = {} -%}
    {%- for row in run_query(refresh_dates_sql(manifest)) -%}
        {%- do dates.update({row[0] | lower: row[1].strftime('%Y-%m-%d')}) -%}
    {%- endfor -%}
    {{ return(dates) }}
{% endmacro %}


{#- A second run on the same refresh date replaces that date's record instead of adding a period that starts
    and ends on one day. A refresh date older than the history is refused. -#}
{% macro rewind_history(table, day) %}
    {%- set latest = run_query('select max(valid_from) from ' ~ target.schema ~ '.' ~ table).columns[0].values()[0] -%}
    {%- if latest is not none and latest.strftime('%Y-%m-%d') > day -%}
        {{ exceptions.raise_compiler_error(table ~ ' already records ' ~ latest.strftime('%Y-%m-%d')
           ~ ', later than the refresh date ' ~ day ~ ' in the manifest') }}
    {%- endif -%}
    {% call statement('rewind_' ~ table) %}
        delete from {{ target.schema }}.{{ table }} where valid_from = {{ timestamp_of(day) }}
    {% endcall %}
    {% call statement('reopen_' ~ table) %}
        update {{ target.schema }}.{{ table }} set valid_to = null where valid_to = {{ timestamp_of(day) }}
    {% endcall %}
{% endmacro %}


{% macro export_history() %}
    {{ return(adapter.dispatch('export_history', 'tariff_history')()) }}
{% endmacro %}


{#- On Snowflake the tables stay in the warehouse: the CSV files of data/history/ are what git keeps, and only the
    local DuckDB build writes them. -#}
{% macro snowflake__export_history() %}
    {{ log('export_history writes data/history/ from the local DuckDB build only; on Snowflake the snapshot '
           ~ 'and mart tables stay in ' ~ target.database ~ '.' ~ target.schema, info=true) }}
{% endmacro %}


{% macro duckdb__export_history() %}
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
    {{ export_dated_mart('scenario_list_coverage', 'heading, partner, product_group',
                         {'as_of': 'date', 'points': 'double', 'year': 'integer', 'imports_usd': 'double',
                          'covered_usd': 'double', 'covered_share': 'double', 'codes_named': 'bigint'},
                         {'rate_heading': 'heading', 'list_rate_kind': 'rate_kind', 'list_points': 'points',
                          'rate_key': "heading || '/' || heading"}) }}
    {{ export_dated_mart('list_pair_overlap', 'heading_a, heading_b, partner, product_group',
                         {'as_of': 'date', 'points_a': 'double', 'points_b': 'double', 'year': 'integer',
                          'imports_usd': 'double', 'list_a_usd': 'double', 'list_b_usd': 'double',
                          'a_only_usd': 'double', 'b_only_usd': 'double', 'both_usd': 'double',
                          'union_usd': 'double', 'a_only_share': 'double', 'b_only_share': 'double',
                          'both_share': 'double', 'codes_on_both': 'bigint', 'on_both_points': 'double',
                          'cap_points': 'double', 'after_cap_points': 'double'},
                         {'rate_heading_a': 'heading_a', 'rate_heading_b': 'heading_b'}) }}
    {{ export_dated_mart('list_triple_overlap', 'heading_a, heading_b, heading_c, partner, product_group',
                         {'as_of': 'date', 'points_a': 'double', 'points_b': 'double', 'points_c': 'double',
                          'year': 'integer', 'imports_usd': 'double', 'list_a_usd': 'double', 'list_b_usd': 'double',
                          'list_c_usd': 'double', 'a_only_usd': 'double', 'b_only_usd': 'double',
                          'c_only_usd': 'double', 'ab_only_usd': 'double', 'ac_only_usd': 'double',
                          'bc_only_usd': 'double', 'abc_usd': 'double', 'union_usd': 'double',
                          'a_only_share': 'double', 'b_only_share': 'double', 'c_only_share': 'double',
                          'ab_only_share': 'double', 'ac_only_share': 'double', 'bc_only_share': 'double',
                          'abc_share': 'double', 'codes_on_all_three': 'bigint', 'on_all_three_points': 'double',
                          'cap_points': 'double'}) }}
    {{ export_dated_mart('list_set_overlap', 'list_set, partner, product_group, mask',
                         {'as_of': 'date', 'lists': 'integer', 'year': 'integer', 'mask': 'integer',
                          'part_lists': 'integer', 'imports_usd': 'double', 'union_usd': 'double',
                          'part_usd': 'double', 'part_share': 'double', 'codes': 'bigint', 'part_points': 'double'}) }}
    {{ export_dated_mart('list_set_rates', 'list_set, partner, mask, heading',
                         {'as_of': 'date', 'mask': 'integer', 'charged': 'boolean', 'in_one_of': 'boolean',
                          'points': 'double'}) }}
    {{ export_dated_mart('usmca_claimed_share', 'partner, scope, product_group',
                         {'as_of': 'date', 'imports_usd': 'double', 'claimed_usd': 'double',
                          'claimed_dutiable_usd': 'double', 'program_free_usd': 'double', 'dutiable_usd': 'double',
                          'claimed_share': 'double', 'program_free_share': 'double', 'codes_claimed': 'bigint',
                          'codes': 'bigint'}) }}
    {{ export_dated_mart('usmca_claimed_share_recent', 'partner, scope, product_group, window_name',
                         {'as_of': 'date', 'months_taken': 'bigint', 'imports_usd': 'double', 'claimed_usd': 'double',
                          'claimed_dutiable_usd': 'double', 'program_free_usd': 'double', 'dutiable_usd': 'double',
                          'claimed_share': 'double', 'program_free_share': 'double', 'min_month_share': 'double',
                          'max_month_share': 'double', 'latest_month_share': 'double'}) }}
    {{ export_dated_mart('vehicles_wood_off_lists', 'partner, product_group',
                         {'as_of': 'date', 'year': 'integer', 'census_year': 'integer', 'imports_usd': 'double',
                          'split_usd': 'double', 'unsplit_usd': 'double', 'vehicles_usd': 'double',
                          'wood_usd': 'double', 'off_lists_usd': 'double', 'off_lists_share': 'double',
                          'census_usd': 'double', 'census_vehicles_usd': 'double', 'census_wood_usd': 'double',
                          'census_off_lists_usd': 'double', 'codes_on_lists': 'bigint'}) }}
    {{ export_dated_mart('partner_measures_on_us', 'partner, symbol, product_group',
                         {'as_of': 'date', 'circulated': 'date', 'year': 'integer', 'exports_usd': 'double',
                          'listed_usd': 'double', 'covered_share': 'double', 'codes_listed': 'bigint',
                          'notice_rate': 'double', 'extra_duty_usd': 'double', 'extra_points': 'double',
                          'listed_rate': 'double'},
                         {'basis': "'6-digit upper bound'", 'codes_on_lines': '0',
                          'listed_usd_upper': 'listed_usd', 'covered_share_upper': 'covered_share',
                          'extra_points_upper': 'extra_points'}) }}
    {{ export_dated_mart('bound_rates_by_group', 'place, product_group',
                         {'as_of': 'date', 'year': 'integer', 'lines': 'bigint', 'ad_valorem_lines': 'bigint',
                          'non_ad_valorem_lines': 'bigint', 'unbound_lines': 'bigint', 'bound_simple': 'double',
                          'exports_usd': 'double', 'matched_usd': 'double', 'weighted_usd': 'double',
                          'unbound_usd': 'double', 'non_ad_valorem_usd': 'double', 'bound_weighted': 'double',
                          'mfn_year': 'integer', 'mfn_simple': 'double', 'mfn_weighted_us': 'double',
                          'us_imports_kusd': 'double', 'gap_simple': 'double', 'gap_weighted': 'double',
                          'overhang_simple': 'double', 'overhang_weighted': 'double'},
                         {'direct_usd': 'matched_usd', 'correlated_usd': '0', 'merged_usd': '0',
                          'unmatched_usd': 'round(exports_usd - matched_usd, 2)',
                          'direct_share': 'case when exports_usd > 0 then round(100 * matched_usd / exports_usd, 4) end',
                          'correlated_share': 'case when exports_usd > 0 then 0 end',
                          'unmatched_share': 'case when exports_usd > 0 then round(100 - 100 * matched_usd / exports_usd, 4) end',
                          'bound_weighted_direct': 'bound_weighted'}) }}
    {{ export_list_set_inputs() }}
{% endmacro %}


{#- What the Spark job tariffatlas/spark/list_sets.py reads, written to <data_dir>/list_sets/ by each local build: the
    split of int_list_units (units.csv: which heading names which unit of which 6-digit code, with the unit's
    weight), the pair rules of int_list_pair_rules (pair_rules.csv) and each partner's own rate on a list
    (partner_rates.csv, stg_partner_list_rates). The job splits the trade into the exclusive parts of every set from
    these, as list_set_overlap does, and the tests hold the two to the dollar. Sorted by a key, so that a rebuild
    gives the same files. scripts/warehouse.py makes the folder (DuckDB's COPY does not). -#}
{% macro export_list_set_inputs() %}
    {%- set folder = var('data_dir') ~ '/list_sets' -%}
    {%- set files = {
        'units': "select distinct heading, hs6, unit, weight from " ~ ref('int_list_units') ~ " order by heading, unit",
        'pair_rules': "select heading_a, heading_b, on_both, rate_kind_a, points_a, coalesce(countries_a, '') as countries_a, "
                      ~ "rate_kind_b, points_b, coalesce(countries_b, '') as countries_b from " ~ ref('int_list_pair_rules')
                      ~ " order by heading_a, heading_b",
        'partner_rates': "select heading, partner, rate_heading, rate_kind, points from " ~ ref('stg_partner_list_rates')
                         ~ " order by heading, partner"} -%}
    {%- for name, query in files.items() %}
    {% call statement('export_list_set_' ~ name) %}
        copy ({{ query }}) to '{{ folder }}/{{ name }}.csv' (format csv, header true)
    {% endcall %}
    {{ log('wrote ' ~ folder ~ '/' ~ name ~ '.csv', info=true) }}
    {%- endfor %}
{% endmacro %}


{#- The marts scenario_list_coverage, list_pair_overlap, list_triple_overlap, usmca_claimed_share, usmca_claimed_share_recent, vehicles_wood_off_lists, partner_measures_on_us and bound_rates_by_group are kept in data/history/ with the date of their inputs
    (as_of): the rows of earlier dates stay, the rows of the same date are replaced. types: the columns that are
    not text, as the CSV file is read back. fill: {column: expression} for a column added to the model since an
    earlier date was kept, so that the earlier rows say what that date's mart did (until December 2026 every
    partner was charged the list heading's own rate: rate_heading = heading; until 17 December 2026 the bound rates
    matched US exports to a Schedule's lines only under the codes it prints, so all of matched_usd was direct). -#}
{% macro export_dated_mart(model, order_by, types, fill={}) %}
    {%- set path = var('history_dir') ~ '/' ~ model ~ '.csv' -%}
    {%- set present = run_query("select count(*) from glob('" ~ path ~ "')").columns[0].values()[0] -%}
    {%- set typed = [] -%}
    {%- for name, type in types.items() -%}{%- do typed.append("'" ~ name ~ "': '" ~ type ~ "'") -%}{%- endfor -%}
    {% call statement('keep_' ~ model) %}
        create or replace temporary table kept_{{ model }} as
        select * from {{ target.schema }}.{{ model }}
        {%- if present %}
        union all by name
        select * from read_csv('{{ path }}', header = true, types = { {{- typed | join(', ') -}} }, all_varchar = false)
        where as_of not in (select as_of from {{ target.schema }}.{{ model }})
        {%- endif %}
    {% endcall %}
    {%- for column, expression in fill.items() %}
    {% call statement('fill_' ~ model ~ '_' ~ column) %}
        update kept_{{ model }} set {{ column }} = {{ expression }} where {{ column }} is null
    {% endcall %}
    {%- endfor %}
    {% call statement('export_' ~ model) %}
        copy (
            select * replace (strftime(as_of, '%Y-%m-%d') as as_of)
            from kept_{{ model }}
            order by as_of, {{ order_by }}
        ) to '{{ path }}' (format csv, header true)
    {% endcall %}
    {{ log('wrote ' ~ path, info=true) }}
{% endmacro %}
