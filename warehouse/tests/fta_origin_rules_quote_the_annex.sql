-- Every product-specific rule of the seed fta_origin_rules is found word for word in the stored passage it is
-- printed in (KORUS Annex 6-A or CAFTA-DR Annex 4.1, Part II, or Section XI of KORUS Annex 4-A): the rule as printed (rule_text) and each way
-- to qualify (way_text). A way whose words were read into a test also names a change to make or a value content to
-- reach, and a rule's ways are numbered 1 to ways without a gap. Rows returned fail.
with annexes as (
    select agreement, passage, flat_text
    from {{ ref('stg_fta_origin_texts') }}
    where passage like '%Part II' or passage like 'Annex 4-A%'
),

numbered as (
    select agreement, rule, count(*) as rows_found, max(way) as last_way, max(ways) as ways
    from {{ ref('fta_origin_rules') }}
    group by agreement, rule
)

select r.agreement, r.rule, r.way, 'words not in the annex' as problem
from {{ ref('fta_origin_rules') }} as r
left join annexes as a on a.agreement = r.agreement and a.passage = r.passage
where a.agreement is null
   or position(r.way_text in a.flat_text) = 0
   or position(r.rule_text in a.flat_text) = 0
union all
select agreement, rule, way, 'a way read into a test asks for nothing'
from {{ ref('fta_origin_rules') }}
where parsed = 1 and shift is null and also_from is null and within is null
  and rvc_build_up is null and rvc_build_down is null and rvc_net_cost is null
union all
select agreement, rule, way, 'a yarn-forward stage outside chapters 50 to 63'
from {{ ref('fta_origin_rules') }}
where forward is not null and chapter not between '50' and '63'
union all
select agreement, rule, last_way, 'ways not numbered 1 to ways'
from numbered
where rows_found != ways or last_way != ways
