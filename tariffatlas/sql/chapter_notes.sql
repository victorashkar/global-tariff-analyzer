-- The chapter notes of USMCA Annex 4-B, Section B, for chapters 61 to 63, loaded from the dbt seed
-- warehouse/seeds/usmca_chapter_notes.csv (each row quoting its note from data/usmca/chapter4_annexes.txt). Codes
-- are kept as digits ('5508', '620520'); the space-separated lists of the seed become one row each.
CREATE TABLE usmca_chapter_note (
    key TEXT PRIMARY KEY,
    chapter TEXT NOT NULL,               -- '61', '62' or '63'
    note TEXT NOT NULL,                  -- 'Note 3', 'Note 5, second paragraph', 'Note to 6205.20-6205.30'
    position INTEGER NOT NULL,           -- the order printed
    kind TEXT NOT NULL,                  -- component, fabric, sewing_thread, pocket_bag, listed_fabrics
    asks_for TEXT NOT NULL,              -- the material the note names, in words
    needs TEXT NOT NULL,                 -- formed, formed_and_yarn, base_fabric, none
    months_after INTEGER NOT NULL,       -- months after entry into force (July 1, 2020) the note takes effect
    effective_from TEXT NOT NULL,        -- YYYY-MM-DD
    denim TEXT NOT NULL,                 -- 'yes': apparel of blue denim only; 'no': all other; '': either
    unless_words TEXT NOT NULL,          -- the goods of a not_for_unless code the note still reaches
    passage TEXT NOT NULL,
    source_url TEXT NOT NULL,
    quote TEXT NOT NULL
);

-- The codes of a note: 'good' (the note is printed for goods of these codes only), 'material' (the materials it
-- names), 'not_for' (goods it does not reach) and 'not_for_unless' (goods it reaches only when unless_words hold).
CREATE TABLE usmca_chapter_note_code (
    key TEXT NOT NULL REFERENCES usmca_chapter_note (key),
    role TEXT NOT NULL,
    prefix TEXT NOT NULL,
    PRIMARY KEY (key, role, prefix)
);
