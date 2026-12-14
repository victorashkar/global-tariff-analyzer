-- The Appendix to USMCA Annex 4-B for passenger vehicles and light trucks, loaded from the dbt seeds
-- warehouse/seeds/automotive_core_parts.csv (Table A.1) and automotive_thresholds.csv (the thresholds of Articles 3,
-- 6 and 7, each with the words it is quoted from). Subheadings are kept as digits ('840731').
CREATE TABLE automotive_core_part (
    position INTEGER NOT NULL,
    subheading TEXT PRIMARY KEY,         -- digits of the HS 2012 subheading
    printed TEXT NOT NULL,               -- '8407.31'
    ex INTEGER NOT NULL,                 -- 1: the table marks it "Ex", only the goods its description names
    description TEXT NOT NULL,
    table_row TEXT NOT NULL              -- the row as stored in data/usmca/appendix_automotive.txt
);

CREATE TABLE automotive_threshold (
    test TEXT NOT NULL,
    measure TEXT NOT NULL,
    vehicle TEXT NOT NULL,               -- 'passenger vehicle', 'light truck' or 'both'
    bound TEXT NOT NULL,                 -- 'at least' or 'at most'
    value REAL NOT NULL,
    unit TEXT NOT NULL,
    provision TEXT NOT NULL,
    quote TEXT NOT NULL,
    PRIMARY KEY (measure, vehicle)
);
