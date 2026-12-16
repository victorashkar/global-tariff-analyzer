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

-- Goods lists of US notes 50 and 52 to chapter 99, as read by tariffatlas/sources/notes.py.
-- One row per list entry. A code is out of reach of a heading when the heading is lifted by the
-- entry's exception heading (table exemption_lifts) and the code starts with the entry's digits,
-- so an 8-digit entry covers every 10-digit line under it. An empty prefix is an exception for
-- every code of the origin (Canada and Mexico under USMCA), which only its condition can decide.
CREATE TABLE exemption (
    note           TEXT NOT NULL,           -- 50 or 52
    subdivision    TEXT NOT NULL,           -- "(b)", "(j)(4)(i)": where in the note the list is
    heading        TEXT NOT NULL,           -- the exception heading the note names, e.g. 9903.05.86
    hts_prefix     TEXT NOT NULL,           -- digits of the listed code; '' for any code
    entry          TEXT NOT NULL,           -- the listed code as printed, e.g. 0201.20.04
    condition_text TEXT NOT NULL,           -- what the goods must also be; '' when the code alone decides
    source_quote   TEXT NOT NULL            -- the note's words that make the exception
);
CREATE INDEX exemption_prefix ON exemption (hts_prefix);

-- Which country-wide headings each exception heading removes ("the duties imposed by headings
-- 9903.05.20–9903.05.84 shall not apply"), with ranges written out.
CREATE TABLE exemption_lifts (
    heading  TEXT NOT NULL,                 -- the exception heading
    lifts    TEXT NOT NULL,                 -- a heading whose duty it removes
    PRIMARY KEY (heading, lifts)
);

-- US imports by 6-digit HS code from one partner in one year (UN Comtrade, as the US reports them), with the
-- net weight in kilograms and the quantity in the unit of Comtrade's code (5 items, 7 liters, 8 kg, ...).
CREATE TABLE code_trade (
    partner        TEXT NOT NULL,           -- iso3
    year           INTEGER NOT NULL,
    hs6            TEXT NOT NULL,
    value_usd      REAL NOT NULL,
    net_wgt_kg     REAL,                    -- NULL when Comtrade gives none
    qty            REAL,
    qty_unit_code  INTEGER,                 -- comtrade.QUANTITY_UNITS; -1 when it has none
    PRIMARY KEY (partner, year, hs6)
);

-- Each partner's US imports over all goods at FOB over the same at CIF (UN Comtrade's totals,
-- data/comtrade/totals.csv; the rule of the dbt model int_valuation_basis). code_trade is CIF; a unit value times
-- fob_to_cif is at FOB, the customs value US duty is charged on.
CREATE TABLE valuation_basis (
    partner     TEXT NOT NULL,
    year        INTEGER NOT NULL,
    fob_to_cif  REAL NOT NULL,
    PRIMARY KEY (partner, year)
);

-- Census's general imports by partner, year and 6-digit code at customs value and CIF value, the 10-digit lines of
-- data/census/charges_hts10.csv added up (the rule of the dbt model int_census_charges_hs6), for the years of
-- code_trade only. customs_usd / cif_usd is the code's own FOB / CIF, which the AVEs take where it exists
-- (freight_by_code.sql; valuation_basis where Census has no line).
CREATE TABLE census_charge (
    partner      TEXT NOT NULL,
    year         INTEGER NOT NULL,
    hs6          TEXT NOT NULL,
    customs_usd  INTEGER NOT NULL,
    cif_usd      INTEGER NOT NULL,
    PRIMARY KEY (partner, year, hs6)
);

