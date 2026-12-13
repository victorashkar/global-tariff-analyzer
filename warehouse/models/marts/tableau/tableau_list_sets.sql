-- Fifth fact of the Tableau extract: the exclusive parts of every set of live product lists that name a good in
-- common (two to five lists), per partner and WITS product group, from the mart list_set_overlap of this build. One
-- row per set, partner, group and part. It joins the dimensions tableau_countries (partner) and
-- tableau_product_groups; set_key and part_key name the set and the part in one column each for a sheet's rows.
select
    replace(list_set, ' ', ' + ') as set_key,
    list_set,
    lists,
    partner as partner_iso3,
    product_group,
    as_of,
    year,
    mask,
    replace(part, ' ', ' + ') as part_key,
    part_lists,
    imports_usd,
    union_usd,
    part_usd,
    part_share,
    codes,
    on_part,
    charged_headings,
    part_points
from {{ ref('list_set_overlap') }}
