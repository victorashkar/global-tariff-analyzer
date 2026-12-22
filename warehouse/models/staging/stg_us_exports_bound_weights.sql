-- US exports by 6-digit HS code (HS2022, UN Comtrade, flow X, FOB) to the places whose Schedule has lines bound per
-- 100 kg (data/wto/us_exports_bound_weights.csv), with the net weight Comtrade gives (kg, none where it gives none)
-- and whether Comtrade estimated it. int_bound_unit_aves takes each code's unit value from them.
select
    partner as place,
    cast(year as integer) as year,
    hs6,
    cast(value_usd as double) as value_usd,
    cast(nullif(net_wgt_kg, '') as double) as net_wgt_kg,
    net_wgt_estimated = 'true' as net_wgt_estimated
from {{ source('stored', 'us_exports_bound_weights') }}
where cast(value_usd as double) > 0
