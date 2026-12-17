-- The walk, run once after the tables of bound_chain_schema.sql are filled (tariffatlas/bound_conversion.py). The
-- dbt models stg_hs_chains and int_bound_trade_lines and the PySpark job tariffatlas/spark/bound_rates.py take the
-- same steps.
--
-- hs_step: one edition to the next. An old code the WCO's Table II names goes to the new codes it prints; a code it
-- does not name did not change and keeps its number, if the new edition has it (a code the table forgets and the new
-- edition drops, such as HS2017's 8541.50, ends there).
CREATE TABLE hs_step AS
SELECT from_edition, to_edition, from_hs6, to_hs6 FROM hs_correlation
UNION
SELECT n.from_edition, n.to_edition, c.hs6, c.hs6
FROM hs6_code AS c
JOIN (SELECT DISTINCT from_edition, to_edition FROM hs_correlation) AS n ON n.from_edition = c.edition
WHERE EXISTS (SELECT 1 FROM hs6_code AS k WHERE k.edition = n.to_edition AND k.hs6 = c.hs6)
  AND NOT EXISTS (SELECT 1 FROM hs_correlation AS s WHERE s.from_edition = n.from_edition AND s.from_hs6 = c.hs6);
CREATE INDEX hs_step_from ON hs_step (from_edition, from_hs6);

-- hs_chain: every code of every edition before HS2022 followed step by step to the HS2022 codes it ends on, with
-- one path of codes it took (the first in order when there are several).
CREATE TABLE hs_chain AS
WITH RECURSIVE walk (start_edition, start_hs6, edition, hs6, path) AS (
    SELECT edition, hs6, edition, hs6, hs6 FROM hs6_code WHERE edition <> 'HS2022'
    UNION
    SELECT w.start_edition, w.start_hs6, s.to_edition, s.to_hs6, w.path || ' > ' || s.to_hs6
    FROM walk AS w
    JOIN hs_step AS s ON s.from_edition = w.edition AND s.from_hs6 = w.hs6
)
SELECT start_edition AS edition, start_hs6 AS hs6, hs6 AS hs2022, min(path) AS path
FROM walk
WHERE edition = 'HS2022'
GROUP BY start_edition, start_hs6, hs6;
CREATE INDEX hs_chain_new ON hs_chain (edition, hs2022);

-- bound_trade_line: what each place buys from the US, code by code (HS2022), put on the bound lines it falls under.
--   direct       the Schedule prints the code: one row per line, the code's dollars shared evenly among them
--   correlation  the Schedule does not print it, but codes it prints end on it (sources). From one source (a code
--                renumbered, or split into several new ones), the new code takes that code's lines as they are, its
--                dollars shared evenly among them. From several (merged), it is one row at the highest bound of
--                their lines (bound_low the lowest, so the range is kept), unbound if any of them is unbound and
--                per unit if any is, with differ = 1 when the bounds differ: 'merged, bounds differ'.
--   none         neither: no line to put the dollars on.
CREATE TABLE bound_printed AS
SELECT p.place, l.schedule, l.hs6, count(*) AS lines
FROM bound_line AS l JOIN bound_place AS p ON p.schedule = l.schedule
GROUP BY p.place, l.schedule, l.hs6;
CREATE UNIQUE INDEX bound_printed_code ON bound_printed (place, hs6);

CREATE TABLE bound_bought AS
SELECT e.place, p.schedule, b.hs_edition, e.hs6, e.value_usd,
       EXISTS (SELECT 1 FROM bound_printed AS d WHERE d.place = e.place AND d.hs6 = e.hs6) AS is_printed
FROM us_export AS e
JOIN bound_place AS p ON p.place = e.place
JOIN bound_edition AS b ON b.schedule = p.schedule
WHERE e.value_usd > 0;

CREATE TABLE bound_source AS
SELECT b.place, b.schedule, b.hs6, c.hs6 AS old_hs6, b.value_usd, pr.lines
FROM bound_bought AS b
JOIN hs_chain AS c ON c.edition = b.hs_edition AND c.hs2022 = b.hs6
JOIN bound_printed AS pr ON pr.place = b.place AND pr.hs6 = c.hs6
WHERE NOT b.is_printed;
CREATE INDEX bound_source_code ON bound_source (place, hs6);

CREATE TABLE bound_source_count AS
SELECT place, hs6, count(*) AS sources, group_concat(old_hs6, ' ') AS old_codes
FROM (SELECT place, hs6, old_hs6 FROM bound_source ORDER BY place, hs6, old_hs6)
GROUP BY place, hs6;
CREATE UNIQUE INDEX bound_source_count_code ON bound_source_count (place, hs6);

CREATE TABLE bound_trade_line AS
SELECT b.place, b.hs6, 'direct' AS matched, b.hs6 AS old_codes, 1 AS sources, l.line, l.kind, l.bound_rate,
       l.bound_rate AS bound_low, 0 AS differ, b.value_usd, b.value_usd / n.lines AS line_usd
FROM bound_bought AS b
JOIN bound_printed AS n ON n.place = b.place AND n.hs6 = b.hs6
JOIN bound_line AS l ON l.schedule = b.schedule AND l.hs6 = b.hs6
WHERE b.is_printed
UNION ALL
SELECT s.place, s.hs6, 'correlation', c.old_codes, 1, l.line, l.kind, l.bound_rate, l.bound_rate, 0, s.value_usd,
       s.value_usd / s.lines
FROM bound_source AS s
JOIN bound_source_count AS c ON c.place = s.place AND c.hs6 = s.hs6 AND c.sources = 1
JOIN bound_line AS l ON l.schedule = s.schedule AND l.hs6 = s.old_hs6
UNION ALL
SELECT s.place, s.hs6, 'correlation', c.old_codes, c.sources, NULL,
       CASE WHEN max(l.kind = 'unbound') = 1 THEN 'unbound'
            WHEN max(l.kind = 'non ad valorem') = 1 THEN 'non ad valorem' ELSE 'ad valorem' END,
       CASE WHEN max(l.kind <> 'ad valorem') = 0 THEN max(l.bound_rate) END,
       CASE WHEN max(l.kind <> 'ad valorem') = 0 THEN min(l.bound_rate) END,
       CASE WHEN max(l.kind <> 'ad valorem') = 0 AND max(l.bound_rate) > min(l.bound_rate) THEN 1 ELSE 0 END,
       s.value_usd, s.value_usd
FROM bound_source AS s
JOIN bound_source_count AS c ON c.place = s.place AND c.hs6 = s.hs6 AND c.sources > 1
JOIN bound_line AS l ON l.schedule = s.schedule AND l.hs6 = s.old_hs6
GROUP BY s.place, s.hs6, c.old_codes, c.sources, s.value_usd
UNION ALL
SELECT b.place, b.hs6, 'none', NULL, 0, NULL, NULL, NULL, NULL, 0, b.value_usd, b.value_usd
FROM bound_bought AS b
WHERE NOT b.is_printed
  AND NOT EXISTS (SELECT 1 FROM bound_source_count AS s WHERE s.place = b.place AND s.hs6 = b.hs6);
CREATE INDEX bound_trade_line_place ON bound_trade_line (place, hs6);
