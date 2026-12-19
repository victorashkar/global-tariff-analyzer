{#- The refresh date of each snapshotted dataset, read from data/manifest.json. Used by the model
    stg_refreshes and by restore_history, which runs before any model is built. The WITS snapshot holds the
    profile tables and the bound rates, so its date is the later of their two retrievals. The status of the
    partner measures against US goods is judged on the day the enacted acts were read. -#}
{% macro refresh_dates_sql(manifest) -%}
select dataset, refreshed_on
from (
    select
        cast(greatest(cast({{ json_field('hts', 'retrieved') }} as date),
                      cast({{ json_field('fedreg', 'retrieved') }} as date)) as timestamp) as headings,
        cast(cast({{ json_field('chapters', 'retrieved') }} as date) as timestamp) as ordinary_lines,
        cast(greatest(cast({{ json_field('wits', 'retrieved') }} as date),
                      cast({{ json_field('wits_bound', 'retrieved') }} as date)) as timestamp) as wits_rates,
        cast(cast({{ json_field('enacted', 'retrieved') }} as date) as timestamp) as partner_measures
    from {{ manifest }}
) unpivot (refreshed_on for dataset in (headings, ordinary_lines, wits_rates, partner_measures))
{%- endmacro %}


{#- dbt stamps a row that left the source (hard_deletes: invalidate) with snapshot_get_time(), which is
    the clock by default. Here it is the refresh date of the snapshot's dataset, so every valid_from and
    valid_to is a date from the manifest, never the moment dbt happened to run. -#}
{% macro duckdb__snapshot_get_time() -%}
    {{ refresh_date_of_snapshot() }}
{%- endmacro %}
{% macro snowflake__snapshot_get_time() -%}
    {{ refresh_date_of_snapshot() }}
{%- endmacro %}
{% macro refresh_date_of_snapshot() -%}
    {%- set dataset = (config.get('meta') or {}).get('dataset') -%}
    {%- if dataset -%}
        (select refreshed_on from {{ target.schema }}.stg_refreshes where dataset = '{{ dataset }}')
    {%- else -%}
        {{ current_timestamp() }}::timestamp
    {%- endif -%}
{%- endmacro %}
