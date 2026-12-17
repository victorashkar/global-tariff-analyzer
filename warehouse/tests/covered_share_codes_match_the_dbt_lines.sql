-- The Spark step covered_shares_hts10 and the dbt model int_note52_code_shares measure note 52's lists on the same
-- 10-digit lines of the same 12 months: every code Spark measured by line is measured by line here too, with the same
-- dollars of lines and of listed lines (within a cent) and the same listed share (within 1e-9), and the same even split
-- for every code both hold. Rows returned fail.
select s.partner, s.hs6, s.basis, n.basis as dbt_basis, s.line_usd, n.line_usd as dbt_line_usd,
       s.line_listed_share, n.line_listed_share as dbt_line_listed_share
from {{ ref('stg_covered_share_codes') }} as s
left join {{ ref('int_note52_code_shares') }} as n on n.partner = s.partner and n.hs6 = s.hs6
where (s.basis = '10-digit lines' and (n.partner is null or n.basis <> s.basis
                                       or abs(n.line_usd - s.line_usd) > 0.01
                                       or abs(n.line_listed_usd - s.line_listed_usd) > 0.01
                                       or abs(n.line_listed_share - s.line_listed_share) > 1e-9))
   or (n.partner is not null and n.subheadings > 0 and abs(n.even_listed_share - s.even_listed_share) > 1e-9)
   or (n.partner is not null and n.basis = '10-digit lines' and s.basis <> n.basis and s.imports_usd > 0)
