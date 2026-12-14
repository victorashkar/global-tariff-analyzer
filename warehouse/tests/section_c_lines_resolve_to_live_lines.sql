-- Every US line of Section C the seed section_c_concordance follows ends on at least one line of today's stored
-- schedule (data/hts/chapters.jsonl, an 8-digit subheading, printed alone or with its statistical suffixes), and every line it ends on is one. Rows returned fail:
-- a Section C line with no live line, or an end line the schedule no longer has.
--
-- Only a whole schedule is judged: one with a line in each of the 96 chapters of 01 to 97 (77 is reserved), as the
-- committed one has. The tests' hand-made refreshes store a few lines and are not a schedule the concordance can be
-- held to; tests/test_section_c_concordance.py also checks every end line against the committed schedule.
with whole as (
    select count(distinct substr(code, 1, 2)) >= 96 as judged
    from {{ ref('stg_tariff_lines') }}
),

lines_of_today as (
    -- An 8-digit line with one statistical suffix is printed with 10 digits only (1901.10.11.00).
    select distinct substr(code, 1, 8) as line
    from {{ ref('stg_tariff_lines') }}
),

ends as (
    select c.section_c_line, c.today_line, t.line is not null as live
    from {{ ref('stg_section_c_concordance') }} as c
    left join lines_of_today as t on t.line = c.today_line
),

lines as (
    select distinct replace(section_c_line, '.', '') as section_c_line
    from {{ ref('section_c_concordance') }}
)

select l.section_c_line, cast(null as varchar) as today_line, 'no live line' as problem
from lines as l, whole as w
where w.judged and not exists (select 1 from ends as e where e.section_c_line = l.section_c_line and e.live)
union all
select e.section_c_line, e.today_line, 'not a line of today''s schedule' as problem
from ends as e, whole as w
where w.judged and not e.live
