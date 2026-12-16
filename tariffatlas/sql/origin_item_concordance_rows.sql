-- Every step's end of the concordance, for the Concordance sheet of the origin workbook: the item, its Section C line,
-- the line of today it ends on (origin_item_successor) and whether the annex prints a rule for the item itself
-- (has_rule = 0: a good of it takes its subheading's rule, the item only narrows an exception). Ordered by the
-- Section C line, so the first row of a line two items reach is the lower item. The lines of the three items Section C
-- leaves out (origin_item_supplement) are General Note 11's, not Section C's, and are not rows of the sheet.
SELECT i.item, i.printed, i.description, s.section_c_line, s.today_line, s.steps, s.path, s.changes, s.share,
       s.holds_more, s.entries,
       EXISTS (SELECT 1 FROM origin_rule r WHERE r.agreement = 'USMCA' AND r.level = 'tariff item' AND r.first = i.item)
           AS has_rule
FROM origin_item_line l
JOIN origin_item i ON i.item = l.item
JOIN origin_item_successor s ON s.section_c_line = l.line
WHERE l.party = 'usa' AND i.item NOT IN (SELECT item FROM origin_item_supplement)
ORDER BY l.line, s.today_line;
