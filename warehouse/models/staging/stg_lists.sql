-- The product lists read from US notes 16, 20, 31, 33, 37 to 40 and 43 to chapter 99 (data/hts/lists.csv, written
-- by scripts/refresh.py notes): which heading charges the duty on each list, the sentence that introduces it, the
-- note's sentence that narrows it (condition, blank when the note has none), the headings whose duties the
-- note says the list's goods are not subject to (not_subject_to), the headings the note says it is mutually
-- exclusive with (exclusive_with, note 43(a)), the headings whose codes it leaves out (excludes, note 38(j)), each
-- separated by spaces, and, for a list whose note gives a condition no code can show, the sentence a user has to
-- state before a scenario takes it (statement, blank for the others).
select
    list_key,
    heading,
    note,
    subdivision,
    what,
    quote,
    coalesce(condition, '') as condition,
    coalesce(not_subject_to, '') as not_subject_to,
    coalesce(exclusive_with, '') as exclusive_with,
    coalesce(excludes, '') as excludes,
    coalesce(statement, '') as statement,
    coalesce(statement, '') <> '' as needs_statement
from {{ source('stored', 'lists') }}
