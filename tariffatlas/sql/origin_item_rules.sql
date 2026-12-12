-- Rules printed for Party-specific tariff items (1901.10.aa) of the good's subheading. applies is 1 when the
-- table of Section C lists the good's US 8-digit line under the item: the item's rule is then the good's rule,
-- in place of the subheading's (Annex 4-B, Section A(c)). applies is 0 when the good's line is not one of the
-- item's, or the good is given with 6 digits only; such a rule is quoted, not applied. partial is 1 when the
-- table marks that line "ex.": only part of it is the item.
SELECT r.rule_id, r.first, r.last, r.level, r.chapter, r.chapter_title, r.scope, r.note, r.vehicle_note, r.rule_text,
       r.rvc_role,
       EXISTS (SELECT 1 FROM origin_item_line l
               WHERE l.item = r.first AND l.party = 'usa' AND length(:code) >= 8 AND l.line = substr(:code, 1, 8)) AS applies,
       COALESCE((SELECT max(l.partial) FROM origin_item_line l
                 WHERE l.item = r.first AND l.party = 'usa' AND l.line = substr(:code, 1, 8)), 0) AS partial
FROM origin_rule r
WHERE r.level = 'tariff item' AND substr(r.first, 1, 6) = substr(:code, 1, 6)
ORDER BY applies DESC, r.rule_id;
