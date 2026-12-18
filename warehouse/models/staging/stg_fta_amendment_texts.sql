-- The stored pages of the documents that changed a KORUS rule of origin after USTR printed its annex
-- (data/fta_origin/amendments.jsonl): Proclamation 10053 and USTR's notice of its date page by page as the Federal
-- Register prints them, the page of USITC Publication 5060 printing Annex VI, the page of HTSUS General Note 33
-- printing the rule today and KORUS Article 4.2.3 to 4.2.5. Each page is stored one printed line a line with single
-- spaces (sources/fta_amendments.py, tidy), so its words read on one line with each line end taken for a space.
select
    cast(source as varchar) as source,
    cast(title as varchar) as title,
    cast(document_number as varchar) as document_number,
    cast(citation as varchar) as citation,
    cast(page as varchar) as page,
    cast(url as varchar) as url,
    cast(text as varchar) as page_text,
    replace(cast(text as varchar), chr(10), ' ') as flat_text
from {{ source('stored', 'fta_amendment_texts') }}
