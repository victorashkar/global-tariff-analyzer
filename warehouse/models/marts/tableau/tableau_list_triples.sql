-- Fourth fact of the Tableau extract: per set of three live product lists that name a good in common, partner and
-- WITS product group, the partner's US imports and the dollars on each of the seven parts the three lists cut them
-- into, with what a good on all three pays, from the mart list_triple_overlap of this build. It joins the
-- dimensions tableau_countries (partner) and tableau_product_groups; set_key names the set in one column for a
-- sheet's rows.
select
    heading_a || ' + ' || heading_b || ' + ' || heading_c as set_key,
    heading_a,
    heading_b,
    heading_c,
    what_a,
    what_b,
    what_c,
    partner as partner_iso3,
    product_group,
    as_of,
    year,
    imports_usd,
    union_usd,
    a_only_usd,
    b_only_usd,
    c_only_usd,
    ab_only_usd,
    ac_only_usd,
    bc_only_usd,
    abc_usd,
    codes_on_all_three,
    on_all_three,
    charged,
    on_all_three_points
from {{ ref('list_triple_overlap') }}
