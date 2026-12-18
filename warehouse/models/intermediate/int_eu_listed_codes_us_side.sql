-- Per notice, EU member and 6-digit code the notice lists, how much of the code the listed lines hold on the US side:
-- in US exports to the member by 8-digit Schedule B line (stg_census_exports_sb8), each line put on the CN lines its
-- goods can fall in (the seed schedule_b_cn_lines). A Schedule B line is
--
--   listed        when every CN line its goods can fall in is printed by the notice
--   not listed    when none is
--   undecided     when its goods can fall in printed and unprinted lines: Schedule B cannot split it, so it counts
--                 whole, as the 6-digit match counts a code (Germany's 9001.10: Schedule B has one line for the code)
--
-- A code the seed does not hold is one the notice prints every CN line of (or one with a single CN line), so each of
-- its Schedule B lines is listed. Columns:
--
--   lines, listed_lines, undecided_lines   the code's Schedule B lines with exports, and of them those listed and
--                                          undecided
--   exports_usd, listed_usd, undecided_usd their dollars (Census, FOB)
--   listed_share                           (listed_usd + undecided_usd) / exports_usd
--
-- Only codes with Census exports above 0 have a row: the mart counts a listed code without one whole.
with printed as (
    select distinct symbol, code as cn8
    from {{ ref('stg_wto_notice_lines') }}
),

listed_codes as (
    select distinct symbol, member, hs6
    from {{ ref('stg_wto_notice_lines') }}
),

verdicts as (
    select
        c.symbol,
        s.sb8,
        count(*) as cn_lines,
        count(p.cn8) as printed_lines
    from listed_codes as c
    join {{ ref('schedule_b_cn_lines') }} as s on s.hs6 = c.hs6
    left join printed as p on p.symbol = c.symbol and p.cn8 = s.cn8
    group by c.symbol, s.sb8
),

lines as (
    select
        c.symbol, c.member, m.iso3 as partner, l.year, l.hs6, l.sb8, l.value_usd,
        case when v.sb8 is null or v.printed_lines = v.cn_lines then 'listed'
             when v.printed_lines = 0 then 'not listed'
             else 'undecided' end as verdict
    from listed_codes as c
    join {{ ref('notifying_members') }} as m on m.member = c.member
    join {{ ref('stg_census_exports_sb8') }} as l on l.partner = m.iso3 and l.hs6 = c.hs6
    left join verdicts as v on v.symbol = c.symbol and v.sb8 = l.sb8
    where l.value_usd > 0
)

select
    symbol,
    member,
    partner,
    year,
    hs6,
    count(*) as lines,
    count(case when verdict = 'listed' then 1 end) as listed_lines,
    count(case when verdict = 'undecided' then 1 end) as undecided_lines,
    sum(value_usd) as exports_usd,
    sum(case when verdict = 'listed' then value_usd else 0 end) as listed_usd,
    sum(case when verdict = 'undecided' then value_usd else 0 end) as undecided_usd,
    cast(sum(case when verdict <> 'not listed' then value_usd else 0 end) as double) / sum(value_usd) as listed_share
from lines
group by symbol, member, partner, year, hs6
