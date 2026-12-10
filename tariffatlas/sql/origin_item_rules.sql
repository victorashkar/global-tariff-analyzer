-- Rules printed for Party-specific tariff items (1901.10.aa) of the good's subheading. Which US 8-digit
-- lines an item stands for is in the table of Section C of the annex, which is not read; the page quotes these.
SELECT rule_id, first, last, level, chapter, chapter_title, scope, note, vehicle_note, rule_text, rvc_role
FROM origin_rule
WHERE level = 'tariff item' AND substr(first, 1, 6) = substr(:code, 1, 6)
ORDER BY rule_id;
