-- Orders on goods of one origin (or of any origin when :iso3 is NULL) whose scope names an HTS number that matches the code by prefix:
-- a listed number covers every line that starts with it (8202.39 covers 8202.39.00.40), and a code of
-- six digits or more also finds the orders that list a line under it, since part of it may be covered.
SELECT o.case_number, o.kind, o.country, o.product, o.order_date, o.document_number, o.document_title,
       o.document_date, o.url, group_concat(c.printed, ', ') AS listed
FROM adcvd_order AS o
JOIN adcvd_code AS c ON c.case_number = o.case_number
WHERE (:iso3 IS NULL OR o.iso3 = :iso3)
  AND (:code LIKE c.hts_prefix || '%'
       OR (length(:code) >= 6 AND c.hts_prefix LIKE :code || '%'))
GROUP BY o.case_number
ORDER BY o.kind, o.case_number;
