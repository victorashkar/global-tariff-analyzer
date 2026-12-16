-- Each month's USMCA claims of Canada and Mexico by part, the unit int_usmca_scopes gives each scope's kept share
-- of: in a month usmca_claims_monthly_hts10 holds, every 10-digit line of the chapters of the var
-- usmca_line_chapters (line_chapters(): where the car, wood, steel and aluminum derivative and truck lists name
-- lines of 8 and 10 digits; part = hts10),
-- and every 6-digit code of the other chapters (part = hs6) from usmca_claims_monthly; in a month it does not
-- hold, every code (part = hs6). The lines of a month add up to its codes in those chapters to the dollar (the test
-- usmca_claims_hts10_add_up_to_hs6), so the parts of a month hold each of its dollars once. usmca_claimed_share,
-- usmca_claimed_share_recent and int_usmca_claims_by_month read this in place of usmca_claims_monthly.
with line_months as (
    select distinct year, month from {{ ref('usmca_claims_monthly_hts10') }}
)

select
    m.year, m.month, m.partner, m.hs6, m.hs6 as part,
    m.imports_usd, m.claimed_usd, m.claimed_dutiable_usd, m.program_free_usd, m.dutiable_usd
from {{ ref('usmca_claims_monthly') }} as m
where substr(m.hs6, 1, 2) not in {{ line_chapters() }}
   or not exists (select 1 from line_months as l where l.year = m.year and l.month = m.month)

union all

select
    year, month, partner, hs6, hts10 as part,
    imports_usd, claimed_usd, claimed_dutiable_usd, program_free_usd, dutiable_usd
from {{ ref('usmca_claims_monthly_hts10') }}
