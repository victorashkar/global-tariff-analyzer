-- Every row of the seed hs_correlations is printed in the stored WCO table it cites (data/hs/wco_table_ii.jsonl):
-- both codes as printed (from_printed, to_printed) are on the row's page of the table between the row's two
-- editions, and the codes read are the printed ones' digits, unless the note says the table misprints one. Rows
-- returned fail.
with pages as (
    select from_edition, to_edition, page, text from {{ source('stored', 'wco_table_pages') }}
)

select s.from_edition, s.from_hs6, s.to_hs6, 'not on its page' as problem
from {{ ref('hs_correlations') }} as s
left join pages as p
  on p.from_edition = s.from_edition and p.to_edition = s.to_edition and p.page = s.page
where p.page is null
   or position(s.to_printed in p.text) = 0
   or not exists (
       select 1 from pages as q
       where q.from_edition = s.from_edition and q.to_edition = s.to_edition and q.page <= s.page
         and position(s.from_printed in q.text) > 0
   )
union all
select from_edition, from_hs6, to_hs6, 'codes are not the digits printed'
from {{ ref('hs_correlations') }}
where (from_hs6 <> replace(from_printed, '.', '')
       or to_hs6 <> replace(replace(replace(replace(to_printed, 'ex', ''), ' ', ''), '.', ''), ',', ''))
  and coalesce(note, '') not like 'misprinted%'
