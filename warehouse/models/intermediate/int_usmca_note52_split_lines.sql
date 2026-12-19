{{ config(materialized='table') }}
-- The 10-digit lines Canada or Mexico sold the US, in the months usmca_claims_monthly_hts10_all holds, of the 6-digit
-- codes outside the 13 chapters of the var usmca_line_chapters that note 52's unconditional lists name only in part:
-- at least one line of the code is on the lists (an entry lifting the partner's country-wide heading is a prefix of
-- its number, or is the number itself; the macro note52_listed_lines, the rule of int_usmca_hts10_lines' on_note52)
-- and at least one is not. on_note52 marks which.
--
-- A code that is wholly on the lists or wholly off them loses nothing read by code: off note 52's lists (scope
-- 'note52') it keeps all its claims or none. A code split between the two does: by code, int_usmca_scopes keeps
-- 1 - its listed share of the code's claims, as if every line had been claimed at the code's rate; read line by line
-- the listed line's claims leave and the unlisted line's stay, each as filed. int_usmca_claims_parts reads these
-- codes line by line in the months the model holds, and int_usmca_hts10_lines and int_usmca_hts10_list_marks mark
-- their lines on the other lists as they mark the lines of the 13 chapters. Only these codes, not every line of every
-- chapter: the scopes of int_usmca_scopes multiply their lines by every list and pair of lists.
with lines as (
    select distinct partner, hts10, hs6
    from {{ ref('usmca_claims_monthly_hts10_all') }}
    where substr(hs6, 1, 2) not in {{ line_chapters() }} and substr(hs6, 1, 2) <= '97'
),

listed as (
    {{ note52_listed_lines('lines') }}
),

marked as (
    select t.partner, t.hts10, t.hs6, l.hts10 is not null as on_note52
    from lines as t
    left join listed as l on l.partner = t.partner and l.hts10 = t.hts10
),

split_codes as (
    select partner, hs6
    from marked
    group by partner, hs6
    having max(case when on_note52 then 1 else 0 end) = 1 and min(case when on_note52 then 1 else 0 end) = 0
)

select m.partner, m.hts10, m.hs6, m.on_note52
from marked as m
join split_codes as s on s.partner = m.partner and s.hs6 = m.hs6
