-- Each partner's own FOB / CIF for each 6-digit code it sells to the US, from Census's import charges by 10-digit
-- line, instead of one ratio for all its goods. UN Comtrade's values by code (stg_code_trade, each partner's latest
-- year) are CIF; US duty is charged on the customs value, which leaves out freight and insurance. Freight is paid by
-- weight and volume, not by price, so per dollar it is heavy for water, gravel or furniture and light for chips or
-- watches: one ratio per partner puts too much freight on light, dear goods and too little on heavy, cheap ones.
--
--     basis 'census'   fob_to_cif = Census's customs value / CIF value of the code's lines from the partner in the
--                      same year (int_census_charges_hs6)
--     basis 'partner'  where Census has no such line (or its lines carry no customs value): the partner's FOB / CIF
--                      over all goods from Comtrade's totals (int_valuation_basis), with the reason
--     basis ''         neither: fob_to_cif is null and the code stays at CIF, with the reason
--
--     value_fob_usd = value_usd x fob_to_cif
--
-- Fiji, 2023: mineral water (2201.10) 0.9170 from its own line, where the partner's ratio is 0.7227; its other
-- waters (2201.90) 0.6306. tariffatlas/spark/freight_by_code.py writes the same rows to
-- data/comtrade/freight_by_code.csv, which the ordinary rates, the AVEs and the coverage report read; the tests hold
-- the two to each other.
with trade as (
    select partner, year, hs6, value_usd
    from {{ ref('stg_code_trade') }}
    where value_usd > 0
),

census_years as (
    select distinct year from {{ ref('int_census_charges_hs6') }}
)

select
    t.partner,
    t.year,
    t.hs6,
    t.value_usd,
    c.customs_usd as census_customs_usd,
    c.charges_usd as census_charges_usd,
    c.cif_usd as census_cif_usd,
    coalesce(c.fob_to_cif, v.fob_to_cif) as fob_to_cif,
    v.fob_to_cif as partner_fob_to_cif,
    case when c.fob_to_cif is not null then 'census'
         when v.fob_to_cif is not null then 'partner'
         else '' end as basis,
    case when c.fob_to_cif is not null then ''
         when y.year is null then 'Census charges are not stored for ' || cast(t.year as varchar)
         when c.hs6 is not null then 'Census''s lines of this code from this partner carry no customs value'
         else 'Census has no line of this code from this partner in ' || cast(t.year as varchar)
    end || case when c.fob_to_cif is null and v.fob_to_cif is null
                then '; no Comtrade total at FOB either, so the code stays at CIF' else '' end as reason,
    t.value_usd * coalesce(c.fob_to_cif, v.fob_to_cif) as value_fob_usd
from trade as t
left join {{ ref('int_census_charges_hs6') }} as c
  on c.partner = t.partner and c.year = t.year and c.hs6 = t.hs6
left join {{ ref('int_valuation_basis') }} as v
  on v.partner = t.partner and v.year = t.year
left join census_years as y on y.year = t.year
