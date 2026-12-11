-- On the latest refresh date, the Tableau fact must give each reporter and group (partner WLD) the binding
-- and the overhang of the mart binding_overhang, and have no bound row the mart lacks. Rows returned fail.
with latest as (
    select * from {{ ref('tableau_rates') }}
    where partner_iso3 = 'WLD' and bound_year is not null
      and refresh_date = (select max(refresh_date) from {{ ref('tableau_rates') }})
)

select coalesce(m.reporter, l.reporter_iso3) as reporter, coalesce(m.product_group, l.product_group) as product_group,
       m.binding as mart_binding, l.binding as fact_binding, m.overhang as mart_overhang, l.overhang as fact_overhang
from {{ ref('binding_overhang') }} as m
full outer join latest as l on l.reporter_iso3 = m.reporter and l.product_group = m.product_group
where m.reporter is null or l.reporter_iso3 is null
   or m.binding is distinct from l.binding or m.overhang is distinct from l.overhang
