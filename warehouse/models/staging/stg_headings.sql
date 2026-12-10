-- Chapter 99 headings with the status tariffatlas/programs.py gives them: the action's status, unless the
-- heading's own words switch it off on the day the schedule was retrieved (a compiler's note that it was
-- suspended or ended, a closing date already passed, or an opening date still to come).
with headings as (
    select unnest(headings) as h
    from {{ source('stored', 'chapter99') }}
),

as_of as (
    select cast(hts.retrieved as date) as as_of from {{ source('stored', 'manifest') }}
),

rated as (
    select
        h.htsno,
        h.description,
        coalesce(h.general, '') as rate_text,
        h.kind as rate_kind,
        cast(h.points as double) as points,
        array_to_string(list_sort(h.countries), ' ') as countries,
        coalesce(p.program_id, 'not-reviewed') as program_id,
        coalesce(p.program_name, 'Not reviewed') as program_name,
        coalesce(p.program_status, 'not reviewed') as program_status,
        coalesce(p.documents, '') as documents,
        regexp_extract(h.description, '\[Compiler.s note:[^\]]*\b(suspended|terminated|expired)\b', 1, 'i') as note_word,
        regexp_extract(h.description, 'on or after ([A-Z][a-z]+ \d{1,2}, \d{4}),? and before ([A-Z][a-z]+ \d{1,2}, \d{4})', 2) as runs_until,
        regexp_extract(h.description, '^Effective with respect to entries,? on or after ([A-Z][a-z]+ \d{1,2}, \d{4})', 1) as starts_on,
        a.as_of
    from headings
    cross join as_of as a
    left join {{ ref('stg_programs') }} as p on h.htsno between p.low and p.high
),

judged as (
    select
        *,
        case
            when program_status <> 'in force' then program_status
            when note_word <> '' then case when lower(note_word) = 'suspended' then 'suspended' else 'ended' end
            when runs_until <> '' and cast(strptime(runs_until, '%B %d, %Y') as date) <= as_of then 'ended'
            when starts_on <> '' and cast(strptime(starts_on, '%B %d, %Y') as date) > as_of then 'not started'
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
