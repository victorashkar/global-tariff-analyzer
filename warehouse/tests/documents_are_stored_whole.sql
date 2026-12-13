-- No stored Federal Register document is cut short: each text is as long as recorded when it was read (text_chars),
-- ends with the document's own filing line ("[FR Doc. 2026-06960 Filed ..."), and its parts (the body, then each
-- annex) follow one another from the first character to the last with no gap or overlap. Rows returned fail.
with ordered as (
    select document_number, part, char_start, char_end,
           lag(char_end) over (partition by document_number order by char_start) as previous_end,
           max(char_end) over (partition by document_number) as last_end,
           min(char_start) over (partition by document_number) as first_start
    from {{ ref('stg_document_parts') }}
)
select d.document_number, 'length' as problem
from {{ ref('stg_documents') }} as d
where length(d.document_text) <> d.text_chars
   or position('[FR Doc. ' || d.document_number in right(d.document_text, 400)) = 0
union all
select o.document_number, 'parts' as problem
from ordered as o
inner join {{ ref('stg_documents') }} as d on d.document_number = o.document_number
where o.first_start <> 0 or o.last_end <> d.text_chars or (o.previous_end is not null and o.previous_end <> o.char_start)
union all
select d.document_number, 'no parts' as problem
from {{ ref('stg_documents') }} as d
left join {{ ref('stg_document_parts') }} as p on p.document_number = d.document_number
where p.document_number is null
