-- How much of the table of Section C is stored: items, US lines, US lines no longer in the stored schedule, how
-- many of those the concordance follows to a line of today, and how many lines of today they end on; then the items
-- the rules name that Section C leaves out (origin_item_supplement) and their US lines from HTSUS General Note 11.
WITH section_c_line AS (
    SELECT l.* FROM origin_item_line l
    WHERE l.party = 'usa' AND l.line != '' AND l.item NOT IN (SELECT item FROM origin_item_supplement)
)
SELECT
    (SELECT count(*) FROM origin_item WHERE item NOT IN (SELECT item FROM origin_item_supplement)),
    (SELECT count(*) FROM section_c_line),
    (SELECT count(*) FROM section_c_line l
        WHERE NOT EXISTS (SELECT 1 FROM tariff_line t WHERE length(t.code) >= 8 AND substr(t.code, 1, 8) = l.line)),
    (SELECT count(DISTINCT l.line) FROM section_c_line l JOIN origin_item_successor s ON s.section_c_line = l.line
        WHERE EXISTS (SELECT 1 FROM tariff_line t WHERE length(t.code) >= 8 AND substr(t.code, 1, 8) = s.today_line)),
    (SELECT count(DISTINCT s.today_line) FROM origin_item_successor s
        WHERE s.section_c_line IN (SELECT line FROM section_c_line)),
    (SELECT count(*) FROM origin_item_supplement),
    (SELECT count(*) FROM origin_item_line WHERE party = 'usa' AND item IN (SELECT item FROM origin_item_supplement));
