-- Fact of the Tableau extract: the WITS averages and bound rates of each reporter, partner and product group
-- as the history held them on each refresh date (tableau_refreshes). A period of the snapshot
-- wits_rates_history that runs from one refresh to the next gives one row per refresh date it covers, so a
-- chart over time reads one value per date without working out the periods.
--
-- Bound rates sit on the rows whose partner is the world (WLD), from the date they were first stored. The
-- binding flag and the overhang follow the mart binding_overhang (the same macro binding_of): the overhang is
-- bound minus applied simple average of the bound year, given only where the group is fully bound. Rows with
-- no bound rate stored have neither.
select
    d.refreshed_on as refresh_date,
    w.reporter as reporter_iso3,
    w.partner as partner_iso3,
    w.product_group,
    w.year as wits_year,
    w.ahs_simple,
    w.ahs_weighted,
    w.mfn_simple,
    w.mfn_weighted,
    w.mfn_duty_free_share,
    w.ahs_duty_free_share,
    w.bound_year,
    w.bound_simple,
    w.bound_mfn_simple,
    w.bound_lines_share,
    case when w.bound_year is not null then round(100 - w.bound_lines_share, 2) end as unbound_lines_share,
    case when w.bound_year is not null
         then {{ binding_of('w.bound_lines_share', 'w.bound_mfn_simple', 'w.bound_simple') }} end as binding,
    case when w.bound_year is not null
          and {{ binding_of('w.bound_lines_share', 'w.bound_mfn_simple', 'w.bound_simple') }} = 'fully bound'
         then round(w.bound_simple - w.bound_mfn_simple, 2) end as overhang
from {{ ref('wits_rates_history') }} as w
join {{ ref('tableau_refreshes') }} as d
  on cast(w.valid_from as date) <= d.refreshed_on
 and (w.valid_to is null or cast(w.valid_to as date) > d.refreshed_on)
order by refresh_date, reporter_iso3, partner_iso3, product_group
