-- The pieces a 6-digit code's trade is split into, and which of them each list names. Trade is known by
-- 6-digit code; the lists name codes of 4, 6, 8 or 10 digits. As in the covered shares of notes 50 and 52
-- (tariffatlas/sql/exempt_trade.sql), a 6-digit code's trade is split evenly over its 8-digit subheadings, and
-- a subheading's evenly over its 10-digit statistical lines. The smallest piece is a unit:
--
--   a statistical line         of a subheading that has them   weight 1 / (subheadings of the code * its lines)
--   a subheading               that has no statistical line    weight 1 / subheadings of the code
--   the 6-digit code itself    when it has no subheading in chapters 1 to 97                       weight 1
--
-- The weights of one code add up to 1. A list names a unit when one of its entries of 2, 4, 6 or 8 digits is a
-- prefix of the unit's subheading (every line of it), when an entry of 10 digits is the unit, or, for a code
-- with no subheading, when an entry of 2, 4 or 6 digits is its prefix. One row per heading and unit it names.
--
-- A list whose note leaves out the codes of other lists (note 38(j): certified truck parts are not "articles
-- classifiable in the provisions of subdivision (i) of this note" nor of note 33(g); stg_lists.excludes) does
-- not name the units those lists name.
--
-- A code's share on one list is the sum of the weights the list names (scenario_list_coverage); on two lists
-- at once, the sum of the weights both name (list_pair_overlap). Because two lists are compared unit by unit,
-- a subheading one list names whole and the other names in part overlaps on exactly the lines the second names.
-- The codes split are those of the trade by code (UN Comtrade) and of the Census imports from Canada and Mexico,
-- whose claimed dollars usmca_claimed_share takes off each list on the same split.
with traded_codes as (
    select hs6 from {{ ref('stg_code_trade') }}
    union
    select hs6 from {{ ref('stg_census_imports') }}
),

-- A subheading is any 8-digit prefix of a line of 8 or 10 digits: the schedule prints a subheading with a single
-- statistical line as that line alone ("8101.94.00.00", no row "8101.94.00"), as tariffatlas/sql/exempt_trade.sql
-- also reads it. (Until December 2026 only rows of 8 digits counted, which left 8,052 such subheadings out.)
subheadings as (
    select distinct substr(t.code, 1, 8) as sub8, substr(t.code, 1, 6) as hs6
    from {{ ref('stg_tariff_lines') }} as t
    join traded_codes as c on c.hs6 = substr(t.code, 1, 6)
),

subheading_counts as (
    select hs6, count(*) as subheadings from subheadings group by hs6
),

statistical as (
    select s.sub8, t.code as stat10
    from subheadings as s
    join {{ ref('stg_tariff_lines') }} as t on t.digits = 10 and substr(t.code, 1, 8) = s.sub8
),

line_counts as (
    select sub8, count(*) as lines from statistical group by sub8
),

units as (
    select s.hs6, s.sub8, st.stat10 as unit, 1.0 / (c.subheadings * n.lines) as weight
    from subheadings as s
    join subheading_counts as c on c.hs6 = s.hs6
    join line_counts as n on n.sub8 = s.sub8
    join statistical as st on st.sub8 = s.sub8
    union all
    select s.hs6, s.sub8, s.sub8, 1.0 / c.subheadings
    from subheadings as s
    join subheading_counts as c on c.hs6 = s.hs6
    where s.sub8 not in (select sub8 from line_counts)
    union all
    select c.hs6, null, c.hs6, 1.0
    from traded_codes as c
    where c.hs6 not in (select hs6 from subheadings)
),

-- Every prefix a list entry of 2, 4, 6 or 8 digits could have, written out so that the join is on equality.
sub_prefixes as (
    select sub8, substr(sub8, 1, 2) as prefix from subheadings
    union all select sub8, substr(sub8, 1, 4) from subheadings
    union all select sub8, substr(sub8, 1, 6) from subheadings
    union all select sub8, sub8 from subheadings
),

named_whole as (
    select distinct c.heading, p.sub8
    from sub_prefixes as p
    join {{ ref('stg_list_codes') }} as c on c.hts_prefix = p.prefix
),

named as (
    select w.heading, u.hs6, u.sub8, u.unit, u.weight
    from units as u
    join named_whole as w on w.sub8 = u.sub8
    union
    select c.heading, u.hs6, u.sub8, u.unit, u.weight
    from units as u
    join {{ ref('stg_list_codes') }} as c on c.digits = 10 and c.hts_prefix = u.unit
    union
    select c.heading, u.hs6, u.sub8, u.unit, u.weight
    from units as u
    join {{ ref('stg_list_codes') }} as c on c.digits <= 6 and c.hts_prefix = substr(u.hs6, 1, c.digits)
    where u.sub8 is null
),

left_out as (
    select l.heading, e.unit
    from {{ ref('stg_lists') }} as l
    join named as e on {{ has_word('l.excludes', 'e.heading') }}
    where l.excludes <> ''
)

select n.heading, n.hs6, n.sub8, n.unit, n.weight
from named as n
where not exists (select 1 from left_out as o where o.heading = n.heading and o.unit = n.unit)
