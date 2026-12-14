-- Every pair of a conditional list quotes the stored chapter 99 text word for word: with quote_place 'note', the
-- quote must be in the sentences stored for the conditional list (stg_lists: the sentence introducing it and the
-- condition narrowing it, read from the chapter 99 PDF by sources/list_notes.py); with a heading number, in that
-- heading's own text (stg_headings.description). A pair of a heading the stored schedule does not hold (a test build of
-- one list) is left to every_conditional_heading_has_one_pair. Rows returned fail.
select p.heading, p.quote_place
from {{ ref('condition_pairs') }} as p
left join {{ ref('stg_lists') }} as l on l.heading = p.heading
left join {{ ref('stg_headings') }} as h on h.htsno = p.quote_place
where p.heading in (select htsno from {{ ref('stg_headings') }})
  and ((p.quote_place = 'note' and (l.heading is null or position(p.quote in l.quote || ' ' || l.condition) = 0))
   or (p.quote_place <> 'note' and (h.htsno is null or position(p.quote in h.description) = 0)))
