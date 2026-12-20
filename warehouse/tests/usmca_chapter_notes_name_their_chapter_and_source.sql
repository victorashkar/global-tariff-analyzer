-- USMCA chapter notes: every row of the seed usmca_chapter_notes names its chapter (61 to 63) in its passage, comes
-- from USTR's Chapter 4 PDF, quotes a note ("Note ...", or for Note 5's second paragraph "For all other apparel"),
-- takes effect entry into force (July 1, 2020) plus its months, and, when it names a material, says what the material
-- must be (needs) and what it is (asks_for). A note printed under a subheading applies to goods of its own chapter
-- only. Rows returned fail.
select key, 'passage does not name its chapter' as problem
from {{ ref('usmca_chapter_notes') }}
where passage != 'Annex 4-B, Section B, Chapter ' || chapter
union all
select key, 'not from the stored USTR Chapter 4 PDF'
from {{ ref('usmca_chapter_notes') }}
where source_url != 'https://ustr.gov/sites/default/files/files/agreements/FTA/USMCA/Text/04%20Rules%20of%20Origin.pdf'
union all
select key, 'chapter not 61 to 63'
from {{ ref('usmca_chapter_notes') }}
where chapter not in ('61', '62', '63')
union all
select key, 'quote does not start as a note'
from {{ ref('usmca_chapter_notes') }}
where not (quote like 'Note%' or quote like 'For all other apparel%')
union all
select key, 'effective date is not entry into force plus its months'
from {{ ref('usmca_chapter_notes') }}
where effective_from != cast({{ dbt.dateadd('month', 'months_after', "cast('2020-07-01' as date)") }} as date)
union all
select key, 'a note naming a material without what it must be'
from {{ ref('usmca_chapter_notes') }}
where kind in ('fabric', 'sewing_thread', 'pocket_bag') and (needs = 'none' or coalesce(asks_for, '') = '')
union all
select key, 'printed for goods of another chapter'
from {{ ref('usmca_chapter_notes') }}
where applies_to is not null and applies_to != '' and substr(applies_to, 1, 2) != chapter
