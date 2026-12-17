-- What each place whose Schedule was read buys from the US, by 6-digit HS code (UN Comtrade, flow X, FOB): the EU's
-- members from data/wto/us_exports_hs6.csv (stored for the WTO notices), the others from
-- data/wto/us_exports_bound_hs6.csv. The weights of the trade-weighted bound averages of bound_rates_by_group.
with places as (
    select distinct place from {{ source('stored', 'bound_places') }}
),

exports as (
    select partner, year, hs6, value_usd from {{ ref('stg_us_exports_hs6') }}
    union all
    select partner, cast(year as integer), hs6, cast(value_usd as double)
    from {{ source('stored', 'us_exports_bound') }}
)

select e.partner as place, e.year, e.hs6, g.product_group, e.value_usd
from exports as e
join places as p on p.place = e.partner
join {{ ref('wits_groups') }} as g on substr(e.hs6, 1, 2) between g.first_chapter and g.last_chapter
where e.value_usd > 0
