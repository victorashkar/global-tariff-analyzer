-- Third fact of the Tableau extract: US imports from Canada and Mexico by month and WITS product group, with the
-- dollars entered free under USMCA (int_usmca_claims_by_month), on the group's whole trade (scope 'all') and on
-- the trade off the unconditional lists of US note 52 and off the passenger-vehicle and wood lists (scope 'note52',
-- the trade the country-wide duty can reach), and off the steel and aluminum derivatives (scope '9903.82.02', note
-- 16(c)) and off the truck parts (scope '9903.74.08', note 38(i)), the trade the country page reads the claims on
-- when that list is chosen. In the chapters of usmca_line_chapters every scope is read by 10-digit line from
-- usmca_claims_monthly_hts10, each line on or off each list. The Power BI claims measures read this table.
-- The workbook's sheet "USMCA claimed share by month" divides the sums, so a country's share over every group is
-- its claimed dollars over its imports, not an average of the groups' shares. It joins tableau_countries
-- (partner) and tableau_product_groups. A group the lists of note 52 take whole leaves no trade off them (a
-- fraction of a cent of floating point at most) and has no row in that scope, as in usmca_claimed_share.
select
    month_start as month,
    partner as partner_iso3,
    scope,
    product_group,
    round(imports_usd, 2) as imports_usd,
    round(claimed_usd, 2) as claimed_usd,
    round(case when imports_usd > 0 then claimed_usd / imports_usd end, 9) as claimed_share
from {{ ref('int_usmca_claims_by_month') }}
where scope in ('all', 'note52', '9903.82.02', '9903.74.08')
  and round(imports_usd, 2) > 0
