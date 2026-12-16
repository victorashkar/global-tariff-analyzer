-- Ad valorem equivalents (AVE) of the ordinary rates written per unit, for one partner and year: the SQLite twin
-- of tariffatlas/spark/unit_values.py, which the tests hold to it within 0.01 points.
--
-- The subheadings are those of ordinary_rates.sql whose rate is not ad valorem, with the same even split of each
-- 6-digit code's trade. rate_part holds each rate's amount per unit and ad valorem part. The quantity of the code
-- in the rate's unit is the net weight for kg, and Comtrade's quantity only in a unit that unit_quantity accepts
-- (items for 'each', dozens or items / 12 for 'doz.', liters for 'liter'); any other line keeps a NULL AVE.
--
-- Comtrade's trade is CIF and US duty is charged on the customs value (about FOB), so the unit value is scaled by
-- the code's own FOB / CIF from Census's import charges (census_charge: customs value / CIF value of its lines from
-- the partner), or the partner's FOB / CIF over all goods (valuation_basis) where Census has no line of the code,
-- the rule of freight_by_code.sql; 1 when neither is stored:
--
--     unit value at CIF  = trade of the 6-digit code / its quantity in the rate's unit
--     unit value         = unit value at CIF x fob_to_cif
--     AVE                = dollars per unit / unit value x 100 + ad valorem part
WITH traded AS (
    SELECT hs6, value_usd, net_wgt_kg, qty, qty_unit_code
    FROM code_trade WHERE partner = :partner AND year = :year AND value_usd > 0
),
subheading AS (
    SELECT substr(code, 1, 8) AS sub8, substr(code, 1, 6) AS hs6, trim(general) AS rate_text,
           count(*) OVER (PARTITION BY substr(code, 1, 6)) AS subheadings
    FROM tariff_line
    WHERE length(code) >= 8 AND general <> '' AND substr(code, 1, 6) IN (SELECT hs6 FROM traded)
),
listed AS (
    SELECT s.sub8, s.hs6, s.rate_text, s.subheadings, t.value_usd, t.value_usd / s.subheadings AS trade_usd,
           p.unit, p.specific_usd, p.ad_valorem,
           CASE WHEN p.unit = 'kg' THEN (CASE WHEN t.net_wgt_kg > 0 THEN t.net_wgt_kg END)
                WHEN t.qty > 0 THEN t.qty / q.per
           END AS quantity,
           coalesce(CASE WHEN c.customs_usd > 0 AND c.cif_usd > 0 THEN CAST(c.customs_usd AS REAL) / c.cif_usd END,
                    v.fob_to_cif) AS fob_to_cif
    FROM subheading AS s
    JOIN traded AS t ON t.hs6 = s.hs6
    JOIN rate_part AS p ON p.rate_text = s.rate_text
    LEFT JOIN unit_quantity AS q ON q.unit = p.unit AND q.qty_unit_code = t.qty_unit_code
    LEFT JOIN valuation_basis AS v ON v.partner = :partner AND v.year = :year
    LEFT JOIN census_charge AS c ON c.partner = :partner AND c.year = :year AND c.hs6 = s.hs6
    WHERE NOT (s.rate_text = 'Free'
               OR (s.rate_text GLOB '[0-9]*%' AND trim(s.rate_text, '0123456789.') = '%'))
)
SELECT g.product_group, l.sub8, l.rate_text, l.trade_usd, l.unit, l.quantity,
       l.value_usd / l.quantity * coalesce(l.fob_to_cif, 1.0)                                    AS unit_value,
       l.specific_usd / (l.value_usd / l.quantity * coalesce(l.fob_to_cif, 1.0)) * 100 + l.ad_valorem AS ave,
       l.subheadings,
       l.fob_to_cif,
       l.value_usd / l.quantity                                                                  AS unit_value_cif,
       l.specific_usd / (l.value_usd / l.quantity) * 100 + l.ad_valorem                          AS ave_cif
FROM listed AS l
JOIN wits_group AS g ON substr(l.hs6, 1, 2) BETWEEN g.first_chapter AND g.last_chapter
ORDER BY g.first_chapter, l.sub8;
