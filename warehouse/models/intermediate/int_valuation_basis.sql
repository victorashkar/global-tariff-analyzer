-- Each partner's US imports over all goods at CIF and at FOB as UN Comtrade gives them (data/comtrade/totals.csv,
-- cmdCode=TOTAL), and the ratio of the two. Every Comtrade value by code is CIF: the price of the goods plus freight
-- and insurance to the US port. US duty is charged on the customs value (19 USC 1401a, the price paid, which leaves
-- out international freight and insurance), and the FOB figure is that customs value, so
--
--     fob_to_cif            = FOB / CIF         a partner's codes x fob_to_cif = the codes at customs value
--     freight_share_of_fob  = CIF / FOB - 1     freight and insurance as a share of the customs value: what an AVE
--                                               taken from a CIF unit value leaves out of the rate per unit
--
-- Fiji in 2023: $358,778,631 CIF and $259,299,981 FOB, so fob_to_cif = 0.7227 and freight is 38.4% of the customs
-- value; the world: 0.9721 and 2.9%. The coverage report of tariffatlas/trade_refresh.py scales each partner's codes
-- and chapter 99 by fob_to_cif before setting them against the IMF's figure (written to data/comtrade/
-- valuation_basis.csv by scripts/warehouse.py), and the Spark jobs and SQLite queries of the AVEs take the same
-- ratio from the same file (tests/test_valuation_basis.py holds the three to each other).
select
    partner,
    cast(year as integer) as year,
    cast(cif_usd as bigint) as cif_usd,
    cast(fob_usd as bigint) as fob_usd,
    cast(cif_usd as bigint) - cast(fob_usd as bigint) as freight_usd,
    cast(fob_usd as double) / cast(cif_usd as double) as fob_to_cif,
    cast(cif_usd as double) / cast(fob_usd as double) - 1 as freight_share_of_fob
from {{ source('stored', 'comtrade_totals') }}
where cast(cif_usd as bigint) > 0 and cast(fob_usd as bigint) > 0
