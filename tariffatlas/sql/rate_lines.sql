-- The line that prints the ordinary rate of each 8-digit subheading, for the Spark job
-- (tariffatlas/spark/ordinary_rates.py). Same rows as the CTE `subheading` of ordinary_rates.sql, for every code.
SELECT code, general FROM tariff_line WHERE length(code) >= 8 AND general <> '' ORDER BY code;
