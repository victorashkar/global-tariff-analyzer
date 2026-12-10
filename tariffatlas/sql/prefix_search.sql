-- Lines whose code starts with the digits typed so far, in schedule order.
SELECT code, htsno, full_description, unit, general
FROM tariff_line
WHERE code LIKE :prefix || '%'
  AND length(code) >= 8
ORDER BY code
LIMIT :limit;
