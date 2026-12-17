-- The codes one place (:place) buys from the US that its Schedule does not print and that the correlation puts on
-- its lines, largest first: the HS2022 code, the dollars, the codes of the Schedule's edition it comes from, how
-- (renumbered: one code to one; split: the old code went to several; merged: several old codes printed by the
-- Schedule end on it), the bound or the range of bounds it takes, and the flag when merged bounds differ.
WITH codes AS (
    SELECT place, hs6, max(value_usd) AS value_usd, max(old_codes) AS old_codes, max(sources) AS sources,
           count(*) AS rows_of, min(kind) AS kind_low, max(kind) AS kind_high,
           min(bound_low) AS bound_low, max(bound_rate) AS bound_high, max(differ) AS differ
    FROM bound_trade_line
    WHERE place = :place AND matched = 'correlation'
    GROUP BY place, hs6
),
splits AS (
    SELECT c.edition, c.hs6, count(*) AS ends FROM hs_chain AS c GROUP BY c.edition, c.hs6
)
SELECT k.hs6, k.value_usd, k.old_codes,
       CASE WHEN k.sources > 1 THEN 'merged'
            WHEN s.ends > 1 THEN 'split'
            ELSE 'renumbered' END AS how,
       CASE WHEN k.kind_low = k.kind_high THEN k.kind_low ELSE 'mixed' END AS kind,
       k.bound_low, k.bound_high,
       CASE WHEN k.differ = 1 THEN 'merged, bounds differ' ELSE '' END AS flag
FROM codes AS k
JOIN bound_place AS p ON p.place = k.place
JOIN bound_edition AS e ON e.schedule = p.schedule
LEFT JOIN splits AS s ON s.edition = e.hs_edition AND s.hs6 = k.old_codes
ORDER BY k.value_usd DESC, k.hs6
LIMIT :limit;
