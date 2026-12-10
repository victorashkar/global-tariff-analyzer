-- Trade of one partner by WITS product group, split by what notes 50 and 52 do to it under one
-- heading: excepted by its code alone, excepted only if a condition is met, or covered.
--
-- Trade is stored by 6-digit code, the lists name 8-digit subheadings. A 6-digit code's trade is
-- split evenly over its 8-digit subheadings: listed_share is the share of them on an unconditional
-- list, conditional_share the share on a conditional list only. A 10-digit entry frees part of an
-- 8-digit subheading and is left out here (the trade is not known below 6 digits).
WITH lifting AS (
    SELECT e.hts_prefix, e.condition_text
    FROM exemption AS e JOIN exemption_lifts AS l ON l.heading = e.heading
    WHERE l.lifts = :heading AND length(e.hts_prefix) <= 8
),
traded AS (
    SELECT hs6, value_usd FROM code_trade WHERE partner = :partner AND year = :year
),
subheading AS (
    SELECT DISTINCT substr(code, 1, 8) AS sub8
    FROM tariff_line
    WHERE length(code) >= 8 AND substr(code, 1, 6) IN (SELECT hs6 FROM traded)
),
-- Every entry that could hold a subheading is one of its prefixes: '' or its first 2, 4, 6 or 8 digits.
prefix AS (
    SELECT sub8, '' AS p FROM subheading
    UNION ALL SELECT sub8, substr(sub8, 1, 2) FROM subheading
    UNION ALL SELECT sub8, substr(sub8, 1, 4) FROM subheading
    UNION ALL SELECT sub8, substr(sub8, 1, 6) FROM subheading
    UNION ALL SELECT sub8, sub8 FROM subheading
),
marked AS (
    SELECT s.sub8,
           max(CASE WHEN x.condition_text = '' THEN 1 ELSE 0 END) AS listed,
           max(CASE WHEN x.condition_text <> '' THEN 1 ELSE 0 END) AS conditional
    FROM subheading AS s
    LEFT JOIN prefix AS f ON f.sub8 = s.sub8
    LEFT JOIN lifting AS x ON x.hts_prefix = f.p
    GROUP BY s.sub8
),
per_code AS (
    SELECT substr(sub8, 1, 6) AS hs6,
           avg(listed) AS listed_share,
           avg(CASE WHEN listed = 1 THEN 0 ELSE conditional END) AS conditional_share
    FROM marked GROUP BY substr(sub8, 1, 6)
),
-- Codes with trade but no line in chapters 1 to 97 count as covered. CROSS JOIN keeps per_code outside,
-- so each code is found through the key of code_trade instead of a scan per row.
shares AS (
    SELECT c.hs6, c.value_usd, p.listed_share, p.conditional_share
    FROM per_code AS p
    CROSS JOIN code_trade AS c ON c.partner = :partner AND c.year = :year AND c.hs6 = p.hs6
    UNION ALL
    SELECT hs6, value_usd, 0, 0 FROM traded WHERE hs6 NOT IN (SELECT hs6 FROM per_code)
)
SELECT g.product_group,
       sum(t.value_usd)                         AS trade,
       sum(t.value_usd * t.listed_share)        AS listed,
       sum(t.value_usd * t.conditional_share)   AS conditional
FROM shares AS t
JOIN wits_group AS g ON substr(t.hs6, 1, 2) BETWEEN g.first_chapter AND g.last_chapter
GROUP BY g.product_group
ORDER BY g.first_chapter;
