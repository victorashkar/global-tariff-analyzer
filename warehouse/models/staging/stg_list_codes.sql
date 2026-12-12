-- One row per code a list names under its heading (data/hts/list_codes.csv). The notes print codes of 4, 6,
-- 8 or 10 digits; hts_prefix holds the digits only. A list of every chapter but some (note 38(j)) has one row of
-- 2 digits per chapter. A code printed on two sub-lists of one note (7614.10.10 is
-- both a derivative aluminum and a derivative steel article in note 16) is kept once, with both titles, so
-- that its trade is not counted twice.
select
    c.heading,
    c.hts_prefix,
    min(c.entry) as entry,
    min(c.list_key) as list_key,
    {{ sorted_distinct_agg('c.title', '; ') }} as titles,
    length(c.hts_prefix) as digits
from {{ source('stored', 'list_codes') }} as c
group by c.heading, c.hts_prefix
