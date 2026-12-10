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
    SELECT DISTINCT substr(t.code, 1, 8) AS sub8
    FROM tariff_line AS t JOIN traded ON substr(t.code, 1, 6) = traded.hs6
    WHERE length(t.code) >= 8
),
marked AS (
    SELECT s.sub8,
           max(CASE WHEN x.condition_text = '' THEN 1 ELSE 0 END) AS listed,
           max(CASE WHEN x.condition_text <> '' THEN 1 ELSE 0 END) AS conditional
    FROM subheading AS s
    LEFT JOIN lifting AS x
      ON x.hts_prefix IN ('', substr(s.sub8, 1, 2), substr(s.sub8, 1, 4), substr(s.sub8, 1, 6), s.sub8)
    GROUP BY s.sub8
),
per_code AS (
    SELECT substr(sub8, 1, 6) AS hs6,
           avg(listed) AS listed_share,
           avg(CASE WHEN listed = 1 THEN 0 ELSE conditional END) AS conditional_share
    FROM marked GROUP BY substr(sub8, 1, 6)
)
SELECT g.product_group,
       sum(t.value_usd)                                              AS trade,
       sum(t.value_usd * coalesce(p.listed_share, 0))                AS listed,
       sum(t.value_usd * coalesce(p.conditional_share, 0))           AS conditional
FROM traded AS t
JOIN wits_group AS g ON substr(t.hs6, 1, 2) BETWEEN g.first_chapter AND g.last_chapter
LEFT JOIN per_code AS p ON p.hs6 = t.hs6
GROUP BY g.product_group
ORDER BY g.first_chapter;
