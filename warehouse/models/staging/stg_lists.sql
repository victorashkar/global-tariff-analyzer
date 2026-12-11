-- The product lists read from US notes 16, 20, 31, 33 and 37 to 40 to chapter 99 (data/hts/lists.csv, written by
-- scripts/refresh.py notes): which heading charges the duty on each list, the sentence that introduces it, the
-- note's sentence that narrows it (condition, blank when the note has none) and the headings whose duties the
-- note says the list's goods are not subject to (not_subject_to, separated by spaces).
select
    list_key,
    heading,
    note,
    subdivision,
    what,
    quote,
    coalesce(condition, '') as condition,
    coalesce(not_subject_to, '') as not_subject_to
from {{ source('stored', 'lists') }}
