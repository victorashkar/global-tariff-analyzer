-- Every amended way of the seed fta_rule_amendments rests on the documents stored in data/fta_origin/amendments.jsonl:
-- each quote of fta_rule_amendment_quotes is found word for word on the page of the document it names, with the same
-- document number and citation; every amendment has the quotes of each step (the article that allows a revision,
-- the proclamation that made it, the new words, the date) and its amended words are those Annex VI prints and
-- General Note 33 prints today; the effective date is written in the quote that sets it. The amended way must be a
-- stored row of fta_origin_rules (same agreement, rule, way, range and printed words), so the origin page changes a
-- rule that exists; and USTR's annex as stored must still print the old words (otherwise the seed is out of date).
-- Rows returned fail.
with pages as (
    select * from {{ ref('stg_fta_amendment_texts') }}
),

quotes as (
    select * from {{ ref('fta_rule_amendment_quotes') }}
),

amendments as (
    select * from {{ ref('fta_rule_amendments') }}
),

roles as (
    select role from (values ('agreement'), ('supersedes'), ('agreed'), ('proclaimed'), ('proclaimed_date'),
                             ('rule_text'), ('effective_when'), ('effective_date'), ('schedule_today')) as r(role)
)

select q.amendment, q.role, 'quote not on its stored page' as problem
from quotes as q
left join pages as p
    on p.source = q.source and p.page = q.page and p.document_number = q.document_number and p.citation = q.citation
where p.source is null or position(q.quote in p.flat_text) = 0
union all
select a.amendment, r.role, 'a step without its quote'
from amendments as a
cross join roles as r
left join quotes as q on q.amendment = a.amendment and q.role = r.role
where q.role is null
union all
select a.amendment, q.role, 'the amended words are not the words quoted'
from amendments as a
inner join quotes as q on q.amendment = a.amendment and q.role in ('rule_text', 'schedule_today')
where position(a.amended_way_text in q.quote) = 0
union all
select a.amendment, q.role, 'the effective date is not the date the quote gives'
from amendments as a
inner join quotes as q on q.amendment = a.amendment and q.role = 'effective_date'
where position({{ month_day_year('a.effective_on') }} in q.quote) = 0
union all
select a.amendment, 'printed', 'no stored rule row with the same number, way, range and words'
from amendments as a
left join {{ ref('fta_origin_rules') }} as s
    on s.agreement = a.agreement and s.rule = a.rule and s.way = a.way and s.first = a.first and s.last = a.last
   and s.passage = a.passage and s.way_text = a.printed_way_text
where s.rule is null
union all
select a.amendment, 'printed', 'USTR''s annex as stored no longer prints the old words'
from amendments as a
left join {{ ref('stg_fta_origin_texts') }} as t on t.agreement = a.agreement and t.passage = a.passage
where t.passage is null or position(a.printed_way_text in t.flat_text) = 0
