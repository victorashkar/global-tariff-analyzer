-- Dimension of the Tableau extract: every product group of the three facts, with how WITS cuts the trade into it.
--   HS chapters          the 16 groups of whole HS chapters (seed wits_groups), with their first and last chapter
--   stage of processing  raw materials, intermediate, consumer and capital goods (UNCTAD's stages of processing)
--   all products         every line
--   bound rates only     manufactured and primary products: World Development Indicators give bound rates for
--                        them, but the WITS tables have no row for them
with used as (
    select product_group from {{ ref('tableau_rates') }}
    union
    select product_group from {{ ref('scenario_list_coverage') }}
    union
    select product_group from {{ ref('tableau_usmca_claims') }}
    union
    select product_group from {{ ref('tableau_partner_measures') }}
    union
    select product_group from {{ ref('tableau_bound_groups') }}
)

select
    u.product_group,
    case
        when g.product_group is not null then 'HS chapters'
        when u.product_group in ('Raw materials', 'Intermediate goods', 'Consumer goods', 'Capital goods')
            then 'stage of processing'
        when u.product_group = 'All Products' then 'all products'
        when u.product_group in ('Manufactured products', 'Primary products') then 'bound rates only'
        else 'other'
    end as group_kind,
    g.first_chapter,
    g.last_chapter
from used as u
left join {{ ref('wits_groups') }} as g on g.product_group = u.product_group
order by u.product_group
