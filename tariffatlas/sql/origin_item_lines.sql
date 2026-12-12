-- Every line of every Party in the table of Section C, for the Items sheet of the origin workbook and the
-- counts on the page: item, party, line, printed, partial.
SELECT item, party, line, printed, partial
FROM origin_item_line
WHERE item = :item
ORDER BY CASE party WHEN 'canada' THEN 1 WHEN 'usa' THEN 2 ELSE 3 END, rowid;
