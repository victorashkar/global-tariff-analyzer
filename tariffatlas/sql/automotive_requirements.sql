-- The thresholds the Appendix sets one vehicle (:vehicle, 'passenger vehicle' or 'light truck'): its own rows and
-- those it shares with the other ('both'), as the dbt model stg_automotive_requirements gives them, one row per
-- measure with the provision and the words it is quoted from.
SELECT measure, test, bound, value, unit, provision, quote
FROM automotive_threshold
WHERE vehicle = :vehicle OR vehicle = 'both'
ORDER BY CASE test WHEN 'regional value content' THEN 1 WHEN 'core parts' THEN 2 WHEN 'steel and aluminum' THEN 3
                   ELSE 4 END, measure;
