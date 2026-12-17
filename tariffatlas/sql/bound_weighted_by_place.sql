-- Per place and WITS product group (and 'All Products'), the US exports matched directly, through the correlation
-- and not at all, and the trade-weighted bound average with the correlation and without it (direct lines only), as
-- the PySpark job bound_rates and the dbt mart bound_rates_by_group give them.
WITH grouped AS (
    SELECT t.*, g.product_group
    FROM bound_trade_line AS t
    JOIN product_group AS g ON substr(t.hs6, 1, 2) BETWEEN g.first_chapter AND g.last_chapter
),
rows_of AS (
    SELECT place, product_group, matched, kind, bound_rate, line_usd FROM grouped
    UNION ALL
    SELECT place, 'All Products', matched, kind, bound_rate, line_usd FROM grouped
)
SELECT place, product_group,
       sum(line_usd)                                                                     AS exports_usd,
       sum(CASE WHEN matched = 'direct' THEN line_usd ELSE 0 END)                        AS direct_usd,
       sum(CASE WHEN matched = 'correlation' THEN line_usd ELSE 0 END)                   AS correlated_usd,
       sum(CASE WHEN matched = 'none' THEN line_usd ELSE 0 END)                          AS unmatched_usd,
       sum(CASE WHEN kind = 'ad valorem' THEN line_usd * bound_rate ELSE 0 END)
           / nullif(sum(CASE WHEN kind = 'ad valorem' THEN line_usd ELSE 0 END), 0)      AS bound_weighted,
       sum(CASE WHEN kind = 'ad valorem' AND matched = 'direct' THEN line_usd * bound_rate ELSE 0 END)
           / nullif(sum(CASE WHEN kind = 'ad valorem' AND matched = 'direct' THEN line_usd ELSE 0 END), 0)
                                                                                         AS bound_weighted_direct
FROM rows_of
GROUP BY place, product_group
ORDER BY place, product_group;
