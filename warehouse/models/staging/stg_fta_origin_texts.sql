-- The stored passages of KORUS and CAFTA-DR (data/fta_origin/texts.jsonl), with their words on one line as the rules
-- quote them: a line end of the PDF's text is a space, and the blank line between two paragraphs of one rule leaves
-- a single space too (sources/fta_rules.py, flat). The test fta_origin_rules_quote_the_annex finds every rule's
-- words in its agreement's Part II.
select
    cast(agreement as varchar) as agreement,
    cast(passage as varchar) as passage,
    cast(url as varchar) as url,
    cast(text as varchar) as passage_text,
    replace(replace(cast(text as varchar), chr(10), ' '), '  ', ' ') as flat_text
from {{ source('stored', 'fta_origin_texts') }}
