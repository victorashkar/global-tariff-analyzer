-- KORUS short supply and sets: every provision of the seed korus_textile_provisions (Section XI's Rules 1 to 3,
-- Annex 4-B, the Note of Appendix 4-B-1, Article 4.2.8 and ITA's statement that Annex 4-B ceased to apply, and CAFTA-DR's
-- Article 3.25.9 on sets) and every
-- row of the seed korus_short_supply (Appendix 4-B-1, one row per entry, or the list's own words when it prints none)
-- is found word for word in the stored passage it names. A list row without an entry must quote "No items.", and a
-- row with an entry must give its codes. Rows returned fail.
with texts as (
    select agreement, passage, flat_text
    from {{ ref('stg_fta_origin_texts') }}
    where agreement in ('KORUS', 'CAFTA-DR')
)

select p.key as what, 'provision not in its passage' as problem
from {{ ref('korus_textile_provisions') }} as p
left join texts as t on t.agreement = p.agreement and t.passage = p.passage
where t.passage is null or position(p.quote in t.flat_text) = 0
union all
select s.party || ' entry ' || cast(s.entry as varchar), 'Appendix 4-B-1 row not in the stored Appendix'
from {{ ref('korus_short_supply') }} as s
left join texts as t on t.agreement = 'KORUS' and t.passage = s.passage
where t.passage is null or position(s.quote in t.flat_text) = 0
union all
select party || ' entry 0', 'a list row without an entry that does not say No items.'
from {{ ref('korus_short_supply') }}
where entry = 0 and quote != list_heading || ' No items.'
union all
select party || ' entry ' || cast(entry as varchar), 'an entry without codes'
from {{ ref('korus_short_supply') }}
where entry > 0 and coalesce(hs_codes, '') = ''
