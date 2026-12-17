-- The list entries of notes 50 and 52 that name one 10-digit statistical line, with each country-wide heading they
-- lift, for the Spark step tariffatlas/spark/covered_shares_hts10.py: lifted_lists.sql leaves them out (trade by
-- 6-digit code cannot see them), and the step adds them where it reads Census's 10-digit lines.
SELECT l.lifts AS heading, e.hts_prefix, e.condition_text
FROM exemption AS e JOIN exemption_lifts AS l ON l.heading = e.heading
WHERE length(e.hts_prefix) = 10
ORDER BY l.lifts, e.hts_prefix;
