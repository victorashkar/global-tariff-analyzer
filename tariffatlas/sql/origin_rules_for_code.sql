-- One agreement's rules for a good's code (digits, 6 to 10): those of the narrowest printed code or range that
-- holds it, one row per scope. A rule on a heading (4 digits) gives way to one on a subheading (6), as
-- Section A(c) of Annex 4-B says. Rules on Party-specific tariff items (letters) are listed apart.
WITH matching AS (
    SELECT * FROM origin_rule
    WHERE agreement = :agreement AND level != 'tariff item' AND substr(:code, 1, length(first)) BETWEEN first AND last
)
SELECT rule_id, first, last, level, chapter, chapter_title, scope, note, vehicle_note, rule_text, rvc_role
FROM matching
WHERE length(first) = (SELECT max(length(first)) FROM matching)
ORDER BY rule_id;
