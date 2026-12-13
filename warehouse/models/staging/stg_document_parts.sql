-- Each stored Federal Register document cut into its body and its annexes (data/federal_register/document_parts.jsonl),
-- with the words of each part taken from the document's text by its character range. Many proclamations and notices
-- put their product lists, exemptions and changes to the schedule in annexes after the signature; a stacking rule
-- quoting one names the annex in its clause ("Annex I, ..."), and the test stacking_rules_quote_their_document then
-- looks for the quote in that annex alone. A proclamation's annex printed only as page images has no words here.
select
    cast(p.document_number as varchar) as document_number,
    cast(p.title as varchar) as title,
    cast(p.part as varchar) as part,
    cast(p.heading as varchar) as heading,
    cast(p.char_start as integer) as char_start,
    cast(p.char_end as integer) as char_end,
    cast(p.page_images as integer) as page_images,
    substr(d.document_text, cast(p.char_start as integer) + 1, cast(p.char_end as integer) - cast(p.char_start as integer))
        as part_text
from {{ source('stored', 'document_parts') }} as p
inner join {{ ref('stg_documents') }} as d on d.document_number = cast(p.document_number as varchar)