-- The 16 WITS product groups by HS chapter, so that code-level trade adds up to the groups of
-- the WITS tables the scenario starts from.
CREATE TABLE wits_group (
    first_chapter  TEXT NOT NULL,
    last_chapter   TEXT NOT NULL,
    product_group  TEXT NOT NULL
);
INSERT INTO wits_group VALUES
    ('01', '05', 'Animal'), ('06', '15', 'Vegetable'), ('16', '24', 'Food Products'), ('25', '26', 'Minerals'),
    ('27', '27', 'Fuels'), ('28', '38', 'Chemicals'), ('39', '40', 'Plastic or Rubber'),
    ('41', '43', 'Hides and Skins'), ('44', '49', 'Wood'), ('50', '63', 'Textiles and Clothing'),
    ('64', '67', 'Footwear'), ('68', '71', 'Stone and Glass'), ('72', '83', 'Metals'),
    ('84', '85', 'Mach and Elec'), ('86', '89', 'Transportation'), ('90', '99', 'Miscellaneous');

-- Commerce's antidumping (A-) and countervailing (C-) duty orders in force, as read by
-- tariffatlas/sources/adcvd.py from ITA's case list and the Federal Register notice that prints each scope.
CREATE TABLE adcvd_order (
    case_number      TEXT PRIMARY KEY,      -- A-570-900
    kind             TEXT NOT NULL,         -- antidumping or countervailing
    iso3             TEXT NOT NULL,         -- the origin the order covers
    country          TEXT NOT NULL,         -- as ITA names it
    product          TEXT NOT NULL,         -- as ITA names it
    order_date       TEXT NOT NULL,         -- YYYY-MM-DD the order was published; '' when no stored notice says
    document_number  TEXT NOT NULL,         -- the Federal Register notice whose scope gave the codes
    document_title   TEXT NOT NULL,
    document_date    TEXT NOT NULL,
    url              TEXT NOT NULL
);

-- The HTS numbers each order's scope names. They are a guide; the written scope decides.
CREATE TABLE adcvd_code (
    case_number  TEXT NOT NULL REFERENCES adcvd_order (case_number),
    hts_prefix   TEXT NOT NULL,             -- digits: 8202390000, 82023900 or 820239
    printed      TEXT NOT NULL,             -- as the notice prints it: 8202.39.00.00
    PRIMARY KEY (case_number, hts_prefix)
);
CREATE INDEX adcvd_code_prefix ON adcvd_code (hts_prefix);

-- The notices that set cash deposit rates under an order, as read by tariffatlas/sources/deposit_rates.py:
-- the final results of an administrative (or new shipper) review, or the order or final determination that
-- began it. One row per case and notice; a notice that covers several countries has a row for each case.
CREATE TABLE deposit_notice (
    case_number       TEXT NOT NULL,         -- A-570-016
    document_number   TEXT NOT NULL,         -- the Federal Register document
    document_title    TEXT NOT NULL,
    document_date     TEXT NOT NULL,         -- YYYY-MM-DD published
    url               TEXT NOT NULL,
    segment           TEXT NOT NULL,         -- review or investigation
    period_start      TEXT NOT NULL,         -- the period of review (or investigation); '' when not stated
    period_end        TEXT NOT NULL,
    all_others_rate   REAL,                  -- the rate for every producer and exporter without one; NULL if not stated
    all_others_unit   TEXT NOT NULL,         -- percent or USD/kg; '' when no all-others rate is stated
    all_others_basis  TEXT NOT NULL,         -- 'all-others rate' or, in a non-market economy, 'China-wide entity'
    all_others_quote  TEXT NOT NULL,         -- the table row or sentence that states it, as printed; '' when none
    all_others_paragraph TEXT NOT NULL,      -- the heading it is printed under
    PRIMARY KEY (case_number, document_number)
);

