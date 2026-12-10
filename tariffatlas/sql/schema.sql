-- The US tariff schedule, chapters 1 to 97, as loaded at start from data/hts/chapters.jsonl.
-- Codes are kept as digits only (0101210010); htsno keeps the dotted form the schedule prints.

CREATE TABLE tariff_line (
    code             TEXT PRIMARY KEY,      -- 4, 6, 8 or 10 digits
    htsno            TEXT NOT NULL,         -- 0101.21.00.10
    indent           INTEGER NOT NULL,      -- depth in the printed schedule
    description      TEXT NOT NULL,         -- the line's own words ("Males")
    full_description TEXT NOT NULL,         -- with every heading above it, joined by " > "
    unit             TEXT NOT NULL,         -- unit(s) of quantity for statistics, e.g. "No." or "doz., kg"
    general          TEXT NOT NULL,         -- column 1 general: the ordinary (normal trade relations) rate
    special          TEXT NOT NULL,         -- column 1 special: rates under agreements and programs, as printed
    column_2         TEXT NOT NULL          -- column 2: the rate for countries without normal trade relations
);

-- One row per program named in a line's special column, with the rate printed for it.
CREATE TABLE special_program (
    code     TEXT NOT NULL REFERENCES tariff_line (code),
    program  TEXT NOT NULL,                 -- indicator as printed: A, A*, AU, KR, P, S, S+ ...
    rate     TEXT NOT NULL,                 -- "Free", "3%", or "See 9823.10.01-9823.10.45"
    PRIMARY KEY (code, program)
);

-- What each indicator stands for (HTS general note 3(c)(i)).
CREATE TABLE program (
    program  TEXT PRIMARY KEY,
    name     TEXT NOT NULL
);

-- The partner countries of the free trade agreements, so that an origin finds its program.
-- Preference programs with long lists of beneficiaries (GSP, AGOA, the Caribbean Basin acts)
-- are not listed: their lists change and are not in the stored data.
CREATE TABLE program_country (
    program  TEXT NOT NULL REFERENCES program (program),
    iso3     TEXT NOT NULL,
    PRIMARY KEY (program, iso3)
);
