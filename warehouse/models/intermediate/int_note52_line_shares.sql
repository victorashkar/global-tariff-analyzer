{{ config(materialized='table') }}
-- For Canada and Mexico, each 10-digit line of every chapter (01 to 97) over the latest 12 months
-- stg_census_imports_hts10_all holds (the window the scenarios read the USMCA claims over), its dollars, whether note
-- 52's unconditional lists take it out of the partner's country-wide heading, and its share of its 6-digit code's
-- trade:
--
--   on_note52   an entry lifting the partner's heading is the first 2, 4, 6 or 8 digits of the line's number, or the
--               whole 10-digit number (the eight entries of note 52 that name one statistical line, such as
--               1205.10.0010, low erucic acid rapeseed, in subdivision (b))
--   single_line on_note52 by a 10-digit entry alone
--   line_share  = the line's dollars / the dollars of every line of its code   (null where the code's lines add up
--                                                                              to $0 or less)
--
-- int_note52_code_shares adds the shares of the listed lines up to the code's listed share, in place of the even split
-- over its subheadings. The claims read the same mark: on_note52 of int_usmca_hts10_lines uses the same rule (the
-- 10-digit entries included), so a single-line entry is taken out of both the covered share and the trade the USMCA
-- condition is measured on. The Spark step covered_shares_hts10 gives the same shares from the same files
-- (data/comtrade/covered_share_codes.csv; tests/covered_share_codes_match_the_dbt_lines.sql). The test
-- note52_line_shares_add_up_to_code_trade holds every code's lines to its trade in the 6-digit files of the same
-- months, to the dollar, and their shares to 1.
with latest as (
    select max({{ month_start('year', 'month') }}) as last_month from {{ ref('stg_census_imports_hts10_all') }}
),

months as (
    select m.year, m.month, {{ months_apart(month_start('m.year', 'm.month'), 'l.last_month') }} as months_back
    from (select distinct year, month from {{ ref('stg_census_imports_hts10_all') }}) as m
    cross join latest as l
),

window_months as (
    select year, month from months where months_back < 12
),

lines as (
    select c.partner, c.hs6, c.hts10, {{ ordered_sum('c.value_usd', 'c.year, c.month, c.program, c.rate_provision') }}
        as value_usd
    from {{ ref('stg_census_imports_hts10_all') }} as c
    join window_months as w on w.year = c.year and w.month = c.month
    group by c.partner, c.hs6, c.hts10
),

partner_headings as (
    select p.partner, h.htsno as heading
    from (select distinct partner from lines) as p
    join {{ ref('stg_headings') }} as h
      on h.htsno between '9903.05.20' and '9903.05.84' and {{ has_word('h.countries', 'p.partner') }}
),

marks as (
    select t.partner, t.hts10,
           max(case when l.digits <= 8 then 1 else 0 end) as by_prefix,
           max(case when l.digits = 10 then 1 else 0 end) as by_line
    from lines as t
    join partner_headings as ph on ph.partner = t.partner
    join {{ ref('stg_note52_lists') }} as l
      on l.digits <= 10 and substr(t.hts10, 1, l.digits) = l.hts_prefix and {{ has_word('l.lifts', 'ph.heading') }}
    group by t.partner, t.hts10
),

coded as (
    select l.*, sum(l.value_usd) over (partition by l.partner, l.hs6) as code_usd
    from lines as l
)

select
    c.partner,
    ph.heading,
    c.hs6,
    c.hts10,
    c.value_usd,
    c.code_usd,
    m.hts10 is not null as on_note52,
    coalesce(m.by_prefix = 0 and m.by_line = 1, false) as single_line,
    case when c.code_usd > 0 then c.value_usd / c.code_usd end as line_share,
    (select min(year * 100 + month) from window_months) as first_month,
    (select max(year * 100 + month) from window_months) as last_month
from coded as c
join partner_headings as ph on ph.partner = c.partner
left join marks as m on m.partner = c.partner and m.hts10 = c.hts10