-- One row per company (or exporter and producer pair) and notice. company_key ties the same company
-- across notices that spell it differently: the first company named, in lower-case letters and digits.
CREATE TABLE deposit_rate (
    case_number      TEXT NOT NULL,
    document_number  TEXT NOT NULL,
    exporter         TEXT NOT NULL,          -- the company, as printed; in a two-column table, the exporter
    producer         TEXT NOT NULL,          -- '' when the table has one column of names (exporter or producer)
    company_key      TEXT NOT NULL,
    rate             REAL NOT NULL,          -- percent of entered value, or US dollars per kilogram
    unit             TEXT NOT NULL,          -- percent or USD/kg
    kind             TEXT NOT NULL,          -- company, or non-selected (the rate of the companies listed in
                                             -- the notice's appendix, deposit_appendix_company)
    quote            TEXT NOT NULL,          -- the table row or sentence that states the rate, as printed
    paragraph        TEXT NOT NULL,          -- where: the table's heading, the country section, or the paragraph
                                             -- heading over the sentence
    source           TEXT NOT NULL,          -- table, or text (a rate stated in a sentence of a notice with no table)
    PRIMARY KEY (case_number, document_number, company_key),
    FOREIGN KEY (case_number, document_number) REFERENCES deposit_notice (case_number, document_number)
);
CREATE INDEX deposit_rate_case ON deposit_rate (case_number);

-- The companies a review did not examine one by one, by name, from the appendix of its final results ("Companies
-- Not Selected for Individual Examination"). They pay the notice's rate for those companies: its deposit_rate
-- row of kind non-selected, joined by case and notice (deposit_rates_for_case.sql).
CREATE TABLE deposit_appendix_company (
    case_number      TEXT NOT NULL,
    document_number  TEXT NOT NULL,
    position         INTEGER NOT NULL,       -- the item's number in the appendix list
    company          TEXT NOT NULL,          -- one name of the item: an item naming several (affiliates collapsed
                                             -- into one entity, trade names) has a row for each, split at ';'.
                                             -- In a list of exporter and producer pairs, the exporter
    producer         TEXT NOT NULL,          -- the producer of a pair; '' in a list of single companies
    company_key      TEXT NOT NULL,          -- as in deposit_rate
    listed_as        TEXT NOT NULL,          -- the whole item, as printed
    heading          TEXT NOT NULL,          -- the appendix heading, as printed
    PRIMARY KEY (case_number, document_number, position, company_key),
    FOREIGN KEY (case_number, document_number) REFERENCES deposit_notice (case_number, document_number)
);
CREATE INDEX deposit_appendix_company_case ON deposit_appendix_company (case_number);

-- Product-specific rules of origin: USMCA's (Annex 4-B, Section B), as read by tariffatlas/sources/usmca.py, and
-- KORUS's (Annex 6-A) and CAFTA-DR's (Annex 4.1), from the dbt seed warehouse/seeds/fta_origin_rules.csv
-- (tariffatlas/sources/fta_rules.py). One row per printed rule: a code or a range of codes, and, where the annex
-- splits a code's goods ("For a good of subheading 8408.20 for use in a heavy truck:"), one row per scope.
CREATE TABLE origin_rule (
    rule_id        INTEGER PRIMARY KEY,
    first          TEXT NOT NULL,           -- digits of the first code: 0405, 840290, 190110aa
    last           TEXT NOT NULL,           -- digits of the last code of the range (= first for one code)
    level          TEXT NOT NULL,           -- heading, subheading or tariff item (Party-specific, letters)
    chapter        TEXT NOT NULL,           -- 04
    chapter_title  TEXT NOT NULL,
    scope          TEXT NOT NULL,           -- '' or the words that limit the rule to some goods of the code
    note           TEXT NOT NULL,           -- the annex's note on the rule, if any
    vehicle_note   INTEGER NOT NULL,        -- 1 when a footnote sends goods for vehicles of chapter 87 to the Appendix
    rule_text      TEXT NOT NULL,           -- the rule as printed
    rvc_role       TEXT NOT NULL,           -- none, addition (every way needs RVC) or alternative (some ways do)
    agreement      TEXT NOT NULL            -- USMCA, KORUS or CAFTA-DR
);
CREATE INDEX origin_rule_agreement ON origin_rule (agreement, level);

-- The alternatives of a rule, joined by "or" in the annex. A good meets the rule when it meets any one.
CREATE TABLE origin_alternative (
    rule_id                INTEGER NOT NULL REFERENCES origin_rule (rule_id),
    position               INTEGER NOT NULL,
    alternative_text       TEXT NOT NULL,   -- quoted on the page
    shift                  TEXT,            -- chapter, heading, subheading, tariff item, group; NULL: no change asked
    within                 TEXT,            -- subheading, heading or group: materials may also come from within it
    rvc_transaction_value  REAL,            -- percent; NULL when the alternative asks no value content
    rvc_net_cost           REAL,
    condition_text         TEXT NOT NULL,   -- a further condition this program does not check ('' if none)
    applies_to             TEXT NOT NULL,   -- the target's words when they narrow the good ('' if none)
    parsed                 INTEGER NOT NULL,-- 0: the words did not fit the grammar; quoted, not applied
    rvc_build_up           REAL,            -- percent, KORUS and CAFTA-DR: VOM / AV
    rvc_build_down         REAL,            -- percent, KORUS and CAFTA-DR: (AV - VNM) / AV
    PRIMARY KEY (rule_id, position)
);

-- Codes an alternative lets a material come from anyway (also) or forbids (except), as digit ranges.
CREATE TABLE origin_code (
    rule_id   INTEGER NOT NULL,
    position  INTEGER NOT NULL,
    role      TEXT NOT NULL,                -- also or except
    low       TEXT NOT NULL,                -- 3823, 190190aa, 54 (a chapter)
    high      TEXT NOT NULL,
    FOREIGN KEY (rule_id, position) REFERENCES origin_alternative (rule_id, position)
);
CREATE INDEX origin_code_rule ON origin_code (rule_id, position);

-- Annex 4-B, Section C: which 8-digit lines of each Party's schedule (HS 2012) a Party-specific tariff item of
-- the rules stands for, as read by tariffatlas/sources/usmca.py (parse_section_c). Section A(a) of the annex
-- sends the letters (1901.10.aa) to this table, and A(c) gives the item's rule precedence over its subheading's.
CREATE TABLE origin_item (
    item         TEXT PRIMARY KEY,          -- digits and letters: 190110aa
    printed      TEXT NOT NULL,             -- 1901.10.aa
    description  TEXT NOT NULL              -- the table's words, with the headings above them
);

CREATE TABLE origin_item_line (
    item     TEXT NOT NULL REFERENCES origin_item (item),
    party    TEXT NOT NULL,                 -- canada, usa or mexico
    line     TEXT NOT NULL,                 -- 8 digits; '' for an entry "see 8414.80.aa"
    printed  TEXT NOT NULL,                 -- as the table prints it: 1901.10.05, or see 8414.80.aa
    partial  INTEGER NOT NULL               -- 1 for a line marked "ex.": only part of it is the item
);
CREATE INDEX origin_item_line_party ON origin_item_line (party, line);

-- The three Party-specific tariff items the rules of Section B name but the table of Section C leaves out
-- (8483.50.aa, 8529.90.cc, 8702.90.bb), from the dbt seed warehouse/seeds/section_c_supplement.csv: where the item's
-- description and its US lines were read, each quoted. Their rows of origin_item and origin_item_line are loaded
-- from the same seed (US lines as HTSUS General Note 11 prints them), so a material is matched on them as on the
-- lines of Section C; the lines General Note 11 prints that are no longer in the schedule are steps of
-- origin_item_concordance.
CREATE TABLE origin_item_supplement (
    item                TEXT PRIMARY KEY REFERENCES origin_item (item),
    description_source  TEXT NOT NULL,      -- where the description's words are from
    mentioned_in        TEXT NOT NULL,      -- the Chapter 4 text naming the item, quoted
    lines_source        TEXT NOT NULL,      -- HTSUS General Note 11, chapter 84, subdivision 178
    lines_quote         TEXT NOT NULL,      -- its words, quoted
    note                TEXT NOT NULL
);

-- The US lines of Section C no longer in the schedule, followed to today's lines through the USITC change records:
-- one row per step of the dbt seed warehouse/seeds/section_c_concordance.csv (lines in digits here). A split has
-- two rows of one step, a merge two rows with one to_line, a line renumbered twice steps 1 and 2.
CREATE TABLE origin_item_concordance (
    section_c_line  TEXT NOT NULL,          -- digits: 19011015
    step            INTEGER NOT NULL,
    from_line       TEXT NOT NULL,
    to_line         TEXT NOT NULL,
    effective       TEXT NOT NULL,          -- YYYY-MM-DD
    source          TEXT NOT NULL,          -- the proclamation or law: PP 9549
    record          TEXT NOT NULL,          -- the stored change record: 2017_basic
    record_entries  TEXT NOT NULL,          -- its entries, quoted
    from_words      TEXT NOT NULL,
    to_words        TEXT NOT NULL,
    share           TEXT NOT NULL,          -- which goods of the old line took this one, when it split
    to_holds_more   TEXT NOT NULL,          -- what else the new line holds ('' for nothing)
    note            TEXT NOT NULL
);

-- Each Section C line followed to the lines it ends on today, as stg_section_c_concordance does in dbt: the path in
-- words, the steps' kinds, and whether today's line holds goods that were never the old line's (holds_more).
CREATE VIEW origin_item_successor AS
WITH RECURSIVE kinds AS (
    SELECT c.*,
           CASE WHEN (SELECT count(*) FROM origin_item_concordance o
                      WHERE o.section_c_line = c.section_c_line AND o.step = c.step AND o.from_line = c.from_line) > 1
                 AND (SELECT count(*) FROM origin_item_concordance o WHERE o.to_line = c.to_line) > 1 THEN 'split and merged'
                WHEN (SELECT count(*) FROM origin_item_concordance o
                      WHERE o.section_c_line = c.section_c_line AND o.step = c.step AND o.from_line = c.from_line) > 1 THEN 'split'
                WHEN (SELECT count(*) FROM origin_item_concordance o WHERE o.to_line = c.to_line) > 1 THEN 'merged'
                ELSE 'renumbered' END AS change
    FROM origin_item_concordance c
),
walk (section_c_line, step, line, path, changes, share, holds_more, entries) AS (
    SELECT section_c_line, step, to_line,
           substr(from_line, 1, 4) || '.' || substr(from_line, 5, 2) || '.' || substr(from_line, 7, 2) || ' > ' || substr(to_line, 1, 4) || '.' || substr(to_line, 5, 2) || '.' || substr(to_line, 7, 2) || ' (' || source || ', ' || effective || ', ' || change || ')',
           change, share, to_holds_more, record || ': ' || record_entries
    FROM kinds WHERE step = 1 AND from_line = section_c_line
    UNION ALL
    SELECT w.section_c_line, k.step, k.to_line,
           w.path || ' > ' || substr(k.to_line, 1, 4) || '.' || substr(k.to_line, 5, 2) || '.' || substr(k.to_line, 7, 2) || ' (' || k.source || ', ' || k.effective || ', ' || k.change || ')',
           w.changes || ', ' || k.change, CASE WHEN k.share = '' THEN w.share ELSE k.share END, k.to_holds_more,
           w.entries || ' || ' || k.record || ': ' || k.record_entries
    FROM walk w JOIN kinds k ON k.section_c_line = w.section_c_line AND k.from_line = w.line AND k.step = w.step + 1
)
SELECT section_c_line, line AS today_line, step AS steps, path, changes, share, holds_more, entries
FROM walk w
WHERE NOT EXISTS (SELECT 1 FROM origin_item_concordance c
                  WHERE c.section_c_line = w.section_c_line AND c.from_line = w.line AND c.step = w.step + 1);

-- The non-originating materials de minimis cannot save, by the good they go into: USMCA Annex 4-A (Article 4.12),
-- KORUS Annex 6-B (Article 6.6) and CAFTA-DR Annex 4.6 (Article 4.6). Typed in from the annexes
-- (usmca_de_minimis.sql, fta_de_minimis.sql); each row quotes the subparagraph it comes from.
-- An empty material range means any material; same_subheading = 1 limits the row to a material classified
-- in the good's own subheading (subparagraph (k)).
CREATE TABLE de_minimis_exception (
    letter           TEXT NOT NULL,          -- (a) to (k)
    material_low     TEXT NOT NULL,
    material_high    TEXT NOT NULL,
    good_low         TEXT NOT NULL,
    good_high        TEXT NOT NULL,
    same_subheading  INTEGER NOT NULL,
    quote            TEXT NOT NULL,
    agreement        TEXT NOT NULL DEFAULT 'USMCA'
);

-- The parts of each ordinary rate text (column 1 general, trimmed) as tariffatlas/unit_rates.py reads
-- them: an amount in dollars per unit (kg, each, doz., liter) and the ad valorem part of a compound rate. unit is
-- NULL, with the reason, when the rate is not of that form.
CREATE TABLE rate_part (
    rate_text     TEXT PRIMARY KEY,
    unit          TEXT,
    specific_usd  REAL,
    ad_valorem    REAL,
    reason        TEXT NOT NULL
);

-- Which Comtrade quantity units can measure a rate's unit, and how many of them make one unit of the rate
-- (12 items make a dozen). kg is measured by the net weight instead, so it has no row.
CREATE TABLE unit_quantity (
    unit           TEXT NOT NULL,
    qty_unit_code  INTEGER NOT NULL,
    per            REAL NOT NULL,
    PRIMARY KEY (unit, qty_unit_code)
);

-- US imports for consumption by partner and 10-digit HTS number in one year (US Census Bureau, IMP_DETL.TXT of the
-- December file, year to date), with quantities 1 and 2 in the units CONCORD.TXT names for the number ('' none).
CREATE TABLE census_line (
    partner    TEXT NOT NULL,               -- iso3
    year       INTEGER NOT NULL,
    hts10      TEXT NOT NULL,
    unit1      TEXT NOT NULL,
    quantity1  REAL NOT NULL,
    unit2      TEXT NOT NULL,
    quantity2  REAL NOT NULL,
    value_usd  REAL NOT NULL,
    PRIMARY KEY (partner, year, hts10)
);

-- The parts of each ordinary rate text as unit_rates.census_rate_parts reads them: one or two amounts per unit
-- (kg, t, kg contents, each, doz., liter, bbl, pf.liter, pr., m2, gross, line/gross, thousand, kg content, kg sugars,
-- clean kg) and the ad valorem part; unit1 is NULL, with the reason, otherwise. by_line is 1 for a rate measured
-- line by line (two metal contents, the parts of a watch: census_line_rule).
CREATE TABLE census_rate_part (
    rate_text   TEXT PRIMARY KEY,
    unit1       TEXT,
    usd1        REAL,
    unit2       TEXT,
    usd2        REAL,
    ad_valorem  REAL,
    reason      TEXT NOT NULL,
    by_line     INTEGER NOT NULL DEFAULT 0
);

-- What each statistical suffix of a subheading measured line by line owes (unit_rates.census_line_rules): usd per
-- unit of quantity 1, which must then be in census_unit, plus percent of the line's value; slot 1 or 2 is the part
-- whose quantity the line counts. A subheading the rule cannot place has one row with suffix '' and the reason.
CREATE TABLE census_line_rule (
    sub8         TEXT NOT NULL,
    suffix       TEXT NOT NULL,
    usd          REAL,
    percent      REAL,
    census_unit  TEXT,
    slot         INTEGER,
    missing      TEXT,
    reason       TEXT NOT NULL,
    PRIMARY KEY (sub8, suffix)
);

-- Which Census units measure a rate's unit, and how many units of the rate one of them is (unit_rates.CENSUS_UNITS).
CREATE TABLE census_unit (
    unit         TEXT NOT NULL,
    census_unit  TEXT NOT NULL,
    factor       REAL NOT NULL,
    PRIMARY KEY (unit, census_unit)
);
