-- For Canada and Mexico, the share of each 6-digit code's trade that the unconditional lists of US note 52
-- (stg_note52_lists) take out of the partner's country-wide heading, by the rule of the covered shares the
-- diversion pages read (tariffatlas/sql/exempt_trade.sql and the Spark job covered_shares.py):
--
--   a code's trade is split evenly over its 8-digit subheadings in chapters 1 to 97;
--   a subheading is listed when an entry of 2, 4, 6 or 8 digits lifting the partner's heading is one of its prefixes;
--   an entry of 10 digits frees only part of a subheading and is left out, since trade is known by 6-digit code;
--   a code with no subheading in the schedule counts as unlisted.
--
-- Using the same rule as the covered share matters: the pages take the share meeting the USMCA condition off the
-- trade the covered share leaves, and the two must be measured on the same lists.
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
)

select
    c.partner,
    ph.heading,
    c.hs6,
    c.subheadings,
    c.listed_subheadings,
    case when c.subheadings > 0 then 1.0 * c.listed_subheadings / c.subheadings else 0.0 end as listed_share
from per_code as c
join partner_headings as ph on ph.partner = c.partner
