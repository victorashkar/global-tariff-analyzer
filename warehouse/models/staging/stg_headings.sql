-- Chapter 99 headings with the status tariffatlas/programs.py gives them: the action's status, unless the
-- heading's own words switch it off on the day the schedule was retrieved (a compiler's note that it was
-- suspended or ended, a closing date already passed, or an opening date still to come).
--
-- The JSON fields and the regular expressions go through the macros of macros/portable.sql, which write them
-- for DuckDB or for Snowflake.
with headings as (
    select
        cast({{ json_field(exploded('h'), 'htsno') }} as varchar) as htsno,
        cast({{ json_field(exploded('h'), 'description') }} as varchar) as description,
        coalesce(cast({{ json_field(exploded('h'), 'general') }} as varchar), '') as rate_text,
        cast({{ json_field(exploded('h'), 'kind') }} as varchar) as rate_kind,
        cast({{ json_field(exploded('h'), 'points') }} as double) as points,
        {{ sorted_words(json_field(exploded('h'), 'countries')) }} as countries
    from {{ explode(source('stored', 'chapter99'), 'c', 'headings', 'h') }}
),

as_of as (
    select cast({{ json_field('hts', 'retrieved') }} as date) as as_of from {{ source('stored', 'manifest') }}
),

rated as (
    select
        h.htsno, h.description, h.rate_text, h.rate_kind, h.points, h.countries,
        coalesce(p.program_id, 'not-reviewed') as program_id,
        coalesce(p.program_name, 'Not reviewed') as program_name,
        coalesce(p.program_status, 'not reviewed') as program_status,
        coalesce(p.documents, '') as documents,
        {{ regex_group('h.description',
                       '\\[Compiler.s note:[^\\]]*[^a-z](suspended|terminated|expired)([^a-z]|$)', 1, 'i') }} as note_word,
        {{ regex_group('h.description',
                       'on or after ([A-Z][a-z]+ [0-9]{1,2}, [0-9]{4}),? and before ([A-Z][a-z]+ [0-9]{1,2}, [0-9]{4})', 2) }} as runs_until,
        {{ regex_group('h.description',
                       '^Effective with respect to entries,? on or after ([A-Z][a-z]+ [0-9]{1,2}, [0-9]{4})', 1) }} as starts_on,
        a.as_of
    from headings as h
    cross join as_of as a
    left join {{ ref('stg_programs') }} as p on h.htsno between p.low and p.high
),

judged as (
    select
        *,
        case
            when program_status <> 'in force' then program_status
            when note_word <> '' then case when lower(note_word) = 'suspended' then 'suspended' else 'ended' end
            when runs_until <> '' and {{ date_in_words('runs_until') }} <= as_of then 'ended'
            when starts_on <> '' and {{ date_in_words('starts_on') }} > as_of then 'not started'
            else program_status
        end as status
    from rated
)

select
    htsno, description, rate_text, rate_kind, points, countries, program_id, program_name, status,
    case
        when program_id = 'not-reviewed' then 'not reviewed'
        when status = program_status then 'tariff action'
        else 'heading text'
    end as status_basis,
    documents,
    r.refreshed_on
from judged
cross join (select refreshed_on from {{ ref('stg_refreshes') }} where dataset = 'headings') as r
