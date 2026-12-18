-- Every yarn rule the origin page used to trace a bought-in yarn to its supplier's fibers (the seed
-- yarn_supplier_traces, written by scripts/yarn_traces.py from the app's own finding) is a stored rule row of
-- fta_origin_rules: the same agreement, rule number and way, with the same printed range and the same words. The
-- rule must hold the yarn's code, be the narrowest stored rule that does (as origin_rules_for_code.sql picks it), be
-- a rule of the yarn chapters 50 to 55 read into a test with the same stage (fiber forward), and a yarn none of
-- whose fibers was formed outside the Parties must have been found originating. Rows returned fail.
with traces as (
    select * from {{ ref('yarn_supplier_traces') }}
),

stored as (
    select * from {{ ref('fta_origin_rules') }}
)

select t.trace_case, t.yarn_code, 'no stored rule row with the same number, way, range and words' as problem
from traces as t
left join stored as s
    on s.agreement = t.agreement and s.rule = t.rule and s.way = t.way
   and s.first = t.rule_first and s.last = t.rule_last
   and s.rule_text = t.rule_text and s.way_text = t.way_text
where s.rule is null
union all
select trace_case, yarn_code, 'the rule does not hold the yarn''s code'
from traces
where substr(yarn_code, 1, length(rule_first)) not between rule_first and rule_last
union all
select t.trace_case, t.yarn_code, 'a narrower stored rule holds the yarn''s code'
from traces as t
inner join stored as s
    on s.agreement = t.agreement
   and substr(t.yarn_code, 1, length(s.first)) between s.first and s.last
   and length(s.first) > length(t.rule_first)
union all
select t.trace_case, t.yarn_code, 'not a rule of the yarn chapters read into a test'
from traces as t
inner join stored as s on s.agreement = t.agreement and s.rule = t.rule and s.way = t.way
where s.chapter not between '50' and '55' or s.parsed != 1 or coalesce(s.forward, '') != coalesce(t.forward, '')
union all
select trace_case, yarn_code, 'a yarn spun from no outside fiber found non-originating'
from traces
where coalesce(fibers_outside, '') = '' and originating = 0
