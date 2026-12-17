{{ config(materialized='table') }}
-- For Canada and Mexico, each 10-digit line of the chapters of the var usmca_line_chapters over the latest 12 months
-- usmca_claims_monthly_hts10 holds (the window the scenarios read the USMCA claims over), its dollars, whether note
-- 52's unconditional lists take it out of the partner's country-wide heading (on_note52 of int_usmca_hts10_lines, the
-- mark the claims' scope 'note52' reads), and its share of its 6-digit code's trade:
--
--   line_share = the line's dollars / the dollars of every line of its code   (null where the code's lines add up
--                                                                              to $0 or less)
--
-- int_note52_code_shares adds the shares of the listed lines up to the code's listed share, in place of the even split
-- over its subheadings, so that the trade the USMCA condition applies to is measured line by line where the claims on
-- it are. The Spark step covered_shares_hts10 gives the same shares from the same files
-- (data/comtrade/covered_share_codes.csv; tests/covered_share_codes_match_the_dbt_lines.sql). The test
-- note52_line_shares_add_up_to_code_trade holds every code's lines to its trade in the 6-digit files of the same
-- months, to the dollar, and their shares to 1.
with latest as (
    select max({{ month_start('year', 'month') }}) as last_month from {{ ref('usmca_claims_monthly_hts10') }}
),

months as (
    select m.year, m.month, {{ months_apart(month_start('m.year', 'm.month'), 'l.last_month') }} as months_back
    from (select distinct year, month from {{ ref('usmca_claims_monthly_hts10') }}) as m
    cross join latest as l
),

window_months as (
    select year, month from months where months_back < 12
),

lines as (
    select c.partner, c.hs6, c.hts10, sum(c.imports_usd) as value_usd
    from {{ ref('usmca_claims_monthly_hts10') }} as c
    join window_months as w on w.year = c.year and w.month = c.month
    group by c.partner, c.hs6, c.hts10
),

partner_headings as (
    select p.partner, h.htsno as heading
    from (select distinct partner from lines) as p
    join {{ ref('stg_headings') }} as h
      on h.htsno between '9903.05.20' and '9903.05.84' and {{ has_word('h.countries', 'p.partner') }}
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
    m.on_note52,
    case when c.code_usd > 0 then c.value_usd / c.code_usd end as line_share,
    (select min(year * 100 + month) from window_months) as first_month,
    (select max(year * 100 + month) from window_months) as last_month
from coded as c
join partner_headings as ph on ph.partner = c.partner
join {{ ref('int_usmca_hts10_lines') }} as m on m.partner = c.partner and m.hts10 = c.hts10
