-- Third fact of the Tableau extract: US imports from Canada and Mexico by month and WITS product group, with the
-- dollars entered free under USMCA (int_usmca_claims_by_month), on the group's whole trade (scope 'all') and on
-- the trade off the unconditional lists of US note 52 and off the passenger-vehicle and wood lists (scope 'note52',
-- the trade the country-wide duty can reach; in chapters 44, 87 and 94 read by 10-digit line from
-- usmca_claims_monthly_hts10). The Power BI claims measures read this table.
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
where scope in ('all', 'note52')
  and round(imports_usd, 2) > 0
