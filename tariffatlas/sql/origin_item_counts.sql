-- How much of the table of Section C is stored: items, US lines, US lines no longer in the stored schedule, how
-- many of those the concordance follows to a line of today, and how many lines of today they end on.
SELECT
    (SELECT count(*) FROM origin_item),
    (SELECT count(*) FROM origin_item_line WHERE party = 'usa' AND line != ''),
    (SELECT count(*) FROM origin_item_line l WHERE party = 'usa' AND line != ''
        AND NOT EXISTS (SELECT 1 FROM tariff_line t WHERE length(t.code) >= 8 AND substr(t.code, 1, 8) = l.line)),
    (SELECT count(DISTINCT l.line) FROM origin_item_line l JOIN origin_item_successor s ON s.section_c_line = l.line
        WHERE l.party = 'usa'
          AND EXISTS (SELECT 1 FROM tariff_line t WHERE length(t.code) >= 8 AND substr(t.code, 1, 8) = s.today_line)),
    (SELECT count(DISTINCT s.today_line) FROM origin_item_successor s);
