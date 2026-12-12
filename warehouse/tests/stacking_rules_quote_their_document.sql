-- Every stacking rule quotes its Federal Register document word for word: the quote must be found in the stored
-- text of the document the rule names. Rows returned fail.
select r.heading_a, r.heading_b, r.document_number
from {{ ref('stacking_rules') }} as r
left join {{ ref('stg_documents') }} as d on d.document_number = r.document_number
where d.document_number is null
   or position(r.quote in d.document_text) = 0
   or r.heading_a >= r.heading_b
