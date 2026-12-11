{#- Which schema a model is built in. On Snowflake a model with +schema (dbt_project.yml) goes to that schema by
    its own name, staging or marts, the schemas infra/snowflake.tf creates and grants on; dbt's default would
    prefix the target schema (STAGING_marts). Everywhere else, the local DuckDB build included, every model stays
    in the target schema, as it did before the layers had schemas. -#}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {%- if custom_schema_name is none or target.type != 'snowflake' -%}
        {{ target.schema }}
    {%- else -%}
        {{ custom_schema_name | trim }}
    {%- endif -%}
{%- endmacro %}
