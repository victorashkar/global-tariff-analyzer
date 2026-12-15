-- US exports by partner, year and 6-digit HS code (UN Comtrade, flow X, FOB; data/wto/us_exports_hs6.csv): the goods
-- a partner's measure against US goods reaches, by code.
select
    partner,
    cast(year as integer) as year,
    hs6,
    cast(value_usd as double) as value_usd
from {{ source('stored', 'us_exports') }}
