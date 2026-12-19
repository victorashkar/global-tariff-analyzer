-- Each month's USMCA claims of Canada and Mexico by part, the unit int_usmca_scopes gives each scope's kept share
-- of:
--
--   in a month usmca_claims_monthly_hts10 holds, every 10-digit line of the chapters of the var
--   usmca_line_chapters (line_chapters(): where the car, wood, steel and aluminum derivative and truck lists name
--   lines of 8 and 10 digits; part = hts10);
--   in a month usmca_claims_monthly_hts10_all holds (the latest 12), every 10-digit line of the codes of the other
--   chapters that note 52's unconditional lists name only in part (int_usmca_note52_split_lines; part = hts10), so
--   that off the lists the listed line's claims leave and the unlisted line's stay, each as filed;
--   every other code of every month (part = hs6) from usmca_claims_monthly.
--
-- The lines of a month add up to its codes to the dollar (the tests usmca_claims_hts10_add_up_to_hs6 and
-- usmca_claims_hts10_all_add_up_to_hs6), so the parts of a month hold each of its dollars once. usmca_claimed_share,
-- usmca_claimed_share_recent and int_usmca_claims_by_month read this in place of usmca_claims_monthly.
with line_months as (
    select distinct year, month from {{ ref('usmca_claims_monthly_hts10') }}
),

all_line_months as (
    select distinct year, month from {{ ref('usmca_claims_monthly_hts10_all') }}
),

split_codes as (
    select distinct partner, hs6 from {{ ref('int_usmca_note52_split_lines') }}
)

select
    m.year, m.month, m.partner, m.hs6, m.hs6 as part,
    m.imports_usd, m.claimed_usd, m.claimed_dutiable_usd, m.program_free_usd, m.dutiable_usd
from {{ ref('usmca_claims_monthly') }} as m
where (substr(m.hs6, 1, 2) not in {{ line_chapters() }}
       or not exists (select 1 from line_months as l where l.year = m.year and l.month = m.month))
  and not (exists (select 1 from split_codes as s where s.partner = m.partner and s.hs6 = m.hs6)
           and exists (select 1 from all_line_months as a where a.year = m.year and a.month = m.month))

union all

select
    year, month, partner, hs6, hts10 as part,
    imports_usd, claimed_usd, claimed_dutiable_usd, program_free_usd, dutiable_usd
from {{ ref('usmca_claims_monthly_hts10') }}

union all

select
    a.year, a.month, a.partner, a.hs6, a.hts10 as part,
    a.imports_usd, a.claimed_usd, a.claimed_dutiable_usd, a.program_free_usd, a.dutiable_usd
from {{ ref('usmca_claims_monthly_hts10_all') }} as a
join split_codes as s on s.partner = a.partner and s.hs6 = a.hs6
