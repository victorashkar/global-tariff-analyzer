-- The Census dollars of vehicles_wood_off_lists, on each list and in all, are those of int_vehicles_wood_lines
-- for the codes the partner also sold in Comtrade's year, group by group: the mart neither loses a listed line nor
-- puts one in the wrong group. A cent of rounding per code is allowed. Rows returned fail.
with sold as (
    select distinct partner, hs6 from {{ ref('stg_code_trade') }} where value_usd > 0
),

lines as (
    select
        l.partner, g.product_group,
        sum(l.value_usd) as census_usd,
        sum(case when l.on_vehicles then l.value_usd else 0 end) as census_vehicles_usd,
        sum(case when l.on_wood then l.value_usd else 0 end) as census_wood_usd,
        count(distinct l.hs6) as codes
    from {{ ref('int_vehicles_wood_lines') }} as l
    join sold as s on s.partner = l.partner and s.hs6 = l.hs6
    join {{ ref('wits_groups') }} as g on l.chapter between g.first_chapter and g.last_chapter
    group by l.partner, g.product_group
)

select l.partner, l.product_group
from lines as l
left join {{ ref('vehicles_wood_off_lists') }} as m on m.partner = l.partner and m.product_group = l.product_group
where m.partner is null
   or abs(m.census_usd - l.census_usd) > 0.01 * l.codes
   or abs(m.census_vehicles_usd - l.census_vehicles_usd) > 0.01 * l.codes
   or abs(m.census_wood_usd - l.census_wood_usd) > 0.01 * l.codes
