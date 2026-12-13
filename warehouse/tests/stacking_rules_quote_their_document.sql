-- Every stacking rule quotes its Federal Register document word for word: the quote must be found in the stored
-- text of the document the rule names, and in the named annex alone when the clause starts with one
-- ("Annex I, paragraph 2"). Rows returned fail.
select r.heading_a, r.heading_b, r.document_number
from {{ ref('stacking_rules') }} as r
left join {{ ref('stg_documents') }} as d on d.document_number = r.document_number
left join {{ ref('stg_document_parts') }} as p
    on p.document_number = r.document_number and r.clause like 'Annex%'
   and p.part = split_part(r.clause, ', ', 1)
where d.document_number is null
   or position(r.quote in d.document_text) = 0
   or (r.clause like 'Annex%' and (p.part is null or position(r.quote in p.part_text) = 0))
   or r.heading_a >= r.heading_b
