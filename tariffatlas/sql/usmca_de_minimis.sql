-- USMCA Annex 4-A, Exceptions to Article 4.12 (De Minimis), typed in as code ranges.
-- Ranges are digits compared on their own length: '0401'-'0406' are headings 04.01 to 04.06, '09' is chapter 9.
-- A Party-specific tariff item (2106.90.cc) is entered as its subheading (210690), which reaches further than the
-- item; descriptions such as "containing over 10 percent by dry weight of milk solids" are not checked, so a
-- row applies to every good of its codes. tests/test_tariff_shift.py checks that each quote is in the stored annex.
INSERT INTO de_minimis_exception (letter, material_low, material_high, good_low, good_high, same_subheading, quote) VALUES
    ('(a)', '0401', '0406', '0401', '0406', 0,
     '(a) a non-originating material of heading 04.01 through 04.06, or a non- originating dairy preparation containing over 10 percent by dry weight of milk solids of subheading 1901.90 or 2106.90, used in the production of a good of heading 04.01 through 04.06;'),
    ('(a)', '190190', '190190', '0401', '0406', 0,
     '(a) a non-originating material of heading 04.01 through 04.06, or a non- originating dairy preparation containing over 10 percent by dry weight of milk solids of subheading 1901.90 or 2106.90, used in the production of a good of heading 04.01 through 04.06;'),
    ('(a)', '210690', '210690', '0401', '0406', 0,
     '(a) a non-originating material of heading 04.01 through 04.06, or a non- originating dairy preparation containing over 10 percent by dry weight of milk solids of subheading 1901.90 or 2106.90, used in the production of a good of heading 04.01 through 04.06;');

-- (b): the same materials, used in infant preparations, mixes and doughs, dairy preparations, heading 21.05,
-- beverages containing milk and animal feeds.
WITH material (low, high) AS (VALUES ('0401', '0406'), ('190190', '190190'), ('210690', '210690')),
     good (low, high) AS (VALUES ('190110', '190110'), ('190120', '190120'), ('190190', '190190'), ('210690', '210690'),
                                 ('2105', '2105'), ('220290', '220290'), ('230990', '230990'))
INSERT INTO de_minimis_exception (letter, material_low, material_high, good_low, good_high, same_subheading, quote)
SELECT '(b)', material.low, material.high, good.low, good.high, 0,
       '(b) a non-originating material of heading 04.01 through 04.06, or non-originating dairy preparations containing over 10 percent by dry weight of milk solids of subheading 1901.90 or 2106.90, used in the production of:'
FROM material CROSS JOIN good;

WITH material (low, high) AS (VALUES ('0805', '0805'), ('200911', '200939')),
     good (low, high) AS (VALUES ('200911', '200939'), ('210690', '210690'), ('220290', '220290'))
INSERT INTO de_minimis_exception (letter, material_low, material_high, good_low, good_high, same_subheading, quote)
SELECT '(c)', material.low, material.high, good.low, good.high, 0,
       '(c) a non-originating material of heading 08.05 or subheading 2009.11 through 2009.39 used in the production of a good of subheading 2009.11 through 2009.39, or a fruit or vegetable juice of any single fruit or vegetable, fortified with minerals or vitamins, concentrated or unconcentrated, of subheading 2106.90 or 2202.90;'
FROM material CROSS JOIN good;

INSERT INTO de_minimis_exception (letter, material_low, material_high, good_low, good_high, same_subheading, quote) VALUES
    ('(d)', '09', '09', '210111', '210111', 0,
     '(d) a non- originating material of Chapter 9 of the Harmonized System used in the production of instant coffee, not flavored, of subheading 2101.11;'),
    ('(e)', '15', '15', '1501', '1508', 0,
     '(e) a non-originating material of Chapter 15 of the Harmonized System, used in the production of a good of heading 15.01 through 15.08, 15.12, 15.14, or 15.15;'),
    ('(e)', '15', '15', '1512', '1512', 0,
     '(e) a non-originating material of Chapter 15 of the Harmonized System, used in the production of a good of heading 15.01 through 15.08, 15.12, 15.14, or 15.15;'),
    ('(e)', '15', '15', '1514', '1515', 0,
     '(e) a non-originating material of Chapter 15 of the Harmonized System, used in the production of a good of heading 15.01 through 15.08, 15.12, 15.14, or 15.15;'),
    ('(f)', '1701', '1701', '1701', '1703', 0,
     '(f) a non- originating material of heading 17.01 used in the production of a good provided for in heading 17.01 through 17.03;'),
    ('(g)', '17', '17', '180610', '180610', 0,
     '(g) a non-originating material of Chapter 17 of the Harmonized System or heading 18.05 that is used in the production of a good of subheading 1806.10;'),
    ('(g)', '1805', '1805', '180610', '180610', 0,
     '(g) a non-originating material of Chapter 17 of the Harmonized System or heading 18.05 that is used in the production of a good of subheading 1806.10;');

-- (h) names fruits, not codes: apricots, pears and peaches are subheadings 0809.10, 0808.30 and 0809.30 of
-- chapter 8 and 2008.50, 2008.40 and 2008.70 of chapter 20 (HS 2012, the nomenclature the annex is written in).
WITH material (low) AS (VALUES ('080910'), ('080830'), ('080930'), ('200850'), ('200840'), ('200870'))
INSERT INTO de_minimis_exception (letter, material_low, material_high, good_low, good_high, same_subheading, quote)
SELECT '(h)', low, low, '2008', '2008', 0,
       '(h) non-originating peaches, pears, or apricots of Chapter 8 or 20 of the Harmonized System, used in the production of a good of heading 20.08;'
FROM material;

WITH good (low, high) AS (VALUES ('200990', '200990'), ('210690', '210690'), ('220290', '220290'))
INSERT INTO de_minimis_exception (letter, material_low, material_high, good_low, good_high, same_subheading, quote)
SELECT '(i)', '2009', '2009', good.low, good.high, 0,
       '(i) a non-originating single juice ingredient provided for in heading 20.09 that is used in the production of a good provided for in subheading 2009.90, or tariff item 2106.90.cc (concentrated mixtures of fruit or vegetable juice, fortified with minerals or vitamins), or 2202.90.bb (mixtures of fruit or vegetable juices, fortified with minerals or vitamins);'
FROM good;

INSERT INTO de_minimis_exception (letter, material_low, material_high, good_low, good_high, same_subheading, quote) VALUES
    ('(j)', '2203', '2208', '2207', '2208', 0,
     '(j) a non-originating material provided for in heading 22.03 through 22.08 that is used in the production of a good provided for in heading 22.07 or 22.08;'),
    ('(k)', '', '', '01', '27', 1,
     '(k) a non-originating material used in the production of a good of Chapters 1 through 27 of the Harmonized System, unless the non-originating materials are provided for in a different subheading than the good for which origin is being determined under this Agreement.');
