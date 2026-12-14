-- Each US line of USMCA Annex 4-B Section C that is no longer a line of the schedule, followed through the steps of
-- the seed section_c_concordance to the lines it ends on today: one row per Section C line and line of today, with
-- the path (each step's revision and effective date) and what the steps did. A step is a split when its old line
-- went to more than one new line in the same step, a merge when its new line took in more than one old line of the
-- seed; a step that is neither is a renumbering. share says which goods of the old line took the line of today,
-- holds_more what else that line holds (the item then covers part of it only). Lines are digits, as in
-- stg_tariff_lines.
with recursive steps as (
    select
        section_c_line,
        step,
        replace(from_line, '.', '') as from_line,
        replace(to_line, '.', '') as to_line,
        from_line as from_printed,
        to_line as to_printed,
        effective,
        source,
        record,
        share,
        to_holds_more,
        case
            when count(*) over (partition by section_c_line, step, from_line) > 1
             and count(*) over (partition by to_line) > 1 then 'split and merged'
            when count(*) over (partition by section_c_line, step, from_line) > 1 then 'split'
            when count(*) over (partition by to_line) > 1 then 'merged'
            else 'renumbered'
        end as change
    from {{ ref('section_c_concordance') }}
),

walk as (
    select
        section_c_line,
        step,
        to_line as line,
        to_printed as printed,
        cast(from_printed || ' > ' || to_printed || ' (' || source || ', ' || cast(effective as varchar) || ', '
             || change || ')' as varchar) as path,
        cast(change as varchar) as changes,
        cast(share as varchar) as share,
        cast(to_holds_more as varchar) as holds_more
    from steps
    where step = 1 and from_printed = section_c_line
    union all
    select
        w.section_c_line,
        s.step,
        s.to_line,
        s.to_printed,
        cast(w.path || ' > ' || s.to_printed || ' (' || s.source || ', ' || cast(s.effective as varchar) || ', '
             || s.change || ')' as varchar),
        cast(w.changes || ', ' || s.change as varchar),
        cast(case when s.share = '' or s.share is null then w.share else s.share end as varchar),
        cast(s.to_holds_more as varchar)
    from walk as w
    inner join steps as s
        on s.section_c_line = w.section_c_line and s.from_line = w.line and s.step = w.step + 1
)

select
    replace(w.section_c_line, '.', '') as section_c_line,
    w.section_c_line as section_c_printed,
    w.line as today_line,
    w.printed as today_printed,
    w.step as steps,
    w.path,
    w.changes,
    coalesce(w.share, '') as share,
    coalesce(w.holds_more, '') as holds_more
from walk as w
where not exists (
    select 1 from steps as s
    where s.section_c_line = w.section_c_line and s.from_line = w.line and s.step = w.step + 1
)
