-- Every US line of Section C the seed section_c_concordance follows ends on at least one line of today's stored
-- schedule (data/hts/chapters.jsonl, an 8-digit subheading), and every line it ends on is one. Rows returned fail:
-- a Section C line with no live line, or an end line the schedule no longer has.
with ends as (
    select c.section_c_line, c.today_line, t.code is not null as live
    from {{ ref('stg_section_c_concordance') }} as c
    left join {{ ref('stg_tariff_lines') }} as t on t.code = c.today_line and t.digits = 8
),

lines as (
    select distinct replace(section_c_line, '.', '') as section_c_line
    from {{ ref('section_c_concordance') }}
)

select l.section_c_line, e.today_line, 'no live line' as problem
from lines as l
left join ends as e on e.section_c_line = l.section_c_line and e.live
where e.section_c_line is null
union all
select section_c_line, today_line, 'not a line of today''s schedule' as problem
from ends
where not live
