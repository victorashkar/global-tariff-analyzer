-- Every list entry of notes 50 and 52 with each country-wide heading it lifts, for the Spark job
-- (tariffatlas/spark/covered_shares.py). Same rows as the CTE `lifting` of exempt_trade.sql, for every
-- heading at once: 10-digit entries are left out, since trade is not known below 6 digits.
SELECT l.lifts AS heading, e.hts_prefix, e.condition_text
FROM exemption AS e JOIN exemption_lifts AS l ON l.heading = e.heading
WHERE length(e.hts_prefix) <= 8
ORDER BY l.lifts, e.hts_prefix;
