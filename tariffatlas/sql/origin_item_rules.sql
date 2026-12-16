-- Rules printed for Party-specific tariff items (1901.10.aa) of the good's subheading, and of any item whose US line
-- in Section C was renumbered to the good's line of today. applies is 1 when the good's US 8-digit line is one of
-- the item's lines, as Section C prints them or as the change records renumbered them (origin_item_successor): the
-- item's rule is then the good's rule, in place of the subheading's (Annex 4-B, Section A(c)). applies is 0 when
-- the good's line is not one of the item's, or the good is given with 6 digits only; such a rule is quoted, not
-- applied. partial is 1 when the table marks that line "ex.", or when today's line also holds goods that were never
-- the item's: only part of it is the item.
WITH good_items AS (
    SELECT l.item, l.partial
    FROM origin_item_line l
    WHERE l.party = 'usa' AND length(:code) >= 8 AND l.line = substr(:code, 1, 8)
    UNION ALL
    SELECT l.item, CASE WHEN s.holds_more != '' THEN 1 ELSE l.partial END
    FROM origin_item_line l
    JOIN origin_item_successor s ON s.section_c_line = l.line
    WHERE l.party = 'usa' AND length(:code) >= 8 AND s.today_line = substr(:code, 1, 8)
)
SELECT r.rule_id, r.first, r.last, r.level, r.chapter, r.chapter_title, r.scope, r.note, r.vehicle_note, r.rule_text,
       r.rvc_role,
       EXISTS (SELECT 1 FROM good_items g WHERE g.item = r.first) AS applies,
       COALESCE((SELECT max(g.partial) FROM good_items g WHERE g.item = r.first), 0) AS partial
FROM origin_rule r
WHERE r.agreement = 'USMCA' AND r.level = 'tariff item'
  AND (substr(r.first, 1, 6) = substr(:code, 1, 6) OR r.first IN (SELECT item FROM good_items))
ORDER BY applies DESC, r.rule_id;
