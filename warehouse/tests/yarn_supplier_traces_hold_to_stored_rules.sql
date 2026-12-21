-- Every yarn or fabric rule the origin page used to trace a bought-in yarn to its supplier's fibers, or a bought-in
-- fabric to its supplier's yarns (the seed yarn_supplier_traces, written by scripts/yarn_traces.py from the app's own
-- finding), is a stored rule row of fta_origin_rules: the same agreement, rule number and way, with the same printed
-- range and the same words. The rule must hold the code, be the narrowest stored rule that does (as
-- origin_rules_for_code.sql picks it), be a rule read into a test with the same stage (fiber or yarn forward) of the
-- yarn chapters 50 to 55 for a yarn and of the fabric chapters 50 to 60 for a fabric; a yarn traced under a fabric
-- must have a row of that fabric in the same case; and a yarn or fabric none of whose materials was found
-- non-originating must have been found originating. Rows returned fail.
with traces as (
    select * from {{ ref('yarn_supplier_traces') }}
),

stored as (
    select * from {{ ref('fta_origin_rules') }}
)

select t.trace_case, t.code, 'no stored rule row with the same number, way, range and words' as problem
from traces as t
left join stored as s
    on s.agreement = t.agreement and s.rule = t.rule and s.way = t.way
   and s.first = t.rule_first and s.last = t.rule_last
   and s.rule_text = t.rule_text and s.way_text = t.way_text
where s.rule is null
union all
select trace_case, code, 'the rule does not hold the code'
from traces
where substr(code, 1, length(rule_first)) not between rule_first and rule_last
union all
select t.trace_case, t.code, 'a narrower stored rule holds the code'
from traces as t
inner join stored as s
    on s.agreement = t.agreement
   and substr(t.code, 1, length(s.first)) between s.first and s.last
   and length(s.first) > length(t.rule_first)
union all
select t.trace_case, t.code, 'not a rule of the yarn chapters read into a test'
from traces as t
inner join stored as s on s.agreement = t.agreement and s.rule = t.rule and s.way = t.way
where t.stage = 'yarn'
  and (s.chapter not between '50' and '55' or s.parsed != 1 or coalesce(s.forward, '') != coalesce(t.forward, ''))
union all
select t.trace_case, t.code, 'not a rule of the fabric chapters read into a test'
from traces as t
inner join stored as s on s.agreement = t.agreement and s.rule = t.rule and s.way = t.way
where t.stage = 'fabric'
  and (s.chapter not between '50' and '60' or s.parsed != 1 or coalesce(s.forward, '') != coalesce(t.forward, '')
       or s.forward not in ('fiber', 'yarn'))
union all
select t.trace_case, t.code, 'a yarn traced under a fabric the case does not trace'
from traces as t
left join traces as f
    on f.trace_case = t.trace_case and f.stage = 'fabric' and f.code = t.of_fabric
where coalesce(t.of_fabric, '') != '' and f.code is null
union all
select trace_case, code, 'traced from no non-originating material, found non-originating'
from traces
where coalesce(materials_outside, '') = '' and originating = 0
