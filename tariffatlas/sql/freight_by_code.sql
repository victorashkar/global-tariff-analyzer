-- Each 6-digit code's own FOB / CIF for one partner and year: the SQLite twin of the dbt mart freight_by_code and of
-- tariffatlas/spark/freight_by_code.py. Comtrade's trade (code_trade) is CIF; US duty is charged on the customs value.
--
--     basis 'census'   fob_to_cif = Census's customs value / CIF value of the code's lines from the partner in the
--                      same year (census_charge, the 10-digit lines of data/census/charges_hts10.csv added up)
--     basis 'partner'  where Census has no such line: the partner's FOB / CIF over all goods (valuation_basis)
--     basis ''         neither: NULL, and the code stays at CIF
--
-- unit_values.sql and ordinary_rates.sql take the ratio by the same rule.
SELECT t.hs6, t.value_usd,
       coalesce(CASE WHEN c.customs_usd > 0 AND c.cif_usd > 0 THEN CAST(c.customs_usd AS REAL) / c.cif_usd END,
                v.fob_to_cif) AS fob_to_cif,
       CASE WHEN c.customs_usd > 0 AND c.cif_usd > 0 THEN 'census'
            WHEN v.fob_to_cif IS NOT NULL THEN 'partner'
            ELSE '' END AS basis
FROM code_trade AS t
LEFT JOIN census_charge AS c ON c.partner = t.partner AND c.year = t.year AND c.hs6 = t.hs6
LEFT JOIN valuation_basis AS v ON v.partner = t.partner AND v.year = t.year
WHERE t.partner = :partner AND t.year = :year AND t.value_usd > 0
ORDER BY t.hs6;
