-- How much of the table of Section C is stored: items, US lines, US lines no longer in the stored schedule.
SELECT
    (SELECT count(*) FROM origin_item),
    (SELECT count(*) FROM origin_item_line WHERE party = 'usa' AND line != ''),
    (SELECT count(*) FROM origin_item_line l WHERE party = 'usa' AND line != ''
        AND NOT EXISTS (SELECT 1 FROM tariff_line t WHERE length(t.code) >= 8 AND substr(t.code, 1, 8) = l.line));
