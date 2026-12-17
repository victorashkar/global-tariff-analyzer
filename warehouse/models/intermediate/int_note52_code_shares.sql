-- For Canada and Mexico, the share of each 6-digit code's trade that the unconditional lists of US note 52
-- (stg_note52_lists) take out of the partner's country-wide heading, by the rule of the covered shares the
-- diversion pages read (tariffatlas/sql/exempt_trade.sql and the Spark jobs covered_shares.py and
-- covered_shares_hts10.py), each row marked by its basis:
--
--   '10-digit lines'  in every chapter where Census gives the code's lines over the latest 12 months
--                     (int_note52_line_shares, from the monthly files by 10-digit number of chapters 01 to 97): the
--                     dollars of its listed lines over the dollars of all its lines, wherever those add up to more
--                     than $0; a line is listed when an entry of 2, 4, 6 or 8 digits is a prefix of its number or an
--                     entry of 10 digits is its number (single_line_usd: the dollars listed by such an entry alone);
--   'even split'      elsewhere: the code's trade split evenly over its 8-digit subheadings in chapters 1 to 97.
--
-- even_listed_share keeps the even split beside the line share for every code. In it,
--   a subheading is listed when an entry of 2, 4, 6 or 8 digits lifting the partner's heading is one of its prefixes;
--   an entry of 10 digits is left out (by code it frees an unknown part of a subheading);
--   a code with no subheading in the schedule counts as unlisted.
--
-- Using the same rule as the covered share matters: the pages take the share meeting the USMCA condition off the
-- trade the covered share leaves, and the two must be measured on the same lists. int_usmca_scopes takes a code's
-- 'note52' part off by this listed_share, and a line of the 13 chapters read by line by int_usmca_hts10_lines' mark.
--
-- The partner's heading is the country-wide heading of note 52(a) (9903.05.20 to 9903.05.84) naming it:
-- 9903.05.29 for Canada and 9903.05.55 for Mexico.
with partners as (
    select distinct partner from {{ ref('stg_census_imports') }}
),

partner_headings as (
    select p.partner, h.htsno as heading
    from partners as p
    join {{ ref('stg_headings') }} as h
      on h.htsno between '9903.05.20' and '9903.05.84' and {{ has_word('h.countries', 'p.partner') }}
),

codes as (
    select distinct partner, hs6 from {{ ref('stg_census_imports') }}
),

subheadings as (
    select distinct substr(t.code, 1, 8) as sub8, substr(t.code, 1, 6) as hs6
    from {{ ref('stg_tariff_lines') }} as t
    where substr(t.code, 1, 6) in (select hs6 from codes)
),

prefixes as (
    select sub8, substr(sub8, 1, 2) as prefix from subheadings
    union all select sub8, substr(sub8, 1, 4) from subheadings
    union all select sub8, substr(sub8, 1, 6) from subheadings
    union all select sub8, sub8 from subheadings
),

listed as (
    select distinct ph.partner, p.sub8
    from prefixes as p
    join {{ ref('stg_note52_lists') }} as l on l.digits <= 8 and l.hts_prefix = p.prefix
    join partner_headings as ph on {{ has_word('l.lifts', 'ph.heading') }}
),

per_code as (
    select
        c.partner, c.hs6,
        count(s.sub8) as subheadings,
        count(l.sub8) as listed_subheadings
    from codes as c
    left join subheadings as s on s.hs6 = c.hs6
    left join listed as l on l.partner = c.partner and l.sub8 = s.sub8
    group by c.partner, c.hs6
),

by_line as (
    select
        partner, hs6,
        count(*) as lines,
        sum(value_usd) as line_usd,
        sum(case when on_note52 then value_usd else 0 end) as line_listed_usd,
        sum(case when single_line then value_usd else 0 end) as single_line_usd
    from {{ ref('int_note52_line_shares') }}
    group by partner, hs6
),

shares as (
    select
        c.partner,
        ph.heading,
        c.hs6,
        c.subheadings,
        c.listed_subheadings,
        case when c.subheadings > 0 then 1.0 * c.listed_subheadings / c.subheadings else 0.0 end as even_listed_share,
        coalesce(b.lines, 0) as lines,
        coalesce(b.line_usd, 0) as line_usd,
        coalesce(b.line_listed_usd, 0) as line_listed_usd,
        coalesce(b.single_line_usd, 0) as single_line_usd,
        case when b.line_usd > 0 then b.line_listed_usd / b.line_usd end as line_listed_share
    from per_code as c
    join partner_headings as ph on ph.partner = c.partner
    left join by_line as b on b.partner = c.partner and b.hs6 = c.hs6
)

select
    *,
    case when line_listed_share is not null then '10-digit lines' else 'even split' end as basis,
    coalesce(line_listed_share, even_listed_share) as listed_share
from shares
