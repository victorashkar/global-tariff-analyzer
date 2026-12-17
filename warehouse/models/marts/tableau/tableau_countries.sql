-- Dimension of the Tableau extract: every country code the facts use as reporter or partner, with its name
-- from data/countries.csv. The world (WLD) is a partner of its own. A code the registry no longer lists keeps
-- its code as its name, so that every fact row still joins.
with used as (
    select reporter_iso3 as country_iso3 from {{ ref('tableau_rates') }}
    union
    select partner_iso3 from {{ ref('tableau_rates') }}
    union
    select partner from {{ ref('scenario_list_coverage') }}
    union
    select partner_iso3 from {{ ref('tableau_usmca_claims') }}
    union
    select partner_iso3 from {{ ref('tableau_reconciliation') }}
    union
    select partner_iso3 from {{ ref('tableau_partner_measures') }}
    union
    select place_iso3 from {{ ref('tableau_bound_groups') }}
)

select
    u.country_iso3,
    case when u.country_iso3 = 'WLD' then 'World' else coalesce(c.name, u.country_iso3) end as country_name,
    u.country_iso3 = 'WLD' as is_world,
    c.iso3 is not null as in_registry
from used as u
left join {{ source('stored', 'countries') }} as c on c.iso3 = u.country_iso3
order by u.country_iso3
