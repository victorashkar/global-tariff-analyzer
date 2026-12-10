-- The line with exactly this code (digits only).
SELECT code, htsno, indent, description, full_description, unit, general, special, column_2
FROM tariff_line
WHERE code = :code;
