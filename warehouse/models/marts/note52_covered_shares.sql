-- For Canada and Mexico, the covered share of each WITS product group over the latest 12 months of Census's 6-digit
-- imports (usmca_claims_monthly, the months of int_note52_line_shares): the share of the group's trade note 52's
-- unconditional lists leave under the partner's country-wide heading (9903.05.29, 9903.05.55), each code taking its
-- listed share from int_note52_code_shares, by 10-digit line where Census gives the code's lines and by the even split
-- elsewhere, with the even split beside it for every group:
--
--   covered_share       = 1 - sum(imports x listed share) / imports
--   even_covered_share  = 1 - sum(imports x even listed share) / imports
--   lines_usd           the group's dollars in codes measured by line (every chapter, wherever Census gives the
--                       code's lines over the window), lines_share the same over imports_usd
--   single_line_usd     the group's dollars on the eight entries of note 52 that name one 10-digit line
--   basis               '10-digit lines' where every dollar of the group was measured by line, 'partly 10-digit
--                       lines' where some were, 'even split' where none was
--
-- It is the Census twin of the rows the Spark step covered_shares_hts10 writes for the two partners into
-- data/comtrade/covered_shares.csv (on Comtrade's trade of the latest year, which the pages read): same codes' shares,
-- other dollars.
with window_months as (
    select distinct first_month, last_month from {{ ref('int_note52_line_shares') }}
),

codes as (
    select c.partner, c.hs6, sum(c.imports_usd) as imports_usd
    from {{ ref('usmca_claims_monthly') }} as c
    cross join window_months as w
    where c.year * 100 + c.month between w.first_month and w.last_month and substr(c.hs6, 1, 2) <= '97'
    group by c.partner, c.hs6
),

shared as (
    select c.partner, c.hs6, n.heading, g.product_group, g.first_chapter, c.imports_usd, n.basis,
           coalesce(n.listed_share, 0) as listed_share, coalesce(n.even_listed_share, 0) as even_listed_share,
           coalesce(n.single_line_usd, 0) as single_line_usd
    from codes as c
    join {{ ref('int_note52_code_shares') }} as n on n.partner = c.partner and n.hs6 = c.hs6
    join {{ ref('wits_groups') }} as g on substr(c.hs6, 1, 2) between g.first_chapter and g.last_chapter
),

groups as (
    select
        partner, heading, product_group, first_chapter,
        {{ ordered_sum('imports_usd', 'hs6') }} as imports_usd,
        {{ ordered_sum('imports_usd * listed_share', 'hs6') }} as listed_usd,
        {{ ordered_sum('imports_usd * even_listed_share', 'hs6') }} as even_listed_usd,
        {{ ordered_sum("case when basis = '10-digit lines' then imports_usd else 0 end", 'hs6') }}
            as lines_usd,
        {{ ordered_sum('single_line_usd', 'hs6') }} as single_line_usd
    from shared
    group by partner, heading, product_group, first_chapter
)

select
    g.partner, g.heading, g.product_group, w.first_month, w.last_month, g.imports_usd, g.listed_usd,
    g.even_listed_usd, g.lines_usd, g.lines_usd / g.imports_usd as lines_share, g.single_line_usd,
    case when g.lines_usd >= g.imports_usd then '10-digit lines'
         when g.lines_usd > 0 then 'partly 10-digit lines'
         else 'even split' end as basis,
    1 - g.listed_usd / g.imports_usd as covered_share,
    1 - g.even_listed_usd / g.imports_usd as even_covered_share
from groups as g
cross join window_months as w
where g.imports_usd > 0
order by g.partner, g.first_chapter
