-- One row per range of headings a tariff action covers, with the action's status and the documents it quotes
-- (each document once, sorted, separated by spaces).
with ranges as (
    select
        p.id as program_id,
        p.name as program_name,
        p.status as program_status,
        cast({{ array_item(exploded('span'), 1) }} as varchar) as low,
        cast({{ array_item(exploded('span'), 2) }} as varchar) as high
    from {{ explode(source('stored', 'programs'), 'p', 'ranges', 'span') }}
),

documents as (
    select e.id as program_id,
           {{ sorted_distinct_agg('cast(' ~ json_field(exploded('d'), 'document') ~ ' as varchar)', ' ') }} as documents
    from {{ explode(source('stored', 'programs'), 'e', 'evidence', 'd') }}
    group by e.id
)

select r.*, coalesce(d.documents, '') as documents
from ranges as r
left join documents as d on d.program_id = r.program_id
