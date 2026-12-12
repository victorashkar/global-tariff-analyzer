-- The Party-specific tariff items of a subheading (or the one item named), each with the US 8-digit lines the
-- table of Section C gives it, and whether each line is still in the stored schedule: the table is in HS 2012,
-- and lines renumbered since are in it under their old numbers.
SELECT i.item, i.printed, i.description, l.line, l.printed, l.partial, t.code IS NOT NULL AS in_schedule
FROM origin_item i
JOIN origin_item_line l ON l.item = i.item AND l.party = 'usa'
LEFT JOIN (SELECT DISTINCT substr(code, 1, 8) AS code FROM tariff_line WHERE length(code) >= 8) t ON t.code = l.line
WHERE (:item != '' AND i.item = :item) OR (:item = '' AND substr(i.item, 1, 6) = substr(:code, 1, 6))
ORDER BY i.item, l.line;
