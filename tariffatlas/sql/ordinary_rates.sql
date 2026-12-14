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
-- The trade is Comtrade's, at CIF. Scaling one partner's trade to FOB would not move either average, but it moves
-- the AVEs of unit_values.sql, so each row also gives fob_to_cif, the partner's FOB / CIF over all goods that the
-- AVEs are scaled by (valuation_basis; NULL when no total is stored), as tariffatlas/spark/ordinary_rates.py does.
WITH traded AS (
    SELECT hs6, value_usd FROM code_trade WHERE partner = :partner AND year = :year AND value_usd > 0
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
    SELECT t.hs6, t.value_usd / r.subheadings AS value_usd, r.ad_valorem, 1 AS matched
    FROM rated AS r JOIN traded AS t ON t.hs6 = r.hs6
    UNION ALL
    SELECT hs6, value_usd, NULL, 0 FROM traded WHERE hs6 NOT IN (SELECT hs6 FROM rated)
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
       (SELECT fob_to_cif FROM valuation_basis WHERE partner = :partner AND year = :year) AS fob_to_cif
FROM line AS l
JOIN wits_group AS g ON substr(l.hs6, 1, 2) BETWEEN g.first_chapter AND g.last_chapter
GROUP BY g.product_group
ORDER BY g.first_chapter;
