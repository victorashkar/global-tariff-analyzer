-- The ordinary US rate (column 1 general, the MFN rate) on one partner's US imports, by WITS product group:
-- the simple and the trade-weighted average over the 8-digit subheadings the partner sells.
--
-- Trade is stored by 6-digit code and the schedule sets the rate on 8-digit subheadings, so a code's trade is
-- split evenly over its subheadings, as in exempt_trade.sql. Only ad valorem rates are averaged: 'Free' is 0
-- and 'N%' is N. A specific or compound rate (2.4¢/kg, 30.9¢/kg + 14.9%) or any other text has no percentage
-- without the quantity and the price, so its trade is counted in other_usd and left out of both averages.
-- Codes with trade but no line in chapters 1 to 97 are counted in unmatched_usd.
--
--     simple_average    = average rate of the ad valorem subheadings with trade (each counts once)
--     weighted_average  = sum(trade x rate) / sum(trade) over the same subheadings
--
-- The trade is Comtrade's, at CIF, and the averages stay on it. The AVEs of unit_values.sql are scaled to FOB code by
-- code (freight_by_code.sql: each code's own FOB / CIF from Census's charges, else the partner's), so each row also
-- gives fob_to_cif, the group's codes at FOB over the same at CIF,
--
--     fob_to_cif = sum(trade x the code's fob_to_cif) / sum(trade)    over the group's codes with a ratio
--
-- (NULL when no code has one), as tariffatlas/spark/ordinary_rates.py does.
WITH traded AS (
    SELECT t.hs6, t.value_usd,
           coalesce(CASE WHEN c.customs_usd > 0 AND c.cif_usd > 0 THEN CAST(c.customs_usd AS REAL) / c.cif_usd END,
                    v.fob_to_cif) AS fob_to_cif
    FROM code_trade AS t
    LEFT JOIN census_charge AS c ON c.partner = t.partner AND c.year = t.year AND c.hs6 = t.hs6
    LEFT JOIN valuation_basis AS v ON v.partner = t.partner AND v.year = t.year
    WHERE t.partner = :partner AND t.year = :year AND t.value_usd > 0
),
-- Each 8-digit subheading has one line that prints its rate: the 8-digit line, or a 10-digit line when the
-- schedule has no 8-digit line above it (0101.30.00.00 Asses).
subheading AS (
    SELECT substr(code, 1, 8) AS sub8, substr(code, 1, 6) AS hs6, trim(general) AS rate_text
    FROM tariff_line
    WHERE length(code) >= 8 AND general <> '' AND substr(code, 1, 6) IN (SELECT hs6 FROM traded)
),
rated AS (
    SELECT sub8, hs6, rate_text,
           CASE WHEN rate_text = 'Free' THEN 0.0
                WHEN rate_text GLOB '[0-9]*%' AND trim(rate_text, '0123456789.') = '%'
                     THEN CAST(substr(rate_text, 1, length(rate_text) - 1) AS REAL)
           END AS ad_valorem,
           count(*) OVER (PARTITION BY hs6) AS subheadings
    FROM subheading
),
line AS (
    SELECT t.hs6, t.value_usd / r.subheadings AS value_usd, r.ad_valorem, 1 AS matched, t.fob_to_cif
    FROM rated AS r JOIN traded AS t ON t.hs6 = r.hs6
    UNION ALL
    SELECT hs6, value_usd, NULL, 0, fob_to_cif FROM traded WHERE hs6 NOT IN (SELECT hs6 FROM rated)
)
SELECT g.product_group,
       sum(l.value_usd)                                                              AS imports_usd,
       sum(CASE WHEN l.ad_valorem IS NOT NULL THEN l.value_usd ELSE 0 END)           AS ad_valorem_usd,
       sum(CASE WHEN l.matched = 1 AND l.ad_valorem IS NULL THEN l.value_usd ELSE 0 END) AS other_usd,
       sum(CASE WHEN l.matched = 0 THEN l.value_usd ELSE 0 END)                      AS unmatched_usd,
       sum(CASE WHEN l.ad_valorem IS NOT NULL THEN 1 ELSE 0 END)                     AS ad_valorem_lines,
       sum(CASE WHEN l.matched = 1 AND l.ad_valorem IS NULL THEN 1 ELSE 0 END)       AS other_lines,
       avg(l.ad_valorem)                                                             AS simple_average,
       sum(l.value_usd * l.ad_valorem)
           / sum(CASE WHEN l.ad_valorem IS NOT NULL THEN l.value_usd END)            AS weighted_average,
       sum(l.value_usd * l.fob_to_cif)
           / sum(CASE WHEN l.fob_to_cif IS NOT NULL THEN l.value_usd END)            AS fob_to_cif
FROM line AS l
JOIN wits_group AS g ON substr(l.hs6, 1, 2) BETWEEN g.first_chapter AND g.last_chapter
GROUP BY g.product_group
ORDER BY g.first_chapter;
