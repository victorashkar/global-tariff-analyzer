-- The stored Federal Register documents (data/federal_register/documents.jsonl): number, citation, title, date
-- and whole text, with its length as stored (text_chars; the test documents_are_stored_whole holds them equal).
-- The seed stacking_rules names one of them for each rule and quotes it; the test
-- stacking_rules_quote_their_document finds every quote in its document's text.
select
    cast(document_number as varchar) as document_number,
    cast(citation as varchar) as citation,
    cast(title as varchar) as title,
    cast(publication_date as varchar) as publication_date,
    cast(text as varchar) as document_text,
    cast(text_chars as integer) as text_chars
from {{ source('stored', 'documents') }}
