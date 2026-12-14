-- The lines of today one Section C line (:line, digits) ends on through the change records (the view
-- origin_item_successor over the seed section_c_concordance): no row for a line the concordance does not follow.
SELECT section_c_line, today_line, steps, path, changes, share, holds_more, entries
FROM origin_item_successor
WHERE section_c_line = :line
ORDER BY today_line;
