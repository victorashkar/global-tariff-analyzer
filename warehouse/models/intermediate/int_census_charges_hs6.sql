-- Census's 10-digit lines (stg_census_charges) added up by country, year and 6-digit code, with that code's own
-- FOB / CIF: what a CIF value of the code from that country is multiplied by to reach the customs value.
--
--     fob_to_cif            = customs value / CIF value of the code's lines
--     freight_share_of_fob  = charges / customs value
--
-- Fiji's mineral water (2201.10, 2023): $55,254 of customs value and $5,004 of charges, $60,258 at CIF (Comtrade's
-- figure for the code to the dollar), so fob_to_cif = 0.9170, against 0.7227 for all of Fiji's goods
-- (int_valuation_basis); its other waters (2201.90, Fiji's largest export to the US) carry $87,748,964 of charges,
-- $237,570,223 at CIF, fob_to_cif 0.6306. A code whose lines carry no
-- customs value (cif_usd 0, or charges alone) has no ratio here; freight_by_code then takes the partner's.
select
    partner,
    year,
    hs6,
    count(*) as lines,
    sum(customs_usd) as customs_usd,
    sum(charges_usd) as charges_usd,
    sum(cif_usd) as cif_usd,
    case when sum(customs_usd) > 0 and sum(cif_usd) > 0
         then cast(sum(customs_usd) as double) / cast(sum(cif_usd) as double) end as fob_to_cif,
    case when sum(customs_usd) > 0
         then cast(sum(charges_usd) as double) / cast(sum(customs_usd) as double) end as freight_share_of_fob
from {{ ref('stg_census_charges') }}
group by partner, year, hs6
