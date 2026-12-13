-- Second fact of the Tableau extract: per product-list heading, partner and WITS product group, the partner's
-- US imports and the dollars the heading's list names, from the mart scenario_list_coverage of this build. It
-- joins the dimensions tableau_lists (rate_key: the list and the heading whose rate this partner pays on it),
-- tableau_countries (partner) and tableau_product_groups. rate_heading, rate_kind and points are the partner's
-- own rate on the list where a heading sets one (Japan's car parts: 9903.94.43, 15% in all), else the list's.
select
    heading,
    rate_key,
    rate_heading,
    rate_kind,
    points,
    partner as partner_iso3,
    product_group,
    as_of,
    year,
    imports_usd,
    covered_usd,
    covered_share,
    codes_named
from {{ ref('scenario_list_coverage') }}
