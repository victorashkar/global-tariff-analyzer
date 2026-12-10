-- The 8-digit line above a 10-digit statistical line, when it prints a rate.
-- The legal rate is set on the 8-digit subheading; the two extra digits are for statistics only.
SELECT code, htsno, indent, description, full_description, unit, general, special, column_2
FROM tariff_line
WHERE code = substr(:code, 1, 8)
  AND length(:code) = 10
  AND general <> '';
