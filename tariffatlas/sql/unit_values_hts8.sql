-- Ad valorem equivalents (AVE) by 8-digit subheading from Census's 10-digit quantities, for one partner and year
-- of trade: the SQLite twin of tariffatlas/spark/unit_values_hts8.py, which the tests hold to it within 0.01 points.
--
-- The subheadings are those of unit_values.sql (the rates that are not ad valorem, with the same even split of each
-- 6-digit code's trade). Each 10-digit Census line of the subheading, from the same partner, counts when every part
-- of the rate has a quantity above zero in a Census unit that measures it (census_unit; quantity 1 first: pairs
-- from PRS or DPR, square meters from M2, kg of a metal content from CKG, and so on). Over the lines that count:
--
--     unit value  = value / quantity in the rate's (first) unit
--     AVE         = (dollars per unit x quantity [+ second dollars per unit x its quantity]) / value x 100
--                   + ad valorem part
--
-- A rate measured line by line (census_rate_part.by_line: two metal contents, the parts of a watch) instead takes
-- every Census line of the subheading, each owing what census_line_rule says of its suffix:
--
--     duty of a line  = dollars per unit x quantity 1 (in the rule's census_unit) + percent x the line's value
--     AVE             = sum of the lines' duty / sum of their value x 100 + ad valorem part
--
-- and counts only when every line has a rule (in that unit where it carries an amount) and, if the rate charges an
-- amount per unit, at least one line carrying one is reported.
--
-- AVE is NULL where no line counts or the rate is of another form (census_rate_part.reason).
WITH traded AS (
    SELECT hs6, value_usd FROM code_trade WHERE partner = :partner AND year = :year AND value_usd > 0
),
subheading AS (
    SELECT substr(code, 1, 8) AS sub8, substr(code, 1, 6) AS hs6, trim(general) AS rate_text,
           count(*) OVER (PARTITION BY substr(code, 1, 6)) AS subheadings
    FROM tariff_line
    WHERE length(code) >= 8 AND general <> '' AND substr(code, 1, 6) IN (SELECT hs6 FROM traded)
),
listed AS (
    SELECT s.sub8, s.hs6, s.rate_text, t.value_usd / s.subheadings AS trade_usd
    FROM subheading AS s
    JOIN traded AS t ON t.hs6 = s.hs6
    WHERE NOT (s.rate_text = 'Free'
               OR (s.rate_text GLOB '[0-9]*%' AND trim(s.rate_text, '0123456789.') = '%'))
),
measured AS (
    SELECT l.sub8, c.value_usd,
           CASE WHEN a1.factor IS NOT NULL THEN c.quantity1 * a1.factor
                WHEN a2.factor IS NOT NULL THEN c.quantity2 * a2.factor END AS q1,
           CASE WHEN b1.factor IS NOT NULL THEN c.quantity1 * b1.factor
                WHEN b2.factor IS NOT NULL THEN c.quantity2 * b2.factor END AS q2,
           p.unit2, p.usd1, p.usd2
    FROM listed AS l
    JOIN census_rate_part AS p ON p.rate_text = l.rate_text AND p.reason = '' AND p.by_line = 0
    JOIN census_line AS c ON c.partner = :partner AND substr(c.hts10, 1, 8) = l.sub8
    LEFT JOIN census_unit AS a1 ON a1.unit = p.unit1 AND a1.census_unit = c.unit1
    LEFT JOIN census_unit AS a2 ON a2.unit = p.unit1 AND a2.census_unit = c.unit2
    LEFT JOIN census_unit AS b1 ON b1.unit = p.unit2 AND b1.census_unit = c.unit1
    LEFT JOIN census_unit AS b2 ON b2.unit = p.unit2 AND b2.census_unit = c.unit2
),
counted AS (
    SELECT sub8, sum(value_usd) AS value_usd, sum(q1) AS quantity,
           sum(usd1 * q1 + coalesce(usd2 * q2, 0)) AS duty
    FROM measured
    WHERE q1 > 0 AND (unit2 IS NULL OR q2 > 0)
    GROUP BY sub8
),
line_by_line AS (
    SELECT l.sub8, c.value_usd, c.unit1, c.quantity1, r.suffix AS ruled, r.usd, r.percent, r.census_unit, r.slot
    FROM listed AS l
    JOIN census_rate_part AS p ON p.rate_text = l.rate_text AND p.reason = '' AND p.by_line = 1
    JOIN census_line AS c ON c.partner = :partner AND substr(c.hts10, 1, 8) = l.sub8
    LEFT JOIN census_line_rule AS r ON r.sub8 = l.sub8 AND r.suffix = substr(c.hts10, 9, 2) AND r.reason = ''
),
by_line AS (
    SELECT b.sub8, sum(b.value_usd) AS value_usd,
           sum(CASE WHEN b.slot = 1 THEN b.quantity1 END) AS quantity,
           sum(b.usd * b.quantity1 + b.percent / 100 * b.value_usd) AS duty
    FROM line_by_line AS b
    GROUP BY b.sub8
    HAVING min(b.ruled IS NOT NULL AND (b.usd = 0 OR b.unit1 = b.census_unit)) = 1
       AND (max(b.ruled IS NOT NULL AND b.usd > 0) = 1
            OR NOT EXISTS (SELECT 1 FROM census_line_rule AS r WHERE r.sub8 = b.sub8 AND r.usd > 0))
),
results AS (
    SELECT sub8, value_usd, quantity, duty FROM counted
    UNION ALL
    SELECT sub8, value_usd, quantity, duty FROM by_line
)
SELECT g.product_group, l.sub8, l.rate_text, l.trade_usd, c.value_usd, c.quantity,
       c.value_usd / c.quantity                                                      AS unit_value,
       c.duty / c.value_usd * 100 + p.ad_valorem                                     AS ave
FROM listed AS l
JOIN wits_group AS g ON substr(l.hs6, 1, 2) BETWEEN g.first_chapter AND g.last_chapter
LEFT JOIN results AS c ON c.sub8 = l.sub8 AND c.value_usd > 0
LEFT JOIN census_rate_part AS p ON p.rate_text = l.rate_text AND c.sub8 IS NOT NULL
ORDER BY g.first_chapter, l.sub8;
