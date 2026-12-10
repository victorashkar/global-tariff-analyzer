-- One row per range of headings a tariff action covers, with the action's status and the documents it quotes.
select
    p.id as program_id,
    p.name as program_name,
    p.status as program_status,
    r.span[1] as low,
    r.span[2] as high,
    array_to_string(list_sort(list_distinct([e.document for e in p.evidence])), ' ') as documents
from {{ source('stored', 'programs') }} as p,
     unnest(p.ranges) as r(span)
