-- The chapter notes of USMCA Annex 4-B that a good of :code (digits) is under, in the order printed: every note of
-- its chapter, less a note printed for other goods of the chapter (6205.20-6205.30, 6207.11). For each, whether the
-- good's code is one the note says it does not reach (not_for) or reaches only for some goods (not_for_unless), and
-- the material codes it names, space-separated ('' for any). The origin page, the workbook and the brief read these
-- rows (customs/chapter_notes.py).
SELECT n.key, n.chapter, n.note, n.position, n.kind, n.asks_for, n.needs, n.months_after, n.effective_from, n.denim,
       n.unless_words, n.passage, n.source_url, n.quote,
       COALESCE((SELECT group_concat(c.prefix, ' ') FROM usmca_chapter_note_code AS c
                 WHERE c.key = n.key AND c.role = 'material'), '') AS material_codes,
       EXISTS (SELECT 1 FROM usmca_chapter_note_code AS c
               WHERE c.key = n.key AND c.role = 'not_for' AND :code LIKE c.prefix || '%') AS not_for,
       EXISTS (SELECT 1 FROM usmca_chapter_note_code AS c
               WHERE c.key = n.key AND c.role = 'not_for_unless' AND :code LIKE c.prefix || '%') AS not_for_unless
FROM usmca_chapter_note AS n
WHERE n.chapter = substr(:code, 1, 2)
  AND (NOT EXISTS (SELECT 1 FROM usmca_chapter_note_code AS c WHERE c.key = n.key AND c.role = 'good')
       OR EXISTS (SELECT 1 FROM usmca_chapter_note_code AS c
                  WHERE c.key = n.key AND c.role = 'good' AND :code LIKE c.prefix || '%'))
ORDER BY n.position;
