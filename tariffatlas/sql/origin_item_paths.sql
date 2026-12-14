-- The Party-specific tariff items whose US line in Section C was renumbered to the good's 8-digit line of today
-- (:code), with the path: item, then the columns of origin_item_successor. Two items can reach one line where
-- a revision merged their lines (8473.40.41 took in lines of 8473.10.aa and 8473.10.bb in 2017).
SELECT l.item, s.section_c_line, s.today_line, s.steps, s.path, s.changes, s.share, s.holds_more, s.entries
FROM origin_item_line l
JOIN origin_item_successor s ON s.section_c_line = l.line
WHERE l.party = 'usa' AND length(:code) >= 8 AND s.today_line = substr(:code, 1, 8)
ORDER BY l.item, s.section_c_line;
