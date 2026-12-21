{#- Building the warehouse on Snowflake (target `snowflake` in profiles.yml). Written from Snowflake's
    documentation and compiled in CI with dummy credentials; never run against a Snowflake account.

    infra/ (Terraform) creates the database, the schemas raw, staging and marts, the internal stage
    raw.tariff_files, the file formats raw.tariff_csv and raw.tariff_json and the roles LOADER, TRANSFORMER and
    READER. DuckDB reads the stored files where they lie (the external_location of models/staging/sources.yml).
    Snowflake cannot read a laptop's disk, so the files go to the stage first, in the same folders as under data/:

        put file://data/manifest.json @raw.tariff_files/ auto_compress = false;
        put file://data/hts/*.json* @raw.tariff_files/hts/ auto_compress = false;
        ... (each file of snowflake_stored_files below, and data/history/*.csv to history/)

    Then, in order:

        SNOWFLAKE_ROLE=LOADER dbt run-operation load_stored_files --target snowflake   tables of schema raw
        SNOWFLAKE_ROLE=LOADER dbt run-operation load_census_months --target snowflake  new months only
        SNOWFLAKE_ROLE=LOADER dbt run-operation load_census_hts10 --target snowflake   a new year's 10-digit file
        SNOWFLAKE_ROLE=LOADER dbt run-operation load_census_months_hts10 --target snowflake  new months by 10-digit number
        SNOWFLAKE_ROLE=LOADER dbt run-operation load_census_months_hts10_all --target snowflake  the same, every chapter
        SNOWFLAKE_ROLE=LOADER dbt run-operation load_census_charges --target snowflake  a new year's charges by line
        SNOWFLAKE_ROLE=LOADER dbt run-operation load_census_quota_monthly --target snowflake  the quota's months, replaced
        SNOWFLAKE_ROLE=LOADER dbt run-operation load_census_quota_year --target snowflake  the quota's own year, replaced
        SNOWFLAKE_ROLE=LOADER dbt run-operation load_covered_share_codes --target snowflake  the Spark code shares, replaced
        SNOWFLAKE_ROLE=LOADER dbt run-operation load_usmca_claims_hts10_spark --target snowflake  the Spark claims by line, replaced
        SNOWFLAKE_ROLE=LOADER dbt run-operation load_bound_unit_aves_spark --target snowflake  the Spark AVEs per 100 kg, replaced
        SNOWFLAKE_ROLE=LOADER dbt run-operation load_comtrade_totals --target snowflake  Comtrade's totals, replaced
        SNOWFLAKE_ROLE=LOADER dbt run-operation load_wto_notice_lines --target snowflake  the WTO notices' lines, replaced
        SNOWFLAKE_ROLE=LOADER dbt run-operation load_eurostat_cn8 --target snowflake  Eurostat's CN lines, replaced
        SNOWFLAKE_ROLE=LOADER dbt run-operation load_census_exports --target snowflake  Census's export lines and totals, replaced
        dbt run-operation restore_history --target snowflake     the snapshot tables from history/*.csv
        dbt build --target snowflake                             (both as TRANSFORMER, the profile's default)

    The stage is the var snowflake_stage and the schema of the loaded files snowflake_raw_schema (dbt_project.yml). -#}


{#- Each stored file the sources read: its table in schema raw, its path in the stage, and its columns.
    JSON files are copied by column name (MATCH_BY_COLUMN_NAME), CSV files by position, so a CSV's columns are
    listed in the order of its header (tests/test_snowflake_target.py checks them against the files). -#}
{% macro snowflake_stored_files() %}
    {{ return([
        {'table': 'manifest', 'path': 'manifest.json', 'format': 'json',
         'columns': {'hts': 'variant', 'fedreg': 'variant', 'chapters': 'variant', 'wits': 'variant',
                     'wits_bound': 'variant', 'lists': 'variant', 'comtrade': 'variant', 'census': 'variant',
                     'census_hts10': 'variant', 'wto_notifications': 'variant', 'us_exports': 'variant',
                     'eurostat_cn8': 'variant', 'census_exports_sb8': 'variant', 'bound_lines': 'variant', 'hs_correlation': 'variant',
                     'bound_unit_aves': 'variant'}},
        {'table': 'chapter99', 'path': 'hts/chapter99.json', 'format': 'json',
         'columns': {'release': 'variant', 'headings': 'variant'}},
        {'table': 'programs', 'path': 'programs.json', 'format': 'json',
         'columns': {'id': 'varchar', 'name': 'varchar', 'status': 'varchar', 'ranges': 'variant',
                     'evidence': 'variant'}},
        {'table': 'chapters', 'path': 'hts/chapters.jsonl', 'format': 'json',
         'columns': {'htsno': 'varchar', 'indent': 'integer', 'description': 'varchar', 'units': 'variant',
                     'general': 'varchar', 'special': 'varchar', 'other': 'varchar'}},
        {'table': 'wits', 'path': 'wits/tariffs.csv', 'format': 'csv',
         'columns': ['reporter', 'partner', 'year', 'group', 'import_kusd', 'ahs_simple', 'ahs_weighted',
                     'mfn_simple', 'mfn_weighted', 'mfn_duty_free_share', 'ahs_duty_free_share']},
        {'table': 'wits_bound', 'path': 'wits/bound.csv', 'format': 'csv',
         'columns': ['reporter', 'product_group', 'year', 'bound_simple', 'bound_lines_share', 'mfn_simple']},
        {'table': 'lists', 'path': 'hts/lists.csv', 'format': 'csv',
         'columns': ['list_key', 'heading', 'note', 'subdivision', 'what', 'quote', 'condition', 'not_subject_to',
                     'exclusive_with', 'excludes', 'statement']},
        {'table': 'list_codes', 'path': 'hts/list_codes.csv', 'format': 'csv',
         'columns': ['list_key', 'heading', 'title', 'entry', 'hts_prefix']},
        {'table': 'quotas', 'path': 'hts/quotas.csv', 'format': 'csv',
         'columns': ['list_key', 'heading', 'note', 'subdivision', 'partner', 'unit', 'subheadings', 'first_year',
                     'first_year_limit', 'annual_from', 'annual_limit', 'quarter_limit', 'quote']},
        {'table': 'census_quota_lines', 'path': 'census/quota_lines_hts10.csv', 'format': 'csv',
         'columns': ['heading', 'partner', 'year', 'hts10', 'unit1', 'quantity1', 'unit2', 'quantity2',
                     'value_usd']},
        {'table': 'code_trade', 'path': 'comtrade/us_imports_hs6.csv', 'format': 'csv',
         'columns': ['partner', 'year', 'hs6', 'value_usd', 'net_wgt_kg', 'qty', 'qty_unit_code']},
        {'table': 'countries', 'path': 'countries.csv', 'format': 'csv',
         'columns': ['iso3', 'numeric', 'name', 'wits_code', 'wits_year']},
        {'table': 'note52_lists', 'path': 'hts/note52_lists.csv', 'format': 'csv',
         'columns': ['subdivision', 'heading', 'lifts', 'hts_prefix', 'entry', 'condition_text']},
        {'table': 'imf_imports', 'path': 'imf/us_imports.csv', 'format': 'csv',
         'columns': ['partner', 'year', 'imports_usd']},
        {'table': 'comtrade_chapter99', 'path': 'comtrade/chapter99.csv', 'format': 'csv',
         'columns': ['partner', 'partner_code', 'year', 'chapter99_usd', 'reason']},
        {'table': 'census_country_totals', 'path': 'census/country_totals.csv', 'format': 'csv',
         'columns': ['partner', 'year', 'general_customs_usd', 'general_charges_usd', 'general_cif_usd',
                     'consumption_customs_usd', 'consumption_charges_usd', 'consumption_cif_usd',
                     'chapter98_cif_usd', 'chapter99_cif_usd']},
        {'table': 'documents', 'path': 'federal_register/documents.jsonl', 'format': 'json',
         'columns': {'document_number': 'varchar', 'citation': 'varchar', 'title': 'varchar',
                     'publication_date': 'varchar', 'text': 'varchar', 'text_chars': 'integer'}},
        {'table': 'census_hs6', 'path': 'census/imports_hs6_ch44_87_94.csv', 'format': 'csv',
         'columns': ['partner', 'year', 'hs6', 'value_usd']},
        {'table': 'census_quota_year_hs6', 'path': 'census/quota_monthly_hs6_2026.csv', 'format': 'csv',
         'columns': ['heading', 'partner', 'year', 'month', 'hs6', 'value_usd']},
        {'table': 'wto_notices', 'path': 'wto/notices.csv', 'format': 'csv',
         'columns': ['symbol', 'member', 'circulated', 'status', 'status_quote', 'rate', 'form_quote',
                     'measure_quote', 'lines', 'url']},
        {'table': 'us_exports', 'path': 'wto/us_exports_hs6.csv', 'format': 'csv',
         'columns': ['partner', 'year', 'hs6', 'value_usd']},
        {'table': 'bound_lines', 'path': 'wto/bound_lines.csv', 'format': 'csv',
         'columns': ['schedule', 'part', 'line', 'hs6', 'description', 'bound_text', 'kind', 'bound_rate']},
        {'table': 'bound_places', 'path': 'wto/bound_places.csv', 'format': 'csv',
         'columns': ['schedule', 'place']},
        {'table': 'bound_editions', 'path': 'wto/bound_editions.csv', 'format': 'csv',
         'columns': ['schedule', 'hs_edition', 'quote', 'url']},
        {'table': 'hs6_codes', 'path': 'hs/hs6_codes.csv', 'format': 'csv',
         'columns': ['edition', 'hs6']},
        {'table': 'us_exports_bound', 'path': 'wto/us_exports_bound_hs6.csv', 'format': 'csv',
         'columns': ['partner', 'year', 'hs6', 'value_usd']},
        {'table': 'us_exports_bound_weights', 'path': 'wto/us_exports_bound_weights.csv', 'format': 'csv',
         'columns': ['partner', 'year', 'hs6', 'value_usd', 'net_wgt_kg', 'net_wgt_estimated']},
        {'table': 'bound_exchange_rates', 'path': 'wto/bound_exchange_rates.csv', 'format': 'csv',
         'columns': ['place', 'currency', 'year', 'national_per_usd', 'source']},
        {'table': 'bound_groups', 'path': 'wto/bound_groups.csv', 'format': 'csv',
         'columns': ['place', 'schedule', 'year', 'product_group', 'lines', 'ad_valorem_lines',
                     'non_ad_valorem_lines', 'unbound_lines', 'bound_simple', 'exports_usd', 'matched_usd',
                     'weighted_usd', 'unbound_usd', 'non_ad_valorem_usd', 'bound_weighted', 'direct_usd',
                     'correlated_usd', 'unmatched_usd', 'merged_usd', 'bound_weighted_direct']},
        {'table': 'document_parts', 'path': 'federal_register/document_parts.jsonl', 'format': 'json',
         'columns': {'document_number': 'varchar', 'title': 'varchar', 'part': 'varchar', 'heading': 'varchar',
                     'char_start': 'integer', 'char_end': 'integer', 'page_images': 'integer'}},
        {'table': 'fta_origin_texts', 'path': 'fta_origin/texts.jsonl', 'format': 'json',
         'columns': {'agreement': 'varchar', 'passage': 'varchar', 'url': 'varchar', 'text': 'varchar'}},
        {'table': 'fta_amendment_texts', 'path': 'fta_origin/amendments.jsonl', 'format': 'json',
         'columns': {'source': 'varchar', 'title': 'varchar', 'document_number': 'varchar', 'citation': 'varchar',
                     'page': 'varchar', 'url': 'varchar', 'text': 'varchar'}},
        {'table': 'wco_table_pages', 'path': 'hs/wco_table_ii.jsonl', 'format': 'json',
         'columns': {'table': 'varchar', 'from_edition': 'varchar', 'to_edition': 'varchar', 'page': 'integer',
                     'url': 'varchar', 'text': 'varchar'}}
    ]) }}
{% endmacro %}


{#- The monthly Census files are not in that list: they land in the table raw.census_monthly, which
    infra/snowflake.tf creates with typed columns and which only grows. One COPY INTO reads the folder
    census/usmca_monthly/ of the stage; Snowflake keeps which files a table has loaded and skips them, so only a new
    month's file is read. Its columns, in the order of the files' header (tests/test_snowflake_target.py checks
    them against the files and infra/snowflake.tf). -#}
{% macro snowflake_census_columns() %}
    {{ return(['year', 'month', 'partner', 'hs6', 'program', 'rate_provision', 'kind', 'value_usd', 'dutiable_usd',
               'duty_usd']) }}
{% endmacro %}


{% macro snowflake_census_load() %}
    {{ return('copy into ' ~ target.database ~ '.' ~ var('snowflake_raw_schema') ~ '.census_monthly ('
              ~ snowflake_census_columns() | join(', ') ~ ') from ' ~ snowflake_stage_path('census/usmca_monthly/')
              ~ " file_format = (format_name = '" ~ snowflake_file_format('census_csv') ~ "')"
              ~ " pattern = '.*[0-9]{4}-[0-9]{2}[.]csv' on_error = abort_statement") }}
{% endmacro %}


{#- Run by LOADER after `put file://data/census/usmca_monthly/*.csv @raw.tariff_files/census/usmca_monthly/`. -#}
{% macro load_census_months() %}
    {%- if target.type != 'snowflake' -%}
        {{ exceptions.raise_compiler_error('load_census_months is for the snowflake target; DuckDB reads data/ in place') }}
    {%- endif -%}
    {%- set result = run_query(snowflake_census_load()) -%}
    {{ log('loaded ' ~ (result.rows | length) ~ ' new monthly Census files into raw.census_monthly', info=true) }}
{% endmacro %}


{#- The monthly Census files by 10-digit number (data/census/usmca_monthly_hts10/YYYY-MM.csv, the chapters of the
    var usmca_line_chapters) land in the table raw.census_monthly_hts10, which infra/snowflake.tf creates with typed columns and its own
    file format, and which only grows as raw.census_monthly does: one COPY INTO reads the folder
    census/usmca_monthly_hts10/ of the stage, and Snowflake skips the files the table has loaded, so only a new
    month's file is read. Its columns, in the order of the files' header (tests/test_snowflake_target.py checks them
    against the files and infra/snowflake.tf). -#}
{% macro snowflake_census_hts10_monthly_columns() %}
    {{ return(['year', 'month', 'partner', 'hts10', 'program', 'rate_provision', 'kind', 'value_usd',
               'dutiable_usd', 'duty_usd']) }}
{% endmacro %}


{% macro snowflake_census_hts10_monthly_load() %}
    {{ return('copy into ' ~ target.database ~ '.' ~ var('snowflake_raw_schema') ~ '.census_monthly_hts10 ('
              ~ snowflake_census_hts10_monthly_columns() | join(', ') ~ ') from '
              ~ snowflake_stage_path('census/usmca_monthly_hts10/')
              ~ " file_format = (format_name = '" ~ snowflake_file_format('census_monthly_hts10_csv') ~ "')"
              ~ " pattern = '.*[0-9]{4}-[0-9]{2}[.]csv' on_error = abort_statement") }}
{% endmacro %}


{#- Run by LOADER after `put file://data/census/usmca_monthly_hts10/*.csv @raw.tariff_files/census/usmca_monthly_hts10/`. -#}
{% macro load_census_months_hts10() %}
    {%- if target.type != 'snowflake' -%}
        {{ exceptions.raise_compiler_error('load_census_months_hts10 is for the snowflake target; DuckDB reads data/ in place') }}
    {%- endif -%}
    {%- set result = run_query(snowflake_census_hts10_monthly_load()) -%}
    {{ log('loaded ' ~ (result.rows | length) ~ ' new monthly Census 10-digit files into raw.census_monthly_hts10', info=true) }}
{% endmacro %}


{#- The monthly Census files by 10-digit number in every chapter (data/census/usmca_monthly_hts10_all/YYYY-MM.csv,
    the latest 12 months) land in the table raw.census_monthly_hts10_all, which infra/snowflake.tf creates with typed
    columns and its own file format (its comment names the chapters of the Terraform local census_all_chapters). It
    grows as raw.census_monthly_hts10 does: one COPY INTO reads the folder census/usmca_monthly_hts10_all/ of the
    stage, and Snowflake skips the files the table has loaded. A month that has left the window stays in the table;
    int_note52_line_shares reads only the latest 12 months held. Same columns as the 13-chapter files. -#}
{% macro snowflake_census_hts10_all_load() %}
    {{ return('copy into ' ~ target.database ~ '.' ~ var('snowflake_raw_schema') ~ '.census_monthly_hts10_all ('
              ~ snowflake_census_hts10_monthly_columns() | join(', ') ~ ') from '
              ~ snowflake_stage_path('census/usmca_monthly_hts10_all/')
              ~ " file_format = (format_name = '" ~ snowflake_file_format('census_monthly_hts10_all_csv') ~ "')"
              ~ " pattern = '.*[0-9]{4}-[0-9]{2}[.]csv' on_error = abort_statement") }}
{% endmacro %}


{#- Run by LOADER after `put file://data/census/usmca_monthly_hts10_all/*.csv @raw.tariff_files/census/usmca_monthly_hts10_all/`. -#}
{% macro load_census_months_hts10_all() %}
    {%- if target.type != 'snowflake' -%}
        {{ exceptions.raise_compiler_error('load_census_months_hts10_all is for the snowflake target; DuckDB reads data/ in place') }}
    {%- endif -%}
    {%- set result = run_query(snowflake_census_hts10_all_load()) -%}
    {{ log('loaded ' ~ (result.rows | length) ~ ' new monthly Census 10-digit files of every chapter into raw.census_monthly_hts10_all', info=true) }}
{% endmacro %}


{#- The Census 10-digit lines of chapters 44, 87 and 94 (data/census/imports_hts10_ch44_87_94.csv) land in the
    table raw.census_hts10, which infra/snowflake.tf creates with typed columns and its own file format, and which
    only grows: one COPY INTO appends the file, and Snowflake skips a file the table has loaded before, so a later
    year's file (with its year in every row) adds that year and leaves 2025 alone. Its columns, in the order of the
    file's header (tests/test_snowflake_target.py checks them against the file and infra/snowflake.tf). The 6-digit
    totals the lines are tested against are small and replaced whole, as the other stored files (census_hs6). -#}
{% macro snowflake_census_hts10_columns() %}
    {{ return(['partner', 'year', 'hts10', 'value_usd']) }}
{% endmacro %}


{% macro snowflake_census_hts10_load() %}
    {{ return('copy into ' ~ target.database ~ '.' ~ var('snowflake_raw_schema') ~ '.census_hts10 ('
              ~ snowflake_census_hts10_columns() | join(', ') ~ ') from ' ~ snowflake_stage_path('census/')
              ~ " file_format = (format_name = '" ~ snowflake_file_format('census_hts10_csv') ~ "')"
              ~ " pattern = '.*imports_hts10_ch44_87_94[.]csv' on_error = abort_statement") }}
{% endmacro %}


{#- Run by LOADER after `put file://data/census/imports_hts10_ch44_87_94.csv @raw.tariff_files/census/`. -#}
{% macro load_census_hts10() %}
    {%- if target.type != 'snowflake' -%}
        {{ exceptions.raise_compiler_error('load_census_hts10 is for the snowflake target; DuckDB reads data/ in place') }}
    {%- endif -%}
    {%- set result = run_query(snowflake_census_hts10_load()) -%}
    {{ log('loaded ' ~ (result.rows | length) ~ ' new Census 10-digit files into raw.census_hts10', info=true) }}
{% endmacro %}


{#- Census's general imports by country and 10-digit number at customs value, import charges and CIF value
    (data/census/charges_hts10.csv) land in the table raw.census_charges, which infra/snowflake.tf creates with typed
    columns and its own file format, and which only grows as raw.census_hts10 does: one COPY INTO appends the file,
    and Snowflake skips a file the table has loaded before, so a file with a later year in its rows adds that year.
    stg_census_charges reads it; freight_by_code gives each partner and 6-digit code its own FOB / CIF from it. Its
    columns, in the order of the file's header (tests/test_snowflake_target.py checks them against the file and
    infra/snowflake.tf). -#}
{% macro snowflake_census_charges_columns() %}
    {{ return(['partner', 'year', 'hts10', 'customs_usd', 'charges_usd', 'cif_usd']) }}
{% endmacro %}


{% macro snowflake_census_charges_load() %}
    {{ return('copy into ' ~ target.database ~ '.' ~ var('snowflake_raw_schema') ~ '.census_charges ('
              ~ snowflake_census_charges_columns() | join(', ') ~ ') from ' ~ snowflake_stage_path('census/')
              ~ " file_format = (format_name = '" ~ snowflake_file_format('census_charges_csv') ~ "')"
              ~ " pattern = '.*charges_hts10[.]csv' on_error = abort_statement") }}
{% endmacro %}


{#- Run by LOADER after `put file://data/census/charges_hts10.csv @raw.tariff_files/census/`. -#}
{% macro load_census_charges() %}
    {%- if target.type != 'snowflake' -%}
        {{ exceptions.raise_compiler_error('load_census_charges is for the snowflake target; DuckDB reads data/ in place') }}
    {%- endif -%}
    {%- set result = run_query(snowflake_census_charges_load()) -%}
    {{ log('loaded ' ~ (result.rows | length) ~ ' new Census charges files into raw.census_charges', info=true) }}
{% endmacro %}


{#- The quota partner's imports of the lines under a tariff-rate quota's subheadings, month by month
    (data/census/quota_monthly_hts10.csv), land in the table raw.census_quota_monthly, which infra/snowflake.tf creates
    with typed columns and its own file format. A refresh reads every month of the year again and writes the file
    whole, so LOADER empties the table (TRUNCATE, granted on this table) and copies the file in again, with force.
    stg_census_quota_monthly reads it; quota_fill_monthly fills the quota from it. Its columns, in the order of the
    file's header (tests/test_snowflake_target.py checks them against the file and infra/snowflake.tf). -#}
{% macro snowflake_census_quota_monthly_columns() %}
    {{ return(['heading', 'partner', 'year', 'month', 'hts10', 'unit1', 'quantity1', 'value_usd']) }}
{% endmacro %}


{% macro snowflake_census_quota_monthly_load() %}
    {%- set table = target.database ~ '.' ~ var('snowflake_raw_schema') ~ '.census_quota_monthly' -%}
    {{ return([
        'truncate table ' ~ table,
        'copy into ' ~ table ~ ' (' ~ snowflake_census_quota_monthly_columns() | join(', ') ~ ') from '
            ~ snowflake_stage_path('census/') ~ " files = ('quota_monthly_hts10.csv')"
            ~ " file_format = (format_name = '" ~ snowflake_file_format('census_quota_monthly_csv') ~ "')"
            ~ ' force = true on_error = abort_statement'
    ]) }}
{% endmacro %}


{#- Run by LOADER after `put file://data/census/quota_monthly_hts10.csv @raw.tariff_files/census/ overwrite = true`. -#}
{% macro load_census_quota_monthly() %}
    {%- if target.type != 'snowflake' -%}
        {{ exceptions.raise_compiler_error('load_census_quota_monthly is for the snowflake target; DuckDB reads data/ in place') }}
    {%- endif -%}
    {%- for sql in snowflake_census_quota_monthly_load() -%}
        {% do run_query(sql) %}
    {%- endfor -%}
    {{ log('replaced raw.census_quota_monthly from ' ~ snowflake_stage_path('census/quota_monthly_hts10.csv'), info=true) }}
{% endmacro %}


{#- The same lines month by month of the quota's own year, 2026 (data/census/quota_monthly_hts10_2026.csv), land in the
    table raw.census_quota_year, which infra/snowflake.tf creates with typed columns and its own file format. Each
    refresh reads every published month of the year again and writes the file whole, so LOADER empties the table
    (TRUNCATE, granted on this table) and copies the file in again, with force. stg_census_quota_year reads it;
    quota_fill_monthly fills the quota from it. Its columns, in the order of the file's header. -#}
{% macro snowflake_census_quota_year_columns() %}
    {{ return(['heading', 'partner', 'year', 'month', 'hts10', 'unit1', 'quantity1', 'value_usd']) }}
{% endmacro %}


{% macro snowflake_census_quota_year_load() %}
    {%- set table = target.database ~ '.' ~ var('snowflake_raw_schema') ~ '.census_quota_year' -%}
    {{ return([
        'truncate table ' ~ table,
        'copy into ' ~ table ~ ' (' ~ snowflake_census_quota_year_columns() | join(', ') ~ ') from '
            ~ snowflake_stage_path('census/') ~ " files = ('quota_monthly_hts10_2026.csv')"
            ~ " file_format = (format_name = '" ~ snowflake_file_format('census_quota_year_csv') ~ "')"
            ~ ' force = true on_error = abort_statement'
    ]) }}
{% endmacro %}


{#- Run by LOADER after `put file://data/census/quota_monthly_hts10_2026.csv @raw.tariff_files/census/ overwrite = true`. -#}
{% macro load_census_quota_year() %}
    {%- if target.type != 'snowflake' -%}
        {{ exceptions.raise_compiler_error('load_census_quota_year is for the snowflake target; DuckDB reads data/ in place') }}
    {%- endif -%}
    {%- for sql in snowflake_census_quota_year_load() -%}
        {% do run_query(sql) %}
    {%- endfor -%}
    {{ log('replaced raw.census_quota_year from ' ~ snowflake_stage_path('census/quota_monthly_hts10_2026.csv'), info=true) }}
{% endmacro %}


{#- The Spark step covered_shares_hts10's shares of note 52's lists by code for Canada and Mexico
    (data/comtrade/covered_share_codes.csv), each code marked by its basis ('10-digit lines' or 'even split'), land in
    the table raw.covered_share_codes, which infra/snowflake.tf creates with typed columns and its own file format. The
    step writes the file whole on every run, so LOADER empties the table (TRUNCATE, granted on this table) and copies
    the file in again, with force. stg_covered_share_codes reads it, and a dbt test holds its line shares to
    int_note52_code_shares. Its columns, in the order of the file's header (tests/test_snowflake_target.py checks them
    against the file and infra/snowflake.tf). -#}
{% macro snowflake_covered_share_codes_columns() %}
    {{ return(['partner', 'year', 'heading', 'hs6', 'basis', 'imports_usd', 'subheadings', 'listed_subheadings',
               'even_listed_share', 'lines', 'line_usd', 'line_listed_usd', 'line_listed_share', 'listed_share',
               'conditional_share', 'first_month', 'last_month']) }}
{% endmacro %}


{% macro snowflake_covered_share_codes_load() %}
    {%- set table = target.database ~ '.' ~ var('snowflake_raw_schema') ~ '.covered_share_codes' -%}
    {{ return([
        'truncate table ' ~ table,
        'copy into ' ~ table ~ ' (' ~ snowflake_covered_share_codes_columns() | join(', ') ~ ') from '
            ~ snowflake_stage_path('comtrade/') ~ " files = ('covered_share_codes.csv')"
            ~ " file_format = (format_name = '" ~ snowflake_file_format('covered_share_codes_csv') ~ "')"
            ~ ' force = true on_error = abort_statement'
    ]) }}
{% endmacro %}


{#- Run by LOADER after `put file://data/comtrade/covered_share_codes.csv @raw.tariff_files/comtrade/ overwrite = true`. -#}
{% macro load_covered_share_codes() %}
    {%- if target.type != 'snowflake' -%}
        {{ exceptions.raise_compiler_error('load_covered_share_codes is for the snowflake target; DuckDB reads data/ in place') }}
    {%- endif -%}
    {%- for sql in snowflake_covered_share_codes_load() -%}
        {% do run_query(sql) %}
    {%- endfor -%}
    {{ log('replaced raw.covered_share_codes from ' ~ snowflake_stage_path('comtrade/covered_share_codes.csv'), info=true) }}
{% endmacro %}


{#- The Spark job usmca_claims_hts10's sums of Canada's and Mexico's imports and USMCA claims by month and 10-digit line
    in every chapter (data/census/usmca_claims_hts10_all.csv) land in the table raw.usmca_claims_hts10_spark, which
    infra/snowflake.tf creates with typed columns and its own file format. The job writes the file whole on every run,
    so LOADER empties the table (TRUNCATE, granted on this table) and copies the file in again, with force.
    stg_usmca_claims_hts10_spark reads it, and the dbt test usmca_claims_hts10_all_match_the_spark_job holds it to
    usmca_claims_monthly_hts10_all within a cent. Its columns, in the order of the file's header
    (tests/test_snowflake_target.py checks them against the file and infra/snowflake.tf). -#}
{% macro snowflake_usmca_claims_hts10_spark_columns() %}
    {{ return(['year', 'month', 'partner', 'hts10', 'hs6', 'imports_usd', 'claimed_usd', 'claimed_dutiable_usd',
               'program_free_usd', 'dutiable_usd']) }}
{% endmacro %}


{% macro snowflake_usmca_claims_hts10_spark_load() %}
    {%- set table = target.database ~ '.' ~ var('snowflake_raw_schema') ~ '.usmca_claims_hts10_spark' -%}
    {{ return([
        'truncate table ' ~ table,
        'copy into ' ~ table ~ ' (' ~ snowflake_usmca_claims_hts10_spark_columns() | join(', ') ~ ') from '
            ~ snowflake_stage_path('census/') ~ " files = ('usmca_claims_hts10_all.csv')"
            ~ " file_format = (format_name = '" ~ snowflake_file_format('usmca_claims_hts10_spark_csv') ~ "')"
            ~ ' force = true on_error = abort_statement'
    ]) }}
{% endmacro %}


{#- Run by LOADER after `put file://data/census/usmca_claims_hts10_all.csv @raw.tariff_files/census/ overwrite = true`. -#}
{% macro load_usmca_claims_hts10_spark() %}
    {%- if target.type != 'snowflake' -%}
        {{ exceptions.raise_compiler_error('load_usmca_claims_hts10_spark is for the snowflake target; DuckDB reads data/ in place') }}
    {%- endif -%}
    {%- for sql in snowflake_usmca_claims_hts10_spark_load() -%}
        {% do run_query(sql) %}
    {%- endfor -%}
    {{ log('replaced raw.usmca_claims_hts10_spark from ' ~ snowflake_stage_path('census/usmca_claims_hts10_all.csv'), info=true) }}
{% endmacro %}


{#- The PySpark job bound_unit_aves' ad valorem equivalents of the bound duties per 100 kg (data/wto/bound_unit_aves.csv)
    land in the table raw.bound_unit_aves_spark, which infra/snowflake.tf creates with typed columns and its own file
    format (an empty field is null: a line with no weight has no unit value and no AVE). The job writes the file whole
    on every run, so LOADER empties the table (TRUNCATE, granted on this table) and copies the file in again, with
    force. stg_bound_unit_aves_spark reads it, and the dbt test int_bound_unit_aves_match_the_spark_job holds it to
    int_bound_unit_aves within a cent. Its columns, in the order of the file's header (tests/test_snowflake_target.py
    checks them against the file and infra/snowflake.tf). -#}
{% macro snowflake_bound_unit_aves_spark_columns() %}
    {{ return(['place', 'schedule', 'hs6', 'line', 'matched', 'bound_text', 'duty_per_100kg', 'currency', 'year',
               'national_per_usd', 'value_usd', 'net_wgt_kg', 'net_wgt_estimated', 'basis', 'unit_value_per_100kg',
               'ave', 'reason']) }}
{% endmacro %}


{% macro snowflake_bound_unit_aves_spark_load() %}
    {%- set table = target.database ~ '.' ~ var('snowflake_raw_schema') ~ '.bound_unit_aves_spark' -%}
    {{ return([
        'truncate table ' ~ table,
        'copy into ' ~ table ~ ' (' ~ snowflake_bound_unit_aves_spark_columns() | join(', ') ~ ') from '
            ~ snowflake_stage_path('wto/') ~ " files = ('bound_unit_aves.csv')"
            ~ " file_format = (format_name = '" ~ snowflake_file_format('bound_unit_aves_spark_csv') ~ "')"
            ~ ' force = true on_error = abort_statement'
    ]) }}
{% endmacro %}


{#- Run by LOADER after `put file://data/wto/bound_unit_aves.csv @raw.tariff_files/wto/ overwrite = true`. -#}
{% macro load_bound_unit_aves_spark() %}
    {%- if target.type != 'snowflake' -%}
        {{ exceptions.raise_compiler_error('load_bound_unit_aves_spark is for the snowflake target; DuckDB reads data/ in place') }}
    {%- endif -%}
    {%- for sql in snowflake_bound_unit_aves_spark_load() -%}
        {% do run_query(sql) %}
    {%- endfor -%}
    {{ log('replaced raw.bound_unit_aves_spark from ' ~ snowflake_stage_path('wto/bound_unit_aves.csv'), info=true) }}
{% endmacro %}


{#- Comtrade's totals over all goods at CIF and at FOB (data/comtrade/totals.csv) land in the table
    raw.comtrade_totals, which infra/snowflake.tf creates with typed columns and its own file format. Comtrade answers
    a whole year in one call, so a refresh replaces the file: LOADER empties the table (TRUNCATE, granted on this table
    alone) and copies the file in again, with force so that a file of the same name is read even if the stage has
    loaded it before. The dbt model int_valuation_basis reads it. Its columns, in the order of the file's header
    (tests/test_snowflake_target.py checks them against the file and infra/snowflake.tf). -#}
{% macro snowflake_comtrade_totals_columns() %}
    {{ return(['partner', 'partner_code', 'year', 'cif_usd', 'fob_usd']) }}
{% endmacro %}


{% macro snowflake_comtrade_totals_load() %}
    {%- set table = target.database ~ '.' ~ var('snowflake_raw_schema') ~ '.comtrade_totals' -%}
    {{ return([
        'truncate table ' ~ table,
        'copy into ' ~ table ~ ' (' ~ snowflake_comtrade_totals_columns() | join(', ') ~ ') from '
            ~ snowflake_stage_path('comtrade/') ~ " files = ('totals.csv')"
            ~ " file_format = (format_name = '" ~ snowflake_file_format('comtrade_totals_csv') ~ "')"
            ~ ' force = true on_error = abort_statement'
    ]) }}
{% endmacro %}


{#- Run by LOADER after `put file://data/comtrade/totals.csv @raw.tariff_files/comtrade/ overwrite = true`. -#}
{% macro load_comtrade_totals() %}
    {%- if target.type != 'snowflake' -%}
        {{ exceptions.raise_compiler_error('load_comtrade_totals is for the snowflake target; DuckDB reads data/ in place') }}
    {%- endif -%}
    {%- for sql in snowflake_comtrade_totals_load() -%}
        {% do run_query(sql) %}
    {%- endfor -%}
    {{ log('replaced raw.comtrade_totals from ' ~ snowflake_stage_path('comtrade/totals.csv'), info=true) }}
{% endmacro %}


{#- The product lines of the WTO notices against US goods (data/wto/notice_lines.csv) land in the table
    raw.wto_notice_lines, which infra/snowflake.tf creates with typed columns and its own file format (a blank extra
    rate is a null there: the EU's notice G/L/1574 lists its products at no stated rate). A refresh reads every notice
    again and writes the file whole, so LOADER empties the table (TRUNCATE, granted on this table and the Comtrade
    totals alone) and copies the file in again, with force. The staging model stg_wto_notice_lines reads it. Its
    columns, in the order of the file's header (tests/test_snowflake_target.py checks them against the file and
    infra/snowflake.tf). -#}
{% macro snowflake_wto_notice_lines_columns() %}
    {{ return(['symbol', 'member', 'annex', 'code', 'line', 'hs6', 'extra_rate']) }}
{% endmacro %}


{% macro snowflake_wto_notice_lines_load() %}
    {%- set table = target.database ~ '.' ~ var('snowflake_raw_schema') ~ '.wto_notice_lines' -%}
    {{ return([
        'truncate table ' ~ table,
        'copy into ' ~ table ~ ' (' ~ snowflake_wto_notice_lines_columns() | join(', ') ~ ') from '
            ~ snowflake_stage_path('wto/') ~ " files = ('notice_lines.csv')"
            ~ " file_format = (format_name = '" ~ snowflake_file_format('wto_notice_lines_csv') ~ "')"
            ~ ' force = true on_error = abort_statement'
    ]) }}
{% endmacro %}


{#- Run by LOADER after `put file://data/wto/notice_lines.csv @raw.tariff_files/wto/ overwrite = true`. -#}
{% macro load_wto_notice_lines() %}
    {%- if target.type != 'snowflake' -%}
        {{ exceptions.raise_compiler_error('load_wto_notice_lines is for the snowflake target; DuckDB reads data/ in place') }}
    {%- endif -%}
    {%- for sql in snowflake_wto_notice_lines_load() -%}
        {% do run_query(sql) %}
    {%- endfor -%}
    {{ log('replaced raw.wto_notice_lines from ' ~ snowflake_stage_path('wto/notice_lines.csv'), info=true) }}
{% endmacro %}


{#- Each EU member's imports from the US by 8-digit CN line (data/eurostat/imports_from_us_cn8.csv, Eurostat's
    Comext) land in the table raw.eurostat_cn8, which infra/snowflake.tf creates with typed columns and its own file
    format. A refresh asks every member again and writes the file whole, so LOADER empties the table (TRUNCATE, granted
    on this table) and copies the file in again, with force. stg_eurostat_cn8 reads it. Its columns, in the order of
    the file's header (tests/test_snowflake_target.py checks them against the file and infra/snowflake.tf). -#}
{% macro snowflake_eurostat_cn8_columns() %}
    {{ return(['partner', 'year', 'cn8', 'hs6', 'value_eur']) }}
{% endmacro %}


{% macro snowflake_eurostat_cn8_load() %}
    {%- set table = target.database ~ '.' ~ var('snowflake_raw_schema') ~ '.eurostat_cn8' -%}
    {{ return([
        'truncate table ' ~ table,
        'copy into ' ~ table ~ ' (' ~ snowflake_eurostat_cn8_columns() | join(', ') ~ ') from '
            ~ snowflake_stage_path('eurostat/') ~ " files = ('imports_from_us_cn8.csv')"
            ~ " file_format = (format_name = '" ~ snowflake_file_format('eurostat_cn8_csv') ~ "')"
            ~ ' force = true on_error = abort_statement'
    ]) }}
{% endmacro %}


{#- Run by LOADER after `put file://data/eurostat/imports_from_us_cn8.csv @raw.tariff_files/eurostat/ overwrite = true`. -#}
{% macro load_eurostat_cn8() %}
    {%- if target.type != 'snowflake' -%}
        {{ exceptions.raise_compiler_error('load_eurostat_cn8 is for the snowflake target; DuckDB reads data/ in place') }}
    {%- endif -%}
    {%- for sql in snowflake_eurostat_cn8_load() -%}
        {% do run_query(sql) %}
    {%- endfor -%}
    {{ log('replaced raw.eurostat_cn8 from ' ~ snowflake_stage_path('eurostat/imports_from_us_cn8.csv'), info=true) }}
{% endmacro %}


{#- US exports to each EU member by 8-digit Schedule B line and by 6-digit code (data/census/exports_sb8.csv and
    exports_hs6.csv, Census's December export file) land in raw.census_exports_sb8 and raw.census_exports_hs6, which
    infra/snowflake.tf creates with typed columns and one file format. A refresh reads the year again and writes both
    files whole, so LOADER empties each table (TRUNCATE, granted on these two) and copies its file in again, with
    force. stg_census_exports_sb8 and stg_census_exports_hs6 read them. Their columns, in the order of each file's
    header (tests/test_snowflake_target.py checks them against the files and infra/snowflake.tf). -#}
{% macro snowflake_census_exports_columns() %}
    {{ return({'census_exports_sb8': ['partner', 'year', 'sb8', 'hs6', 'value_usd'],
               'census_exports_hs6': ['partner', 'year', 'hs6', 'value_usd']}) }}
{% endmacro %}


{% macro snowflake_census_exports_load() %}
    {%- set files = {'census_exports_sb8': 'exports_sb8.csv', 'census_exports_hs6': 'exports_hs6.csv'} -%}
    {%- set statements = [] -%}
    {%- for name, columns in snowflake_census_exports_columns().items() -%}
        {%- set table = target.database ~ '.' ~ var('snowflake_raw_schema') ~ '.' ~ name -%}
        {%- do statements.append('truncate table ' ~ table) -%}
        {%- do statements.append('copy into ' ~ table ~ ' (' ~ columns | join(', ') ~ ') from '
            ~ snowflake_stage_path('census/') ~ " files = ('" ~ files[name] ~ "')"
            ~ " file_format = (format_name = '" ~ snowflake_file_format('census_exports_csv') ~ "')"
            ~ ' force = true on_error = abort_statement') -%}
    {%- endfor -%}
    {{ return(statements) }}
{% endmacro %}


{#- Run by LOADER after `put file://data/census/exports_*.csv @raw.tariff_files/census/ overwrite = true`. -#}
{% macro load_census_exports() %}
    {%- if target.type != 'snowflake' -%}
        {{ exceptions.raise_compiler_error('load_census_exports is for the snowflake target; DuckDB reads data/ in place') }}
    {%- endif -%}
    {%- for sql in snowflake_census_exports_load() -%}
        {% do run_query(sql) %}
    {%- endfor -%}
    {{ log('replaced raw.census_exports_sb8 and raw.census_exports_hs6 from ' ~ snowflake_stage_path('census/'), info=true) }}
{% endmacro %}


{% macro snowflake_stage_path(path) -%}@{{ var('snowflake_stage') }}/{{ path }}{%- endmacro %}


{#- A column name as Snowflake should keep it: lower case and quoted where it is a reserved word ("group"), as the
    staging models quote it. -#}
{% macro snowflake_column(name) -%}{{ '"' ~ name ~ '"' if name == 'group' else name }}{%- endmacro %}


{#- The file format of one kind of file (csv or json), created by infra/snowflake.tf: CSV files skip their header,
    keep empty fields as '' (as DuckDB's all_varchar reads them, the models test for '') and only a quoted field
    may hold a comma; JSON files are read as one row per element of the outer array. -#}
{% macro snowflake_file_format(format) -%}
    {{ target.database }}.{{ var('snowflake_raw_schema') }}.tariff_{{ format }}
{%- endmacro %}


{#- The COPY INTO of one file into a new table. columns: a list (CSV, by position, all text) or a mapping of
    name to type (JSON, by name). -#}
{% macro snowflake_copy_into(table, path, format, columns) %}
    {%- set defined = [] -%}
    {%- if columns is mapping -%}
        {%- for name, type in columns.items() -%}{%- do defined.append(snowflake_column(name) ~ ' ' ~ type) -%}{%- endfor -%}
    {%- else -%}
        {%- for name in columns -%}{%- do defined.append(snowflake_column(name) ~ ' varchar') -%}{%- endfor -%}
    {%- endif -%}
    {%- set by_name = " match_by_column_name = case_insensitive" if format == 'json' else "" -%}
    {{ return([
        'create or replace table ' ~ table ~ ' (' ~ defined | join(', ') ~ ')',
        'copy into ' ~ table ~ ' from ' ~ snowflake_stage_path(path)
            ~ " file_format = (format_name = '" ~ snowflake_file_format(format) ~ "')"
            ~ by_name ~ ' on_error = abort_statement'
    ]) }}
{% endmacro %}


{#- Every statement load_stored_files runs, in order. -#}
{% macro snowflake_load_statements() %}
    {%- set statements = [] -%}
    {%- for file in snowflake_stored_files() -%}
        {%- set table = target.database ~ '.' ~ var('snowflake_raw_schema') ~ '.' ~ file.table -%}
        {%- for sql in snowflake_copy_into(table, file.path, file.format, file.columns) -%}
            {%- do statements.append(sql) -%}
        {%- endfor -%}
    {%- endfor -%}
    {{ return(statements) }}
{% endmacro %}


{% macro load_stored_files() %}
    {%- if target.type != 'snowflake' -%}
        {{ exceptions.raise_compiler_error('load_stored_files is for the snowflake target; DuckDB reads data/ in place') }}
    {%- endif -%}
    {%- for sql in snowflake_load_statements() -%}
        {% do run_query(sql) %}
    {%- endfor -%}
    {{ log('loaded ' ~ snowflake_stored_files() | length ~ ' stored files from ' ~ snowflake_stage_path(''), info=true) }}
{% endmacro %}


{#- Prints the statements of load_stored_files and of the history's COPY INTO without running them, on any
    target: `dbt run-operation show_snowflake_load`. -#}
{% macro show_snowflake_load() %}
    {%- for sql in snowflake_load_statements() -%}{{ print(sql ~ ';') }}{%- endfor -%}
    {{ print(snowflake_census_load() ~ ';') }}
    {{ print(snowflake_census_hts10_load() ~ ';') }}
    {{ print(snowflake_census_hts10_monthly_load() ~ ';') }}
    {{ print(snowflake_census_hts10_all_load() ~ ';') }}
    {{ print(snowflake_census_charges_load() ~ ';') }}
    {%- for sql in snowflake_census_quota_monthly_load() -%}{{ print(sql ~ ';') }}{%- endfor -%}
    {%- for sql in snowflake_census_quota_year_load() -%}{{ print(sql ~ ';') }}{%- endfor -%}
    {%- for sql in snowflake_covered_share_codes_load() -%}{{ print(sql ~ ';') }}{%- endfor -%}
    {%- for sql in snowflake_usmca_claims_hts10_spark_load() -%}{{ print(sql ~ ';') }}{%- endfor -%}
    {%- for sql in snowflake_bound_unit_aves_spark_load() -%}{{ print(sql ~ ';') }}{%- endfor -%}
    {%- for sql in snowflake_comtrade_totals_load() -%}{{ print(sql ~ ';') }}{%- endfor -%}
    {%- for sql in snowflake_wto_notice_lines_load() -%}{{ print(sql ~ ';') }}{%- endfor -%}
    {%- for sql in snowflake_eurostat_cn8_load() -%}{{ print(sql ~ ';') }}{%- endfor -%}
    {%- for sql in snowflake_census_exports_load() -%}{{ print(sql ~ ';') }}{%- endfor -%}
    {%- for table, spec in history_tables().items() -%}
        {%- for sql in snowflake_copy_into(target.schema ~ '.' ~ table ~ '_csv', 'history/' ~ spec.file, 'csv',
                                           spec.columns) -%}
            {{ print(sql ~ ';') }}
        {%- endfor -%}
    {%- endfor -%}
{% endmacro %}


{#- The Snowflake twin of duckdb__restore_history (macros/history_files.sql): each data/history/ CSV in the stage
    is copied with COPY INTO into a text table, and the snapshot table is built from it by the same history_select. -#}
{% macro snowflake__restore_history() %}
    {%- set dates = refresh_dates(target.database ~ '.' ~ var('snowflake_raw_schema') ~ '.manifest') -%}
    {%- for table, spec in history_tables().items() -%}
        {%- set path = 'history/' ~ spec.file -%}
        {%- if run_query('list ' ~ snowflake_stage_path(path)).rows | length == 0 -%}
            {{ log('no ' ~ path ~ ' in the stage yet: ' ~ table ~ ' starts on ' ~ dates[spec.dataset], info=true) }}
        {%- else -%}
            {%- set text_table = target.schema ~ '.' ~ table ~ '_csv' -%}
            {%- for sql in snowflake_copy_into(text_table, path, 'csv', spec.columns) -%}
                {% do run_query(sql) %}
            {%- endfor -%}
            {% call statement('restore_' ~ table) %}
                create or replace table {{ target.schema }}.{{ table }} as
                {{ history_select(spec, text_table) }}
            {% endcall %}
            {{ rewind_history(table, dates[spec.dataset]) }}
            {{ log('restored ' ~ table ~ ' from ' ~ snowflake_stage_path(path), info=true) }}
        {%- endif -%}
    {%- endfor -%}
    {% do adapter.commit() %}
{% endmacro %}
