-- The product lists read from US notes 16, 20 and 33 to chapter 99 (data/hts/lists.csv, written by
-- scripts/refresh.py notes): which heading charges the duty on each list, and the sentence that introduces it.
select
    list_key,
    heading,
    note,
    subdivision,
    what,
    quote
from {{ source('stored', 'lists') }}
