-- Every line the EU enacted against US goods matches a line a stored WTO notice of the EU lists (same CN code of 8
-- digits) or is listed as new in the seed enacted_lines_new, with its reason; and every line the seed lists is really
-- enacted and really on no stored notice, so the seed cannot hide a match or keep a line a refresh dropped. The seed
-- is read for the annexes stored only, so a hand-made refresh with a few lines (tests/test_warehouse.py) is checked
-- on its own annexes. Any row is a failure.
with enacted as (
    select distinct member, act, annex, code from {{ ref('stg_enacted_lines') }}
),

notified as (
    select distinct member, code from {{ ref('stg_wto_notice_lines') }}
),

listed as (
    select n.act, n.annex, n.code
    from {{ ref('enacted_lines_new') }} as n
    where exists (select 1 from enacted as e where e.act = n.act and e.annex = n.annex)
)

select 'enacted, not notified and not listed as new' as problem, e.act, e.annex, e.code
from enacted as e
left join notified as n on n.member = e.member and n.code = e.code
left join listed as l on l.act = e.act and l.annex = e.annex and l.code = e.code
where n.code is null and l.code is null

union all

select 'listed as new but notified' as problem, l.act, l.annex, l.code
from listed as l
join enacted as e on e.act = l.act and e.annex = l.annex and e.code = l.code
join notified as n on n.member = e.member and n.code = e.code

union all

select 'listed as new but not enacted' as problem, l.act, l.annex, l.code
from listed as l
left join enacted as e on e.act = l.act and e.annex = l.annex and e.code = l.code
where e.code is null
