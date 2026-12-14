-- The Party-specific tariff items of a subheading (or the one item named), each with the US 8-digit lines the
-- table of Section C gives it, and whether each line is still in the stored schedule: the table is in HS 2012,
-- and lines renumbered since are in it under their old numbers. For the three items Section C leaves out, the lines
-- are those HTSUS General Note 11 prints, and the last five columns say where they and the description were read
-- (origin_item_supplement); they are null for an item of Section C.
SELECT i.item, i.printed, i.description, l.line, l.printed, l.partial, t.code IS NOT NULL AS in_schedule,
       s.description_source, s.mentioned_in, s.lines_source, s.lines_quote, s.note
FROM origin_item i
JOIN origin_item_line l ON l.item = i.item AND l.party = 'usa'
LEFT JOIN (SELECT DISTINCT substr(code, 1, 8) AS code FROM tariff_line WHERE length(code) >= 8) t ON t.code = l.line
LEFT JOIN origin_item_supplement s ON s.item = i.item
WHERE (:item != '' AND i.item = :item) OR (:item = '' AND substr(i.item, 1, 6) = substr(:code, 1, 6))
ORDER BY i.item, l.line;
