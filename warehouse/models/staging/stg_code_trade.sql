-- US imports by 6-digit HS code from each partner (UN Comtrade, data/comtrade/us_imports_hs6.csv), each
-- partner's latest year only, as the Spark job of covered shares uses it.
with trade as (
    select
        partner,
        cast(year as integer) as year,
        hs6,
        cast(value_usd as double) as value_usd
    from {{ source('stored', 'code_trade') }}
)

select t.partner, t.year, t.hs6, t.value_usd
from trade as t
join (select partner, max(year) as year from trade group by partner) as latest
  on latest.partner = t.partner and latest.year = t.year
