-- The tables the walk from a WTO Schedule's HS edition to HS2022 reads (tariffatlas/bound_conversion.py), in their
-- own in-memory database: the WCO's correlation pairs (the dbt seed hs_correlations), the 6-digit codes of each
-- edition (data/hs/hs6_codes.csv), the Schedules' tariff lines, the places they bind and their editions
-- (data/wto/), what each place buys from the US by HS2022 code, and the WITS product groups by chapter.
CREATE TABLE hs_correlation (
    from_edition  TEXT NOT NULL,            -- HS2002
    to_edition    TEXT NOT NULL,            -- HS2007, the next edition
    from_hs6      TEXT NOT NULL,
    to_hs6        TEXT NOT NULL,
    partial       INTEGER NOT NULL,         -- 1 when the table prints the new code "ex": it takes part of the old
    relation      TEXT NOT NULL,            -- 1:1, 1:n, n:1 or n:n within the table
    page          INTEGER NOT NULL
);
CREATE INDEX hs_correlation_from ON hs_correlation (from_edition, from_hs6);

CREATE TABLE hs6_code (
    edition  TEXT NOT NULL,
    hs6      TEXT NOT NULL,
    PRIMARY KEY (edition, hs6)
);

CREATE TABLE bound_line (
    schedule    TEXT NOT NULL,
    line        TEXT NOT NULL,
    hs6         TEXT NOT NULL,
    kind        TEXT NOT NULL,              -- ad valorem, non ad valorem or unbound
    bound_rate  REAL,
    PRIMARY KEY (schedule, line)
);
CREATE INDEX bound_line_code ON bound_line (schedule, hs6);

CREATE TABLE bound_place (
    schedule  TEXT NOT NULL,
    place     TEXT NOT NULL PRIMARY KEY
);

CREATE TABLE bound_edition (
    schedule    TEXT NOT NULL PRIMARY KEY,
    hs_edition  TEXT NOT NULL               -- HS2007: the edition the Schedule is printed in
);

CREATE TABLE us_export (
    place      TEXT NOT NULL,
    year       INTEGER NOT NULL,
    hs6        TEXT NOT NULL,               -- HS2022
    value_usd  REAL NOT NULL,
    PRIMARY KEY (place, hs6)
);

CREATE TABLE product_group (
    first_chapter  TEXT NOT NULL,
    last_chapter   TEXT NOT NULL,
    product_group  TEXT NOT NULL
);
