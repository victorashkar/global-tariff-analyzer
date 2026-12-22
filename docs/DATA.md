# Data

Every real figure in the app comes from one of the public sources below. `scripts/refresh.py` downloads them again;
`data/manifest.json` records, for each, the link, retrieval date, record count and the gaps the download left. The
stored copies are committed, so the tests and the app run offline.

| Source | URL | Licence | Retrieved | Records | Stored in |
|---|---|---|---|---|---|
| World Bank WITS, country profile tables (UNCTAD TRAINS / WTO IDB tariffs): applied and MFN rates, the MFN and applied shares of duty-free tariff lines, and imports by product group | https://wits.worldbank.org | World Bank terms of use; cite WITS | 2026-12-10 (first on 2026-12-01, without the duty-free shares; the rates and gaps fetched again were the same in every cell) | 11,676 | `data/wits/tariffs.csv`, `data/wits/gaps.csv` |
| World Bank World Development Indicators computed with WITS from the WTO's IDB and CTS databases: bound rate (simple mean), binding coverage (share of lines bound) and MFN simple mean, for all, manufactured and primary products (9 series, TM.TAX.MRCH/MANF/TCOM .BR.ZS, .BC.ZS and .SM.FN.ZS); per reporter and group the latest year with a bound average and the other two of that same year | https://api.worldbank.org/v2/country/all/indicator/TM.TAX.MRCH.BR.ZS (and the other 8) | CC BY 4.0 | 2026-12-10 | 480 (160 reporters; 75 of the 235 places of the map have no bound average) | `data/wits/bound.csv` |
| World Bank WITS country metadata | https://wits.worldbank.org/API/V1/wits/datasource/tradestats-tariff/country/ALL | World Bank terms of use; cite WITS | 2026-12-01 | 235 | `data/countries.csv` |
| USITC Harmonized Tariff Schedule, 2026 Revision 23, headings 9903 (chapter 99) | https://hts.usitc.gov/reststop/exportList?from=9903&to=9904&format=JSON&styles=false | US government work | 2026-12-01 | 637 | `data/hts/chapter99.json` |
| USITC Harmonized Tariff Schedule, 2026 Revision 24 (in effect from 2026-12-07), chapters 1 to 97: every line with its unit of quantity and its general, special and column 2 rates | https://hts.usitc.gov/reststop/exportList?from=0101&to=9800&format=JSON&styles=false | US government work | 2026-12-09 | 26,246 lines | `data/hts/chapters.jsonl` |
| USITC Harmonized Tariff Schedule, 2026 Revision 24, chapter 99 PDF: the text of US notes 50 and 52 (the goods lists of the exceptions to the country-wide headings 9903.05.01 and 9903.05.20 to 9903.05.84) | https://hts.usitc.gov/reststop/file?release=currentRelease&filename=Chapter%2099 | US government work | 2026-12-10 | 10,877 list entries | `data/hts/notes_50_52.txt`, `data/hts/note52_lists.csv` (note 52's 8,751 entries as parsed, for dbt) |
| The same chapter 99 PDF (Revision 24), downloaded again: the code lists behind 31 product-list headings, US note 16(c)(i) to (v) (heading 9903.82.02, section 232 metals), note 33(b) and (g) (9903.94.01 and 9903.94.05, section 232 vehicles and parts) with the UK's car quota of note 33(i) (9903.94.31), note 20(b), (d), (f) and (s)(i) (9903.88.01, .02, .03 and .15, section 301 lists 1 to 4A on China), notes 37 to 40 (section 232 wood, trucks, chips, patented medicines) note 31(b) to (l) (the 2024 section 301 increases on China, with the chassis and cranes of (k) and (l)), note 38(j) (certified truck parts), note 43(c) (drones, 9903.08.21 and .22) and note 43(d) (certified drones of the UK and of the EU and others, 9903.08.23 and .24), each with the sentence that introduces it, the sentence that narrows it where the note has one, and the headings its goods are not subject to (see "Product lists" below) | https://hts.usitc.gov/reststop/file?release=currentRelease&filename=Chapter%2099 | US government work | 2026-12-11 | 11,366 codes (9903.08.21 16, 9903.08.22 6, 9903.08.23 16, 9903.08.24 16, 9903.74.09 94 chapters, 9903.91.12 3, 9903.91.14 1, 9903.04.60 149, 9903.74.01 25, 9903.74.02 10, 9903.74.08 182, 9903.76.01 15, 9903.76.02 4, 9903.76.03 3, 9903.79.01 3, 9903.82.02 280, 9903.88.01 856, 9903.88.02 283, 9903.88.03 5906, 9903.88.15 2958, 9903.91.01 348, .02 2, .03 10, .04 1, .05 18, .06 5, .07 5, .08 1, .11 3, 9903.94.01 17, 9903.94.05 130) | `data/hts/notes_lists.txt` (the excerpt), `data/hts/lists.csv` (one row per list), `data/hts/list_codes.csv` (one row per code), `data/hts/quotas.csv` (one row per tariff-rate quota: 9903.94.31, the UK's passenger vehicles, its 12 subheadings, 65,205 vehicles for 2025, 100,000 a year from 2026-01-01, at most 25,000 a quarter, and the note's words) |
| USMCA Chapter 4 (Rules of Origin) PDF, USTR: the text of Annex 4-A (exceptions to de minimis) and Sections A and B of Annex 4-B (product-specific rules of origin), without page numbers and the vehicle footnote; the table of Section C (Party-specific tariff items) in pypdf's layout mode; Articles 4.11 and 4.12 | https://ustr.gov/sites/default/files/files/agreements/FTA/USMCA/Text/04%20Rules%20of%20Origin.pdf | US government work | 2026-12-10 | 1,037 rules with 1,417 ways to qualify; 178 ways kept as text only; 140 Party-specific tariff items with 236 US lines | `data/usmca/chapter4_annexes.txt`, `data/usmca/annex_4b_section_c.txt`, `data/usmca/articles_4_11_4_12.txt` |
| KORUS Annex 6-A (Specific Rules of Origin), Part II; Annex 4-A (Specific Rules of Origin for Textile or Apparel Goods), Section XI; Chapter Four, Article 4.2.7 (textile de minimis); Chapter Six, Article 6.6 (de minimis); Annex 6-B (exceptions to Article 6.6); CAFTA-DR Annex 4.1 (Specific Rules of Origin), Part II and Appendix 4.1-B (cumulation in chapter 62); Chapter Four, Article 4.5 (accumulation) and Article 4.6; Annex 4.6; KORUS Chapter Six, Article 6.5 (accumulation); Chapter Three, Article 3.25.7 and 3.25.8 (textile de minimis) and 3.25.9 (sets); KORUS Article 4.2.8 (sets), Annex 4-B and Appendix 4-B-1 (fibers, yarns and fabrics not available in commercial quantities), PDFs, USTR, without page numbers and footnotes; and the paragraph of ITA's Office of Textiles and Apparel page "FTA Commercial Availability Korea" that dates Annex 4-B's end | https://ustr.gov/sites/default/files/Annex_6-A_SPECIFIC_RULES_OF_ORIGIN.pdf, https://ustr.gov/sites/default/files/uploads/agreements/cafta/asset_upload_file23_3943.pdf (and the eight other chapter and annex PDFs in `data/manifest.json`), https://www.trade.gov/fta-commercial-availability-korea | US government work | 2026-12-17 | KORUS 665 rules of Annex 6-A with 858 ways to qualify, 112 kept as text only, and 97 rules of Annex 4-A with 109 ways, 8 kept as text only; CAFTA-DR 1,017 rules with 1,190 ways, 129 kept as text only; 13 passages of the articles and annexes (Article 6.5, Article 4.5 and Appendix 4.1-B read on 2026-12-20) and ITA's paragraph; Appendix 4-B-1: no entry on either list | `data/fta_origin/texts.jsonl`, `warehouse/seeds/fta_origin_rules.csv`, `warehouse/seeds/korus_short_supply.csv`, `warehouse/seeds/korus_textile_provisions.csv` |
| KORUS rule changes made after USTR printed Annex 4-A: Proclamation 10053 (85 FR 39821, document 2020-14448) and USTR's notice of its effective date (89 FR 54950, document 2024-14094) from the Federal Register API, cut at each printed page mark; the page of USITC Publication 5060 that prints Annex VI; the page of the HTSUS General Notes (Revision 24 (2026), GN p.676) printing chapter 54 of General Note 33(o); KORUS Article 4.2.3 to 4.2.5 from USTR's Chapter Four | https://www.federalregister.gov/api/v1/documents/2020-14448.json, https://www.federalregister.gov/api/v1/documents/2024-14094.json, https://www.usitc.gov/publications/tariff_affairs/pub5060.pdf, https://hts.usitc.gov/reststop/file?release=currentRelease&filename=General%20Notes | US government work | 2026-12-18 | 14 pages; 1 amended way (KORUS rule 681, 54.08, way 1, effective 2024-08-01) and 9 quotes | `data/fta_origin/amendments.jsonl`, `warehouse/seeds/fta_rule_amendments.csv`, `warehouse/seeds/fta_rule_amendment_quotes.csv` |
| HTSUS General Notes PDF, USITC (Revision 24, 2026): three passages of General Note 11 (USMCA) that print the US lines of tariff items 8483.50.aa, 8529.90.cc and 8702.90.bb | https://hts.usitc.gov/reststop/file?release=currentRelease&filename=General%20Notes | US government work | 2026-12-13 | 3 passages; 3 items with 8 US lines (3 renumbered since) | `data/usmca/general_note_11_items.txt` |
| USMCA Chapter 4 PDF, USTR (the same file): the Appendix to Annex 4-B (Provisions Related to the Product-Specific Rules of Origin for Automotive Goods), Articles 1, 3, 6 and 7 and Tables A.1 and A.2, with the footnotes of those articles | https://ustr.gov/sites/default/files/files/agreements/FTA/USMCA/Text/04%20Rules%20of%20Origin.pdf | US government work | 2026-12-14 | 17 core parts in Table A.1, 7 parts of Table A.2; 15 thresholds quoted in `warehouse/seeds/automotive_thresholds.csv` | `data/usmca/appendix_automotive.txt` |
| USMCA Chapter 6 (Textile and Apparel Goods) PDF, USTR: Article 6.1, paragraphs 1 to 3 (de minimis by weight) | https://ustr.gov/sites/default/files/files/agreements/FTA/USMCA/Text/06%20Textiles%20and%20Apparel.pdf | US government work | 2026-12-13 | 3 paragraphs | `data/usmca/chapter6_article_6_1.txt` |
| USITC change records of the Harmonized Tariff Schedule, four editions: 2005 Supplement 1, 2007, 2017 Basic and 2022 (each a table of the lines a revision deleted, added or redesignated, with the date and the proclamation or law), as the text pypdf reads, no-break spaces as plain spaces | https://www.usitc.gov/publications/docs/tata/hts/bychapter/0510chgs.pdf, https://www.usitc.gov/publications/docs/tata/hts/bychapter/0700chgs.pdf, https://hts.usitc.gov/reststop/file?release=basicCorrections2&filename=Change%20Record, https://hts.usitc.gov/reststop/file?release=2022HTSABasic&filename=Change%20Record | US government work | 2026-12-13 | 13,161 entries | `data/hts/change_records/2005_supplement_1.txt`, `data/hts/change_records/2007_basic.txt`, `data/hts/change_records/2017_basic.txt`, `data/hts/change_records/2022_basic.txt` |
| UN Comtrade, public preview API (no key): US imports in 2023 by 6-digit HS code from every partner Comtrade has a code for (233 of 234: the 40 largest and 193 more), one file per partner, the one partner not got with its reason, and each partner's chapter 99 total ("commodities not specified") | https://comtradeapi.un.org/public/v1/preview/C/A/HS | UN Comtrade terms of use; cite UN Comtrade | 2026-12-12 (Canada, Mexico and China first on 2026-12-09, six more on 2026-12-10, most of the rest on 2026-12-11, the last 88 on 2026-12-12; chapter 99 on 2026-12-12) | 154,337 | `data/comtrade/us_imports_hs6.csv`, `data/comtrade/gaps.csv`, `data/comtrade/partners/`, `data/comtrade/chapter99.csv`, `data/comtrade/coverage_report.csv` |
| UN Comtrade reference list of partner areas: Comtrade's code for each place of the map but the US | https://comtradeapi.un.org/files/v1/app/reference/partnerAreas.json | UN Comtrade terms of use; cite UN Comtrade | 2026-12-10 | 234 (1 without a current code) | `data/comtrade/partner_codes.csv` |
| ITA AD/CVD case list (the data behind the AD/CVD search at https://access.trade.gov/adcvd): every case with its number, status, country and product; and, for each open case, the newest ITA notice in the Federal Register that prints the order's scope (case numbers, scope text and background paragraph kept) | https://accessmanagement-apim.azure-api.net/api/public/cases and https://www.federalregister.gov/api/v1/documents.json | US government work | 2026-12-09 | 907 orders with HTS numbers, from 416 notices | `data/adcvd/cases.json`, `data/adcvd/notices.jsonl`, `data/adcvd/gaps.csv` |
| ITA notices in the Federal Register that set cash deposit rates under the orders above: for each of the 907 orders with a stored scope, the final results of its three newest administrative (or new shipper) reviews and its order notice (or final determination), cut to their rate tables, the sentence that gives the period, the cash deposit section, the paragraphs that state a rate in words and the appendix (or footnote) that lists the companies not examined one by one, and the final determination an order notice with no rates points to | https://www.federalregister.gov/api/v1/documents.json | US government work | 2026-12-14 | 6,993 company rows from 1,491 notices; rates for 889 orders, 18 gaps; 3,803 companies from the lists of 90 notices | `data/adcvd/rate_notices.jsonl`, `data/adcvd/rate_gaps.csv` |
| Federal Register API: presidential documents naming the HTS, section 232 and section 301 notices since 20 January 2025 | https://www.federalregister.gov/api/v1/documents.json | US government work | 2026-12-01 (the whole text of 21 long documents read again on 2026-12-13) | 125 | `data/federal_register/documents.jsonl`, `data/federal_register/document_parts.jsonl` |
| World Bank World Development Indicators: GDP and goods exports | https://api.worldbank.org/v2/ | CC BY 4.0 | 2026-12-01 | 235 | `data/worldbank/economy.csv` |
| US Census Bureau, U.S. Imports of Merchandise (monthly IMDB files, no key): imports for consumption from Canada and Mexico by 6-digit HTS code, special program indicator and rate provision, one file per month from April 2025 to October 2026 (each month its file's year to date less the file before it; January alone) | https://www.census.gov/foreign-trade/data/IMDB.html (files https://www.census.gov/trade/downloads/2025/Merch/im_m/IMDB2503.ZIP to IMDB2512.ZIP and https://www.census.gov/trade/downloads/2026/Merch/im_m/IMDB2601.ZIP to IMDB2610.ZIP) | US government work | 2026-12-11 | 293,731 rows in 19 files | `data/census/usmca_monthly/2025-04.csv`, `data/census/usmca_monthly/2025-05.csv`, `data/census/usmca_monthly/2025-06.csv`, `data/census/usmca_monthly/2025-07.csv`, `data/census/usmca_monthly/2025-08.csv`, `data/census/usmca_monthly/2025-09.csv`, `data/census/usmca_monthly/2025-10.csv`, `data/census/usmca_monthly/2025-11.csv`, `data/census/usmca_monthly/2025-12.csv`, `data/census/usmca_monthly/2026-01.csv`, `data/census/usmca_monthly/2026-02.csv`, `data/census/usmca_monthly/2026-03.csv`, `data/census/usmca_monthly/2026-04.csv`, `data/census/usmca_monthly/2026-05.csv`, `data/census/usmca_monthly/2026-06.csv`, `data/census/usmca_monthly/2026-07.csv`, `data/census/usmca_monthly/2026-08.csv`, `data/census/usmca_monthly/2026-09.csv`, `data/census/usmca_monthly/2026-10.csv` |
| US Census Bureau, U.S. Imports of Merchandise (monthly IMDB files, no key): imports for consumption from Canada and Mexico by 10-digit HTS number, special program indicator and rate provision, in the 13 chapters where the passenger-vehicle, wood, steel and aluminum derivative and truck lists name lines of 8 and 10 digits (40, 44, 70, 72, 73, 74, 76, 83, 84, 85, 87, 90, 94), one file per month from April 2025 to October 2026, from the same zips as the 6-digit files | https://www.census.gov/foreign-trade/data/IMDB.html (the same files, IMDB2503.ZIP to IMDB2610.ZIP) | US government work | 2026-12-16 (zips downloaded 2026-12-11) | 289,099 rows in 19 files | `data/census/usmca_monthly_hts10/2025-04.csv`, `data/census/usmca_monthly_hts10/2025-05.csv`, `data/census/usmca_monthly_hts10/2025-06.csv`, `data/census/usmca_monthly_hts10/2025-07.csv`, `data/census/usmca_monthly_hts10/2025-08.csv`, `data/census/usmca_monthly_hts10/2025-09.csv`, `data/census/usmca_monthly_hts10/2025-10.csv`, `data/census/usmca_monthly_hts10/2025-11.csv`, `data/census/usmca_monthly_hts10/2025-12.csv`, `data/census/usmca_monthly_hts10/2026-01.csv`, `data/census/usmca_monthly_hts10/2026-02.csv`, `data/census/usmca_monthly_hts10/2026-03.csv`, `data/census/usmca_monthly_hts10/2026-04.csv`, `data/census/usmca_monthly_hts10/2026-05.csv`, `data/census/usmca_monthly_hts10/2026-06.csv`, `data/census/usmca_monthly_hts10/2026-07.csv`, `data/census/usmca_monthly_hts10/2026-08.csv`, `data/census/usmca_monthly_hts10/2026-09.csv`, `data/census/usmca_monthly_hts10/2026-10.csv` |
| US Census Bureau, U.S. Imports of Merchandise (monthly IMDB files, no key): the same imports by 10-digit HTS number in every chapter, 01 to 97, for the latest 12 months only, from the same zips | https://www.census.gov/foreign-trade/data/IMDB.html (IMDB2510.ZIP to IMDB2610.ZIP) | US government work | 2026-12-17 (zips downloaded 2026-12-11) | 348,920 rows in 12 files | `data/census/usmca_monthly_hts10_all/2025-11.csv`, `data/census/usmca_monthly_hts10_all/2025-12.csv`, `data/census/usmca_monthly_hts10_all/2026-01.csv`, `data/census/usmca_monthly_hts10_all/2026-02.csv`, `data/census/usmca_monthly_hts10_all/2026-03.csv`, `data/census/usmca_monthly_hts10_all/2026-04.csv`, `data/census/usmca_monthly_hts10_all/2026-05.csv`, `data/census/usmca_monthly_hts10_all/2026-06.csv`, `data/census/usmca_monthly_hts10_all/2026-07.csv`, `data/census/usmca_monthly_hts10_all/2026-08.csv`, `data/census/usmca_monthly_hts10_all/2026-09.csv`, `data/census/usmca_monthly_hts10_all/2026-10.csv` |
| US Census Bureau, U.S. Imports of Merchandise, December 2025 file (year to date, so all of 2025): imports for consumption by country and 10-digit HTS number with quantity 1 and 2 and their units (`CONCORD.TXT`), summed over districts, programs and rate provisions, for the 10-digit lines under the 1,236 subheadings whose ordinary rate is not a percentage; country codes matched to ISO by name (`census.CENSUS_NAMES` for those written differently) | https://www.census.gov/foreign-trade/data/IMDB.html (file https://www.census.gov/trade/downloads/2025/Merch/im_m/IMDB2512.ZIP) | US government work | 2026-12-11 | 21,431 rows, 179 partners | `data/census/imports_hts10_units.csv` |
| US Census Bureau, U.S. Imports of Merchandise, December 2025 file (year to date, so all of 2025): imports for consumption by country and 10-digit HTS number in chapters 44, 87 and 94 (where the passenger-vehicle and wood-product lists name their codes), summed over districts, programs and rate provisions, and the same lines summed by 6-digit code as they are read; country codes matched to ISO as above | https://www.census.gov/foreign-trade/data/IMDB.html (file https://www.census.gov/trade/downloads/2025/Merch/im_m/IMDB2512.ZIP) | US government work | 2026-12-13 | 22,538 lines and 8,972 six-digit totals, 187 partners | `data/census/imports_hts10_ch44_87_94.csv`, `data/census/imports_hs6_ch44_87_94.csv` |
| US Census Bureau, U.S. Imports of Merchandise, December 2025 file (year to date, so all of 2025): imports for consumption from the United Kingdom of every 10-digit line under the 12 subheadings of the car quota of note 33(i) (`data/hts/quotas.csv`), with both quantities and their units, summed over districts, programs and rate provisions; the vehicles counted against the quota's 100,000 a year (the dbt model `int_list_quotas`) | https://www.census.gov/foreign-trade/data/IMDB.html (file https://www.census.gov/trade/downloads/2025/Merch/im_m/IMDB2512.ZIP) | US government work | 2026-12-14 | 32 lines, 111,723 vehicles (all in number, unit NO), $7,211,473,115 | `data/census/quota_lines_hts10.csv` |
| US Census Bureau, U.S. Imports of Merchandise, the twelve monthly files of 2025 (January to December): the same UK lines under the quota's 12 subheadings month by month, each month its file's year to date less the file before it (January alone), with quantity 1 (vehicles, unit NO) and the value, summed over districts, programs and rate provisions; what the dbt mart `quota_fill_monthly` fills note 33(i)'s quota with in order of entry, 25,000 a quarter and 100,000 a year | https://www.census.gov/foreign-trade/data/IMDB.html (files https://www.census.gov/trade/downloads/2025/Merch/im_m/IMDB2501.ZIP to IMDB2512.ZIP) | US government work | 2026-12-16 | 213 lines, 11,254 to 18,901 vehicles a month; quarters 46,747, 24,515, 22,570 and 17,891; adding up line by line to the December file's 111,723 vehicles and $7,211,473,115 | `data/census/quota_monthly_hts10.csv` |
| US Census Bureau, U.S. Imports of Merchandise, the monthly files of 2026 Census has published (January to October on 18 December 2026; the latest found by asking for each month back from the one before today): the same UK lines under the quota's 12 subheadings month by month, each month its file's year to date less the file before it, and, summed on their own in the same pass, the UK's imports by the 6-digit code of each subheading and month (one row per code and month read, 0 included); the quota's own year, which `quota_fill_monthly` fills first, 2025's months standing in only for the months not published | https://www.census.gov/foreign-trade/data/IMDB.html (files https://www.census.gov/trade/downloads/2026/Merch/im_m/IMDB2601.ZIP to IMDB2610.ZIP) | US government work | 2026-12-18 | 168 lines, 5,410 to 11,116 vehicles a month, 79,181 vehicles and $5,707,325,286; quarters 22,115, 23,411, 23,962 and October's 9,693; 120 six-digit totals, which the lines add up to month by month to the dollar | `data/census/quota_monthly_hts10_2026.csv`, `data/census/quota_monthly_hs6_2026.csv` |
| IMF International Trade in Goods (IMTS): US imports from each partner, yearly, 2022 to 2025 | https://data.imf.org/en/datasets/IMF.STA:IMTS (query: https://api.imf.org/external/sdmx/2.1/data/IMF.STA,IMTS/USA.MG_CIF_USD..A?startPeriod=2022) | IMF terms for statistical data: reuse and redistribution allowed with the citation "Source: International Monetary Fund, International Trade in Goods (IMTS)" ([terms](https://www.imf.org/en/About/copyright-and-terms)); commercial reuse needs the IMF's permission | 2026-12-03 | 819 | `data/imf/us_imports.csv` |
| UN Comtrade, public preview API (no key): US imports in 2023 from every partner over all goods (`cmdCode=TOTAL`), at CIF (`cifvalue`, which is what `primaryValue` and so every stored code is) and at FOB (`fobvalue`, the customs value), one call for every partner; WLD is the world | https://comtradeapi.un.org/public/v1/preview/C/A/HS?reporterCode=842&period=2023&flowCode=M&cmdCode=TOTAL | UN Comtrade terms of use; cite UN Comtrade | 2026-12-13 | 218 (217 partners and the world) | `data/comtrade/totals.csv` |
| US Census Bureau, U.S. Imports of Merchandise, December 2023 and December 2025 files (year to date, so all of each year, as Census keeps the years today): each country's general imports and imports for consumption at customs value, charges and CIF value (`IMP_CTY.TXT`), and the general imports CIF of HTS chapter 98 and of chapter 99 (only 9999.95.0000, the low-value estimate) from `IMP_DETL.TXT`; Kosovo (country 4803) kept as XKX | https://www.census.gov/trade/downloads/2023/Merch/im_m/IMDB2312.ZIP and .../2025/Merch/im_m/IMDB2512.ZIP | US government work | 2026-12-13 | 436 (217 countries for 2023, 219 for 2025) | `data/census/country_totals.csv` |
| US Census Bureau, U.S. Imports of Merchandise, December 2023 and December 2025 files (year to date, so all of each year): general imports by country and 10-digit HTS number at customs value, import charges and CIF value (`IMP_DETL.TXT`, the year-to-date general fields), summed over districts; Kosovo kept as XKX. Each country-year adds up to `country_totals.csv` to the dollar, and CIF is customs plus charges on every line | https://www.census.gov/trade/downloads/2023/Merch/im_m/IMDB2312.ZIP and .../2025/Merch/im_m/IMDB2512.ZIP | US government work | 2026-12-15 | 688,078 lines (337,332 for 2023, 350,746 for 2025), 220 countries | `data/census/charges_hts10.csv` |
| IMF IMTS data message for US imports from Fiji and Panama in 2023 (its dataset, indicator and series attributes) and the IMF codelists that explain them (CL_VALUATION, CL_OVERLAP, CL_DERIVATION_TYPE); US Census Bureau, Guide to Foreign Trade Statistics, section 2 (seven definitions quoted) | https://api.imf.org/external/sdmx/2.1/data/IMF.STA,IMTS/USA.MG_CIF_USD.FJI+PAN.A?startPeriod=2023&endPeriod=2023, https://api.imf.org/external/sdmx/2.1/codelist/IMF/, https://www.census.gov/foreign-trade/guide/sec2.html | IMF terms for statistical data; US government work | 2026-12-13 | 11 (4 IMF codes, 7 definitions) | `data/imf/notes.json` |
| Kenneth R. French data library, 12 industry portfolios, daily returns | https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html | Returns copyright E. F. Fama and K. R. French; only computed results are stored (the raw files stay in the git-ignored `.cache/french`) | 2026-12-13, downloaded again by the markets DAG in docker compose (first 2026-12-10; the same CRSP 202610 vintage, the same results) (returns through 2026-10-30) | 27 events, two windows (signing day and next; 10 trading days before signing or the announcement, under `pre_event`) | `data/markets/event_study.json` |
| The same study on random placebo days (computed from the returns above, same download): 2,000 runs with seed 20250402, days from 2016 on whose window shares no day with a listed or left-out action, drawn from any such day and, under `matched`, from the same decile of absolute market return over the window as each event day, and, under `volatility_matched`, for each industry from the same decile of that industry's standard deviation of daily returns over the 60 trading days ending 11 days before the window; the three designs again for the pre-event window under `pre_event` (windows may share days), and there the real set of windows moved together by one offset, back (`shifted`) and on (`shifted_forward`, no runs while no offset fits), and each group of windows that share days moved on by its own offset (`grouped_forward`, no runs while no draw fits; it stores the offsets each group allows, the days the groups need and the days free, and the closest draw), with the runs of each under `shifted_draws` | https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html | as above | 2026-12-19 (first 2026-12-11) | 2,000 runs | `data/markets/placebo.json` |
| Kenneth R. French data library, 49 industry portfolios, daily returns (the same firms split by SIC code into 49 industries; joined to the same market return of the factors file) | https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html | as above (the raw file stays in `.cache/french`) | 2026-12-13 (first 2026-12-12; returns through 2026-10-30, CRSP 202610, the same vintage as the 12-industry file) | 27 events, both windows, 49 industries; the three placebo designs, 2,000 runs each, seed 20250402 | `data/markets/event_study_49.json`, `data/markets/placebo_49.json` |
| Merchandise processing fee limits, informal entry fees and the surcharge for manual entry, fiscal 2027 (CBP Dec. 26-14, typed in by hand) | https://public-inspection.federalregister.gov/2026-15530.pdf | US government work | 2026-12-01 (limits), 2026-12-09 (surcharge) | 2 limits, 3 informal fees, 1 surcharge | `tariffatlas/customs/fees.py` |
| APHIS agricultural quarantine inspection user fees from 1 October 2026: commercial vessel per arrival, truck per arrival and with transponder, railroad car per arrival and prepaid (7 CFR 354.3 tables 1, 3 and 4, as amended at 90 FR 39308; typed in by hand) | https://www.ecfr.gov/current/title-7/section-354.3 | US government work | 2026-12-09 | 5 fees | `tariffatlas/customs/fees.py` |
| APHIS agricultural quarantine inspection user fees from 1 October 2026 left out until now: Great Lakes or Cascadia vessel $862.54 (354.3(b)(3), table 2), commercial aircraft $320.61 (354.3(e)(1), table 5), international air passenger $3.98 and cruise passenger $1.34 (354.3(f)(1), tables 6 and 7); typed in by hand | https://www.ecfr.gov/current/title-7/section-354.3 | US government work | 2026-12-11 | 4 fees | `tariffatlas/customs/fees.py` |
| CBP user fees on carriers for fiscal 2027 (CBP Dec. 26-14, 91 FR 48398, 31 July 2026, table 1; 19 CFR 24.22): commercial vessel $604.47 an arrival and $8,237.06 a calendar year at most, commercial truck $7.60 and railroad car $11.41 an arrival with a $138.32 calendar-year prepayment for either; typed in by hand until 2026-12-11, now read from the stored notice below. The notice's footnote 2 adds APHIS's $14.50 to the truck's $7.60 for a crossing fee of $22.10 | https://www.federalregister.gov/documents/2026/07/31/2026-15530 | US government work | 2026-12-11 | 6 amounts | `tariffatlas/customs/fees.py` |
| CBP Dec. 26-14 (91 FR 48398, 31 July 2026) as the Federal Register printed it; the program reads every fee and limit of 19 CFR 24.22 from its Table 1 (13 rows), among them the barge and bulk carrier fee $152.15 and limit $2,074.83 and the private vessel or aircraft fee $38.04 | https://www.federalregister.gov/documents/full_text/text/2026/07/31/2026-15530.txt | US government work | 2026-12-11 | 13 rows of Table 1 | `data/fees/cbp_dec_26-14.txt` |
| 19 CFR 24.22 and 7 CFR 354.3 from the eCFR (up to date as of 2026-12-09), as text: the exemptions of each arrival fee are quoted from them and checked word for word by a test | https://www.ecfr.gov/api/versioner/v1/full/2026-12-09/title-19.xml?part=24&section=24.22, https://www.ecfr.gov/api/versioner/v1/full/2026-12-09/title-7.xml?part=354&section=354.3 | US government work | 2026-12-11 | 2 sections, 18 exemptions quoted | `data/fees/19_cfr_24.22.txt`, `data/fees/7_cfr_354.3.txt` |
| WTO, Council for Trade in Goods: notices under Article 12.5 of the Agreement on Safeguards of proposed suspension of concessions (G/L and G/SG/N/12 documents) circulated from 1 January 2025, read from their public PDFs, with each notice's status and form quoted and its product lines (see "WTO notices against US goods" below) | https://docs.wto.org/dol2fe/Pages/FE_Search/FE_S_S006.aspx (search), https://docs.wto.org/dol2fe/Pages/SS/directdoc2.aspx (PDFs) | WTO documents, public (unrestricted) | 2026-12-14 | 23 notices, 18 against the US, 6,260 product lines | `data/wto/notices.jsonl`, `data/wto/notices.csv`, `data/wto/notice_lines.csv` |
| UN Comtrade, public preview API (no key): US exports in 2025 by 6-digit HS code to each of the 27 EU members (the places a notice with a product list taxes), FOB | https://comtradeapi.un.org/public/v1/preview/C/A/HS?reporterCode=842&period=2025&flowCode=X | UN Comtrade terms of use; cite UN Comtrade | 2026-12-14 | 50,236 | `data/wto/us_exports_hs6.csv` |
| Eurostat, Comext dataset DS-045409 (EU trade since 1988 by HS2-4-6 and CN8), public SDMX 2.1 API (no key): each of the 27 EU members' imports from the United States in 2025 by 8-digit Combined Nomenclature line, in euros (see "WTO notices against US goods" below) | https://ec.europa.eu/eurostat/api/comext/dissemination/sdmx/2.1/data/DS-045409/A.{reporter}.US..1.VALUE_IN_EUROS?startPeriod=2025&endPeriod=2025&format=SDMX-CSV (one call a member; Greece is GR) | Eurostat copyright notice: reuse authorised, source acknowledged | 2026-12-16 | 112,285 lines | `data/eurostat/imports_from_us_cn8.csv` |
| US Census Bureau, U.S. Exports of Domestic and Foreign Merchandise (EXDB), December 2025 file (free, no key): US exports in 2025 to each of the 27 EU members, domestic and foreign, by 10-digit Schedule B number, year to date, summed to 8-digit lines and 6-digit codes, with Schedule B's descriptions from its CONCORD.TXT; and the CN lines' labels from Eurostat's codelist CXT_NC | https://www.census.gov/trade/downloads/2025/Merch/ex_m/EXDB2512.ZIP (layout: https://www.census.gov/foreign-trade/reference/products/layouts/exdb.html); https://ec.europa.eu/eurostat/api/comext/dissemination/sdmx/2.1/dataflow/ESTAT/DS-045409/latest?references=descendants&detail=referencepartial | US government work; Eurostat copyright notice: reuse authorised, source acknowledged | 2026-12-17 | 60,974 lines, 50,346 codes, 557 seed rows | `data/census/exports_sb8.csv`, `data/census/exports_hs6.csv`, `warehouse/seeds/schedule_b_cn_lines.csv` |
| WTO Tariff & Trade Data, Consolidated Tariff Schedules (CTS): the final bound duty of every tariff line of Part I, Section I-A (agricultural products) and Section II (other products), of twelve Schedules: the EU's (EUN, which binds its 27 members), Japan's, China's, India's, Canada's, Mexico's, Korea's, Brazil's, Switzerland's (CHE), Australia's (AUS), Viet Nam's (VNM) and that of the Separate Customs Territory of Taiwan, Penghu, Kinmen and Matsu (TWN; `chinese-taipei` in the CTS's addresses), read from the public pages, 25 lines a page (see "Bound rates by tariff line" below) | https://ttd.wto.org/en/data/cts/{member}/{part} | WTO data, public; cite the WTO | 2026-12-16 (the first eight), 2026-12-19 (the four added in issue 197); merged 2026-12-20 | 101,312 lines (88,688 ad valorem, 9,743 per unit or compound, 2,881 unbound); 38 places | `data/wto/bound_lines.csv`, `data/wto/bound_places.csv` |
| UN Comtrade, public preview API (no key): US exports in 2025 by 6-digit HS code to the eleven places with a Schedule read and no row in `us_exports_hs6.csv` (Japan, China, India, Canada, Mexico, Korea, Brazil, Switzerland, Australia, Viet Nam, and Taiwan as Comtrade's partner 490, "Other Asia, nes"), FOB | https://comtradeapi.un.org/public/v1/preview/C/A/HS?reporterCode=842&period=2025&flowCode=X | UN Comtrade terms of use; cite UN Comtrade | 2026-12-16 (the first seven), 2026-12-19 (the four added) | 41,069 | `data/wto/us_exports_bound_hs6.csv` |
| UN Comtrade, public preview API (no key): the net weight of the same US exports to Switzerland in 2025 by 6-digit code, with Comtrade's flag `isNetWgtEstimated` (read from the same cached answers as the dollars) | https://comtradeapi.un.org/public/v1/preview/C/A/HS?reporterCode=842&period=2025&partnerCode=757&flowCode=X | UN Comtrade terms of use; cite UN Comtrade | 2026-12-21 | 2,577 codes (1,568 with an estimated weight, 332 with none) | `data/wto/us_exports_bound_weights.csv` |
| IMF, Exchange Rates (IMF.STA:ER), public SDMX 2.1 API (no key): Swiss francs per US dollar, annual period average (indicator `XDC_USD`, transformation `PA_RT`) | https://api.imf.org/external/sdmx/2.1/data/IMF.STA,ER/ | IMF data, public; cite the IMF | 2026-12-21 | 1 (2025: 0.8313558333) | `data/wto/bound_exchange_rates.csv` |
| World Customs Organization, Correlation Tables, Table II (HS2002 to HS2007 rev. 4 with its corrigendum, HS2007 to HS2012 rev. 3, HS2012 to HS2017 rev. 1, HS2017 to HS2022), page by page as text; and the 6-digit codes of each edition, from UN Comtrade's classification references H2 to H6 (see "HS editions and the correlation tables" below) | https://www.wcoomd.org/-/media/wco/public/global/pdf/topics/nomenclature/instruments-and-tools/hs-nomenclature-2022/table-ii_en.pdf (and the three older tables); https://comtradeapi.un.org/files/v1/app/reference/H6.json (and H2 to H5) | WCO correlation tables, quoted with the source; UN Comtrade terms of use | 2026-12-17 | 100 pages; 26,485 codes (HS2002 5,225, HS2007 5,053, HS2012 5,206, HS2017 5,388, HS2022 5,613); 3,244 pairs in the seed | `data/hs/wco_table_ii.jsonl`, `data/hs/hs6_codes.csv`, `warehouse/seeds/hs_correlations.csv` |
| WTO Consolidated Tariff Schedules: the HS edition each of the twelve Schedules is printed in, quoted from its page ("Harmonized System version HS 2007") | https://ttd.wto.org/en/data/cts/{member}/{part} | WTO data, public; cite the WTO | 2026-12-20 | 12 | `data/wto/bound_editions.csv` |
| FDA prior notice deadlines by mode of arrival (21 CFR 1.279(a), typed in by hand; no fee) | https://www.ecfr.gov/current/title-21/section-1.279 | US government work | 2026-12-09 | 4 deadlines | `tariffatlas/customs/fees.py` |

## Federal Register documents and their annexes

`data/federal_register/documents.jsonl` holds each of the 125 documents with its whole text (2.4 million characters
in all; the longest, notice 2026-11158 on Brazil, 269,510) and its length as read, `text_chars`. Until 2026-12-13 each
text was cut at a paragraph end before 24,000 characters and 21 documents lost their ends; `python scripts/refresh.py
fedreg_texts` read those 21 again from the Federal Register without searching again, so the collection and its
retrieval date stay those of 2026-12-01.

`data/federal_register/document_parts.jsonl` cuts each text into its body and its annexes, one line per part with the
document number, title, part name, the heading as printed, the characters `char_start` to `char_end` of the text
(0-based, the end excluded) and the page images in it. An annex starts at a paragraph that is only its heading:
"Annex", "Annex I", "Annex A", "Annex 1" or "Annex V.A: Tariffs on ..." ("Annex III, paragraph (d), defines ..." is a
sentence, not a heading). A proclamation or executive order prints its annexes only as page images after the
signature; the text holds one line "[GRAPHIC] [TIFF OMITTED]" a page, kept as one part, "Annex (page images)". 199
parts: 125 bodies and 74 annexes in 61 documents, 36 of them text and 38 page images. A status quote in
`data/programs.json` may name the part it is in (`"part": "Annex I"`), and the test then finds it in that part alone.

## The IMF extract

`python scripts/refresh.py imf` sends one request and stores a small extract (204 partners and the world total, up to
four years each, 16 KB), so the tests and the "US imports" page run offline. It is the IMF's figure as published; the
app computes changes and shares from it and says so on the page.

- Series `MG_CIF_USD`, "imports of goods, CIF". The US records imports at customs value, without freight and
  insurance. The IMF figure for Taiwan in 2024 ($116,264,026,887) is the same, to the dollar, as the value UN Comtrade
  gives as FOB for that flow, so read these as customs value.
- Values are in US dollars. The series is tagged `SCALE="6"` (millions), but the 2024 world total is
  3,267,388,705,988, which only makes sense in dollars; a test checks the size of the world totals.
- The IMF code `WBG` (West Bank and Gaza) is stored as `PSE`. Gibraltar, Kosovo and Tuvalu have IMF figures but no
  shape on the map, so they are left out and named in the manifest (`unmatched`).
- 30 places on the map have no IMF series (`missing` in the manifest). Most are US territories, such as Puerto Rico
  and Guam, whose goods are inside the US customs area and so are not imports, and very small territories.
- North Korea has no figure for 2023.
- The world total includes goods not assigned to a country: $181.5 million in 2024 and $90.6 million in 2025.

## The tariff schedule, chapters 1 to 97

`python scripts/refresh.py chapters` sends two requests: the release list (for the name and start date of the
current release) and one export of every line from heading 0101 up to chapter 98. It stores one JSON line per row
(4.9 MB), keeping the text of the rate columns as printed and the unnumbered headings ("Horses:") that the lines
under them need for their description. At start the app loads the file into an SQLite database in memory; the
tables and queries are the `.sql` files in `tariffatlas/sql/`.

- 26,246 numbered lines, of which 19,831 are 10-digit statistical lines; 11,414 lines print a general rate.
- 229 of those 11,414 general rates are written in a way the duty reader does not compute (for example "1.4606¢/kg
  less 0.020668¢/kg for each degree under 100 degrees", "5¢/kg on contents and container", or "the rate applicable
  to each garment in the ensemble"). A code that leads to one of them gets a message asking for the rate to be typed.
- The chapter 99 file is from Revision 23 and the chapters from Revision 24: each was current on its retrieval date,
  and the worksheet cites each one separately.
- Which countries belong to which free trade agreement (to find, say, Mexico's rate under USMCA) is typed by hand in
  `tariffatlas/sql/programs.sql`. The long beneficiary lists of GSP, AGOA and the Caribbean Basin programs are not
  stored, so the worksheet does not say whether an origin qualifies for them.

## US notes 50 and 52

The exception headings of the country-wide duties say only "as provided for in subdivision (b) of U.S. note 52";
the goods are listed in the note, and the notes exist only in the chapter 99 PDF (822 pages, 14 MB).
`python scripts/refresh.py notes` downloads the PDF, reads its text with pypdf, keeps notes 50 and 52 without the
page headers and footers, and stores that excerpt (136 KB). At start `tariffatlas/sources/notes.py` reads the excerpt
into the SQLite table `exemption`, one row per list entry.

- 10,877 entries: 10,861 codes of 8 digits, 13 of 10 digits, and 3 exceptions with no list (Canada and Mexico under
  USMCA, and textiles under CAFTA-DR). No entry has 6 digits.
- The PDF prints the codes of a list with no space between them ("0201.20.040201.20.02"). The reader splits them by
  the code's shape; a test checks that the 863 entries of note 52(b) are 172 lines of five and one of three, as printed.
- Every listed code starts at least one line of chapters 1 to 97, except 6 entries in chapter 98, which is not loaded.
- Note 52(f) and note 50(a)(vi) name section 232 headings, not codes; they are not read as lists (the section 232 rule
  in `customs/stacking.py` covers those goods).
- The excerpt is from Revision 24 and the chapter 99 headings from Revision 23. Every exception heading the notes
  name is in the Revision 23 file, and its text there points to the same subdivision of the note.

## USMCA rules of origin

Annex 4-B gives each heading or subheading its own rule of origin; the agreement text exists as a 270-page PDF of
Chapter 4 on USTR's site. `python scripts/refresh.py usmca` downloads it, reads its text with pypdf, keeps Annex 4-A
and Sections A and B of Annex 4-B without page numbers and the footnote "If the good is for use in a vehicle of
Chapter 87, the provisions of the Appendix to this Annex apply" (the rule then records that the footnote was there),
and stores that excerpt (309 KB). At start `tariffatlas/sources/usmca.py` reads it into the SQLite tables
`origin_rule`, `origin_alternative` and `origin_code`.

- 1,037 rules: 287 on headings or ranges of headings, 665 on subheadings, 85 on Party-specific tariff items
  (1901.10.aa); a code whose goods have different rules ("for use in a heavy truck") has one rule per scope.
- 1,417 ways to qualify (the alternatives a rule joins with "or"). 1,239 are read into a shift, codes allowed,
  codes excepted and value-content thresholds; 178 are kept as quoted text only, because their words do not fit the
  pattern: materials described in words ("tanned hides in the wet state of subheading 4106.40"), "except from more
  than one of the following", processes, and changes "within heading 27.07".
- 748 rules ask only a change of classification, 269 offer value content as one way among others, and 20 ask for
  it in every way.
- The text layer splits six words ("he ading", "tha t"); the excerpt mends exactly those. Footnote numbers are
  printed glued to codes ("8407.3415" is 8407.34 and footnote 15); the reader takes the digits after a code's
  shape as the mark.
- Where a later rule replaced a transitional one ("Beginning on January 1, 2023 ... and thereafter"), only the
  later rule is kept; the note is kept with it.
- The table of Section C ties each Party-specific tariff item to the 8-digit lines of Canada's, the United States'
  and Mexico's schedules (HS 2012), on 26 pages (4-B-182 to 4-B-207). Its columns are lost in pypdf's plain text,
  so the same refresh reads those pages in pypdf's layout mode, which keeps each word where it is printed, and
  stores them as `data/usmca/annex_4b_section_c.txt` (55 KB, trailing spaces cut, runs of blank lines kept as
  one, a form feed between pages). `parse_section_c` reads it by column, the column of each code being the
  nearest of the "(HS 2012)" headers of its page, into the tables `origin_item` and `origin_item_line`:
  140 items with 236 US lines (and 208 Canadian and 180 Mexican entries, one of each a "see"). A code belongs to the item of its own
  subheading printed on its row or nearest above it; 7407.29.aa prints its Canadian lines above its row, two
  marked "ex." (only part of the line), which is kept as `partial`; 8414.59.aa sends Canada and Mexico to
  8414.80.aa ("see"). A description heading that ends in a colon ("Parts: Of stoves or ranges (other than
  portable):") is put in front of the rows below it printed further right.
- 33 of the 236 US lines are no longer lines of the stored schedule, such as 8473.10.20 and 8473.10.40. The table
  is older than its "(HS 2012)" headers say: 13 of the 33 were already gone from the 2012 schedule (8708.29.20 in
  December 2004, 8473.30.10 and six lines of 8708.99 in February 2007). The dbt seed
  `warehouse/seeds/section_c_concordance.csv` follows each to today's lines (see "Change records of the schedule"
  below), and a good or material on one of those lines takes the item. The rules name 118 items; three of them,
  8483.50.aa, 8529.90.cc and 8702.90.bb, have no row in the table. `python scripts/refresh.py usmca_texts` stores the
  three passages of HTSUS General Note 11 (the US copy of the rules, with each item written as US lines) that give
  their lines, as `data/usmca/general_note_11_items.txt` (hts.usitc.gov answers 403 to the project's user agent, so
  Python's own is sent). The dbt seed `warehouse/seeds/section_c_supplement.csv` has one row per item: its
  description and where those words are from (Note 3 to Chapter 85 for 8529.90.cc; the stored schedule's words for
  the other two, which the Chapter 4 text does not describe), the annex's words naming it, its US lines as General
  Note 11 prints them with the passage quoted, and the three lines renumbered since (8529.90.99 to 8529.90.98 in
  2022, 8702.90.30 and 8702.90.60 to 8702.90.31 and 8702.90.61 in 2017) with the change records' entries quoted.
  `tests/test_section_c_supplement.py` finds every quote in the stored text and checks the reading on the items the
  same passages share with the table (8466.94.aa, 8702.10.bb). The store loads the rows into `origin_item`,
  `origin_item_line` and `origin_item_supplement`, and the renumbered lines into `origin_item_concordance`; the
  counts of Section C (140 items, 236 lines, 33 renumbered) leave them out. The dbt test
  `section_c_supplement_lines_resolve_to_live_lines` holds each line, renumbered or not, to today's schedule.
- The same refresh stores Articles 4.11 (Accumulation) and 4.12 (De Minimis) as `data/usmca/articles_4_11_4_12.txt`,
  one paragraph per line, for the Sources sheet of the origin workbook. The stored files were all cut from the
  copy of the PDF retrieved on 2026-12-10.
- Article 4.12.4 sends textile and apparel goods to Articles 6.1.2 and 6.1.3 of Chapter 6: de minimis by weight.
  `refresh.py usmca_texts` stores Article 6.1, paragraphs 1 to 3, from the Chapter 6 PDF as
  `data/usmca/chapter6_article_6_1.txt` (retrieved 2026-12-13; the spaces pypdf puts in "non- originating" and
  "Annex 4- B" are taken out). The origin page quotes the paragraph it applies on each result, and the workbook's
  Sources sheet quotes both.
- Section B prints no rule for headings 87.01 to 87.08; it sends them to the Appendix to Annex 4-B, which follows
  Section C in the same PDF. `refresh.py usmca_appendix` downloads the PDF again (byte for byte the copy of
  2026-12-10), reads its text with pypdf and stores Articles 1, 3, 6 and 7 and Tables A.1 and A.2 as
  `data/usmca/appendix_automotive.txt` (retrieved 2026-12-14, 28 KB): paragraphs joined across page breaks, page
  numbers left out, the footnotes of those articles gathered at the end, a table row on one line, and the spaces
  pypdf puts inside words ("high- wage", "alum inum") taken out. Two dbt seeds quote it:
  `warehouse/seeds/automotive_core_parts.csv` (Table A.1, 17 subheadings of HS 2012, three marked "Ex") and
  `automotive_thresholds.csv` (15 rows: the thresholds of Articles 3.1(d), 3.2(d), 6.1 and 7.1(d), 7.2 and 7.3(a)
  as they stand from January 1, 2023). `tests/test_automotive_appendix.py` finds every quote in the stored text
  and holds three rows of Table A.1 to words typed by hand from the PDF; the dbt model
  `stg_automotive_requirements` sets the thresholds out one row per vehicle and its test holds the three parts of
  labor value content adding up to the whole. The store loads both seeds into SQLite (`tariffatlas/sql/automotive.sql`).
- Annex 4-A (materials de minimis cannot save) is typed in by hand as code ranges in
  `tariffatlas/sql/usmca_de_minimis.sql`; a test checks that each quote is in the stored excerpt word for word.

## KORUS and CAFTA-DR rules of origin

`python scripts/refresh.py fta_origin` downloads ten PDFs from USTR (retrieved 2026-12-17; the six of 15 December
gave the same text again): KORUS Annex 6-A, Annex 4-A, Chapter Four, Chapter Six, Annex 6-B, Annex 4-B and Appendix
4-B-1; CAFTA-DR Annex 4.1, Chapter Four and Chapter Three; and ITA's page for Korea's commercial availability.
CAFTA-DR Chapter Three was read again on 2026-12-18 for its Article 3.25.9 (Treatment of Sets), the paragraph after
3.25.8; the passage of 3.25.7 and 3.25.8 read from it came out the same as stored. KORUS Chapter Six, CAFTA-DR
Chapter Four and CAFTA-DR Annex 4.1 were read again on 2026-12-20 for three more passages: KORUS Article 6.5 and
CAFTA-DR Article 4.5 (Accumulation), and CAFTA-DR Appendix 4.1-B (Cumulation in Chapter 62, the materials of Canada and
Mexico) from its title to the end of footnote 1(b), the dates on which it enters into force for each country (the
PDF splits "Unite d", "ag reement", "Mexi co" and "Cana da" there, and they are mended); the passages stored before
were not rewritten. It reads each with pypdf and stores, one JSON line each, in
`data/fta_origin/texts.jsonl`: Part II of each annex (the rules, 126 KB and 200 KB of text), Section XI of KORUS
Annex 4-A (the rules of chapters 50 to 63 with Section XI's Rules 1 to 3 and the chapter rules, 58 KB), KORUS Article
4.2.7, Article 4.2.8 (sets), Annex 4-B (the commercial availability provision, whole), Appendix 4-B-1 (without its
footnote), Article 6.6 and Annex 6-B, CAFTA-DR Article 4.6 and Annex 4.6, CAFTA-DR Article 3.25.7 and 3.25.8, CAFTA-DR
Article 3.25.9 (sets; the PDF breaks "non-originating" after its hyphen at a line end, and `passage` joins it), and the
one paragraph of ITA's page that says Annex 4-B "ceased to apply beginning on January 1, 2017". Page numbers
("6-5", "Annex 4.1-19") and footnotes are left out, footnote marks glued to a word are taken off, and the words the
CAFTA-DR PDF splits ("ch ange", "territo ry") are mended; a code alone on a line after "or" or "through" is joined to
its sentence. `tariffatlas/sources/fta_rules.py` reads the rules with the USMCA reader, which learned the KORUS and
CAFTA-DR wordings (build-up and build-down thresholds, "No change in tariff classification is required", "For
subheading 8413.92, no change ...", "chapter" in lower case), and writes the seed
`warehouse/seeds/fta_origin_rules.csv`, one row per way to qualify (2,157 rows), each with the passage it is printed
in and, for chapters 50 to 63, the stage of production it makes the good start from (`forward`).

- KORUS: 665 rules of Annex 6-A (228 on headings, 437 on subheadings), one per code line printed. Annex 6-A prints no
  rule for chapters 50 to 63, and "See Annex 4-A" for 42.02, 70.19 and 94.04, which is kept as the rule's words and
  quoted. 858 ways; 112 are kept as text only.
- KORUS Annex 4-A, Section XI: 97 rules (40 on headings, 57 on subheadings) of chapters 50 to 63, numbered 666 to 762
  after Annex 6-A's. The PDF prints each code on the rule's first line, headings without their dot ("5208-5212 A
  change to ..."); `textile_layout` adds the dot and takes the dash out of the chapter titles so the same reader takes
  them, and the rules' words are left as printed. 109 ways; 8 kept as text only (the tariff items of 54.07 and 63.03,
  which name 10-digit Korean and US lines; 55.08-55.11, 6103.10 and 63.09, whose wordings the reader does not take;
  the three "from: (a) ... or (b) ..." rules of 6107.21, 6108.21 and 6108.31). Of the 101 read, 84 are yarn forward,
  11 fiber forward and 5 fabric forward; 78 add a condition, and 44 of those say only that the good is cut (or knit to
  shape) and sewn or otherwise assembled in the territory of the Parties, which the page settles when the user ticks
  the box. The visible lining rules of chapters 61 and 62 and the rules of 42.02, 70.19 and 94.04 in Annex 4-A are
  stored or left out but not applied.
- KORUS short supply, Appendix 4-B-1: the stored text prints "List of Korea: No items." and "List of the United
  States: No items." (`short_supply_lists` counts 0 entries on each, and refuses any other line rather than guess at
  it). The seed `warehouse/seeds/korus_short_supply.csv` has one row per entry, or, for a list with none, one row
  (entry 0) quoting the list's words: two rows. Annex 4-B paragraph 13 ends the annex "on January 1 of the sixth
  calendar year in which this Agreement is in force", and ITA's page dates that January 1, 2017. The page applies
  Section XI's Rules 1 to 3 against this list, so no material is counted as originating by short supply. ITA's page
  also lists rule changes agreed under Article 4.2.3 (cuprammonium rayon yarn, effective August 1, 2024; triacetate
  filament yarn, pending); they change Annex 4-A and are not in USTR's stored text. The first is read from the
  documents that made it (below); the second is pending and not stored.
- `warehouse/seeds/korus_textile_provisions.csv`: ten provisions the page, workbook and brief quote, typed from the
  PDFs (Section XI's Rules 1 to 3, Annex 4-B paragraphs 1, 5(b) and 13, the Note of Appendix 4-B-1, ITA's sentence and
  Article 4.2.8, with the figure each sets: 10 for the sets' percent, 100000000 square meter equivalents, 20170101),
  and one row of CAFTA-DR (key `cafta_3_25_9`, agreement CAFTA-DR): Article 3.25.9, 10 percent of the adjusted value
  of the set.
- Reading "5403.42 through heading 54.08" as one range ("540342" to "540899") changed one earlier row: KORUS 96.19's
  exceptions now hold 54.04 to 54.07 too.
- CAFTA-DR: 1,017 rules (323 on headings, 694 on subheadings). The annex prints 1,016 code lines; 22.07 has one rule "Within quota" and one
  "Outside quota". 1,190 ways; 129 kept as text only.
- The exclusions from de minimis (KORUS Annex 6-B (a) to (k), CAFTA-DR Annex 4.6 (a) to (i)) are typed in as code
  ranges in `tariffatlas/sql/fta_de_minimis.sql`, each row quoting its subparagraph as stored; a test finds every
  quote in the stored text. Descriptions ("containing over ten percent by weight of milk solids") are not checked.
- The dbt test `fta_origin_rules_quote_the_annex` finds every rule's and way's words in the stored passage it names
  (Part II, or Section XI of Annex 4-A); `korus_textile_provisions_quote_the_text` finds every quote of the two KORUS
  seeds in its passage, and `tests/test_korus_short_supply.py` counts the Appendix's entries against the stored text;
  `tests/test_fta_rules.py` checks the seed is what the reader gives on the stored text.
- `warehouse/seeds/yarn_supplier_traces.csv` is not read from a source: `scripts/yarn_traces.py` writes it from what
  the origin page finds for its four worked supplier cases (the KORUS T-shirt of yarn spun in Korea from US and from
  Indian cotton, the striped shirt under KORUS, and the same shirt under CAFTA-DR): six yarns, each with where it was
  spun, its fibers formed outside the Parties, the rule of its own code (KORUS rule 672 or CAFTA-DR rule 401, both
  52.01-52.07, way 1, fiber forward) and whether it was found originating (three yes, three no). The dbt test
  `yarn_supplier_traces_hold_to_stored_rules` holds each row to its row of `fta_origin_rules`;
  `tests/test_yarn_suppliers.py` checks the file is what the app finds on the stored rules.

## KORUS rule changes after the annex (Proclamation 10053)

`python scripts/refresh.py fta_amendments` (retrieved 2026-12-18) stores, one JSON line per printed page, in
`data/fta_origin/amendments.jsonl`:

- Proclamation 10053 of June 29, 2020 (document 2020-14448, 85 FR 39821) and USTR's notice "Notice of Korea's
  Completion of Applicable Procedures ..." (document 2024-14094, 89 FR 54950), each found by its document number in
  the Federal Register API (`/api/v1/documents/<number>.json`), its full text read from the `raw_text_url` the API
  gives and cut at each `[[Page N]]` mark, so a quote's page is the page it is printed on. The text before the first
  mark (the Government Publishing Office's header) is the page "header"; the notice, one page with no mark, takes the
  page its header names (54950). Ten records for the proclamation (header, 39819 and 39821 to 39828), one for the
  notice.
- The page of USITC Publication 5060 (June 2020) that prints Annex VI (PDF page 417 of 421), the annex Proclamation
  10053 paragraph (19) modifies General Note 33 by. www.usitc.gov's file archive answers 403 to the project's user
  agent and 200 to Python's own, as for the change records.
- The page of the HTSUS General Notes (Revision 24 (2026), GN p.676) printing chapter 54 of General Note 33(o), found
  by the amended rule 4 on a page whose running head is "Korea".
- KORUS Article 4.2.3 to 4.2.5 (Consultations), page 4-3 of USTR's Chapter Four.

Each page is kept one printed line a line with single spaces and no blank lines. The same refresh writes two seeds
from `tariffatlas/sources/fta_amendments.py` and refuses to write when a quote is not on its stored page:

- `warehouse/seeds/fta_rule_amendments.csv`: one row per amended way. One row: KORUS rule 681 (54.08), way 1, as USTR
  prints it and as Annex VI prints it, read into the columns of `fta_origin_rules` (shift chapter; except from
  5106-5110, 5205-5206, 540339, 5509-5510; also from 540310, 540331-540332, 540341), with `described_from` 540339 and
  `described_word` "cuprammonium" for "cuprammonium rayon yarn of subheading 5403.39", effective 2024-08-01.
- `warehouse/seeds/fta_rule_amendment_quotes.csv`: nine quotes (Article 4.2.3 and 4.2.5; the proclamation's
  paragraphs 28, (19) and (20); Annex VI's rule and its effective clause; USTR's sentence "Pursuant to Presidential
  Proclamation 10053 this change takes effect August 1, 2024."; General Note 33's rule today), each with its source,
  document number, citation and page.
- The dbt test `fta_rule_amendments_quote_their_sources` finds each quote on its page with the same document number
  and citation, checks that every step has a quote, that the amended words are those Annex VI and General Note 33
  print, that the date is the one USTR's sentence writes, that the printed way is a row of `fta_origin_rules` with the
  same number, way, range and words, and that USTR's stored Annex 4-A still prints the old words.
  `tests/test_rule_amendments.py` checks the seeds are what the module writes and builds the test on a copy of the
  pages, once as stored and once with the notice's date changed, which it must fail.

## Change records of the schedule (USITC)

`python scripts/refresh.py hts_changes` downloads the four change records `tariffatlas/sources/hts_changes.py`
lists and stores each whole as text in `data/hts/change_records/` (2005 Supplement 1, 2007, 2017 Basic, 2022; 13,161
entries in all). Each is the schedule's own record of what an edition changed: "8708.29.2000 Deleted 2004/12/18
P.L. 108-429", "1901.90.38 Redesignated as 1901.90.60 January 1, 2017 PP 9549". The 2017 record also covers the
changes of July 1, 2016 (the Information Technology Agreement's expansion, PP 9466). The two older records come from
www.usitc.gov's file archive, which answers 403 to the project's user agent and 200 to Python's own, so those two
are asked for with Python's default one; nothing else differs.

What a record does not say is where the goods of a deleted line went: it lists the line deleted and the lines
added. The concordance takes that from the words of the lines in the editions before and after (the 2005, 2006 and
2007 chapter PDFs, the 2012 and 2016 delimited files, the 2017 preliminary and 2021 and 2022 CSV files of the USITC
archive at https://www.usitc.gov/harmonized_tariff_information/hts/archive/list), which were read for this and are
not stored; each step's `from_words` and `to_words` quote them. The seed has 49 steps for the 33 lines, each with
`record_entries`, the record's entries quoted as stored (a test finds every one in the stored text, with its date
and source), `share` (which goods of a split line took this one) and `to_holds_more` (goods the new line holds that
were never the old line's, so the item covers only part of it). The dbt model `stg_section_c_concordance` walks the
steps to 45 lines of today, all in the stored schedule (the dbt test `section_c_lines_resolve_to_live_lines`).

## US imports by code (UN Comtrade)

`python scripts/refresh.py comtrade`, or the Airflow DAG `airflow/dags/refresh_trade.py` (see the README), asks the
preview API for every 6-digit code of the stored chapters 1 to 97 (5,612 codes, 450 to a call) for each partner in
`data/comtrade/partner_codes.csv`, writes the codes with trade of each to `data/comtrade/partners/<ISO3>.csv`, and
joins them in `data/comtrade/us_imports_hs6.csv`. The year is 2023, the year of the WITS tables the scenario starts
from, because the code-level figures are used only as shares inside each WITS product group. Stored: the 40
partners the US imported most from in 2025 by the IMF's count, from Mexico to Ecuador, and 60 more that came in with
the run over every partner, 20 more when the refused ones were asked again, 25 more on the next retries and 23
more on the retries after them, and the last 65 merged on 2026-12-12: 154,337 codes in all (145,199 before those
65, 144,870 before the 23, 143,845 before the 25, 139,555 before the 20, 100,922 for the 40). Sixteen came in with
no US imports at all, so their files hold only the header: Aland, American Samoa, Antarctica, St Barthelemy,
Western Sahara, Guernsey, Guam, the Isle of Man, Jersey, Liechtenstein, St Martin, Monaco, the Northern Mariana
Islands, North Korea, Puerto Rico (inside the US customs territory) and South Georgia. The
codes and dollars of each, set against the IMF's total for 2023, are in `data/comtrade/coverage_report.csv` (below).
The nine fetched first:

| Partner | Codes with trade | US imports, 2023 |
|---|---|---|
| Canada | 4,581 | $409.6 billion |
| Mexico | 3,978 | $469.1 billion |
| China | 4,647 | $438.0 billion |
| Germany | 4,215 | $152.7 billion |
| Japan | 3,886 | $147.6 billion |
| Korea | 3,438 | $117.9 billion |
| Vietnam | 2,601 | $117.7 billion |
| Taiwan | 3,223 | $87.6 billion |
| India | 3,933 | $85.9 billion |

- Canada, Mexico and China were fetched on 2026-12-09 and merged again on 2026-12-10 from the cached answers, which
  give the same 13,206 records. The six others were fetched on 2026-12-10 by the DAG (78 calls, no refusal). The
  other 31 of the 40 were fetched on 2026-12-11 by the DAG in Docker with `TRADE_TOP_N=40` (405 calls, 48 of them
  refused and retried; README, "The full run, unattended, in Docker"). The 60 more came in on 2026-12-11 with the run
  over every partner, before Comtrade refused the rest; `merge`, `manifest`, `history`, `shares` and `report` were
  then run on the stored files without calling Comtrade. The last 65 were fetched by the run over every partner
  started on 2026-12-11 at 22:04 UTC (between 00:36 and 11:15 UTC on 2026-12-12) and kept in the answer cache;
  the DAG run of 2026-12-12 with `TRADE_PARTNERS` set to the 66 partners of gaps.csv merged them from the cache with
  no new call, asked chapter 99 for every partner (57 new calls, no refusal) and ran the Spark jobs and the report:
  triggered at 13:52:11 UTC, done at 14:11:13, 19 minutes (README, "The last 65 refused partners and chapter 99").
- The preview refuses calls after a few in a row (HTTP 429, then 403 for some minutes). Each partner is retried with a
  doubling wait, and each answer is kept under `.cache/comtrade` (not committed), so a stopped run starts where it was.
- `data/comtrade/gaps.csv` lists the one partner without a file and why: the US Virgin Islands have no current
  Comtrade code (their only one, 850, ended in 1980). A partner Comtrade refused to the last retry would be listed
  with the batch refused (its first and last code) and the HTTP status, named as the preview's throttle.
- `data/comtrade/chapter99.csv` is written by the DAG's `chapter_99` task: for each of the 233 partners with a file,
  US imports from it in 2023 under Comtrade's chapter 99, "commodities not specified according to kind" (one call
  each, `cmdCode=99`), with a reason where there is none. All 233 have a figure; it is 0 for 18, the 16 without trade among them.
- `data/comtrade/coverage_report.csv` is computed by the DAG's `report` task: per partner with trade (217), its rank
  by 2025 US imports (IMF), the codes with trade, their dollars, the IMF's figure for 2023, at CIF as Comtrade
  counts: `share_cif` (dollars by code over the IMF figure), `chapter99_usd`, `chapter99_share_of_gap` (the part of the
  shortfall chapter 99 accounts for, at most all of it; blank where the codes already reach the IMF total),
  `share_with_chapter99_cif` (codes and chapter 99 over the IMF figure), `flagged_cif` = yes when that is more than 5%
  from 1 and `reason_cif`; then at FOB, the customs value the IMF figure is: `fob_to_cif` (the partner's FOB / CIF,
  from `valuation_basis.csv`, which chapter 99 and the codes `freight_by_code.csv` has no ratio for are scaled by),
  `codes_fob_to_cif` (the codes at FOB, each at its own ratio, over the codes at CIF), `comtrade_fob_usd`,
  `chapter99_fob_usd`, `share_fob`, `share_with_chapter99_fob`, `flagged` = yes when that is more than 5% from 1, and
  a note saying which case it is. The paragraph below is the report at CIF; at FOB Serbia (112.94%), Australia
  (93.21%), Samoa (92.13%), the Solomon Islands (94.60%) and Palau (94.82%) are flagged; the last two were within 5%
  at the partner's ratio, and their own codes carry more freight (0.9038 for 0.9096, 0.8722 for 0.8805).
  On the codes alone 42 partners fall more than 5% short, seven of the 40 largest among them (Singapore 84.3%, the
  Netherlands 85.1%, Australia 88.1%, Switzerland 91.3%, the United Kingdom and Ireland 91.8%, Costa Rica 93.6%).
  Chapter 99 ("commodities not specified"), where the US reports its own chapters 98 and 99, such as US goods
  returned, closes the gap of 34 of them, those seven included: for Singapore $6.70 billion, and the codes plus that
  are 100.9% of the IMF total. For Australia it explains 66.1% of the gap and the 4.02% left is within 5%. The 57
  partners flagged are all above the IMF total once chapter 99 is added (the furthest the Palestinian territories
  136.2%, Fiji 138.2%), none below: nothing is missing from the download, and Comtrade and the IMF count those
  partners differently. The IMF has no 2023 figure for 14 (Andorra, the Cayman Islands, ...), which are not judged.
  For a partner flagged at CIF, `reason_cif` gives the largest bridge of `comtrade_imf_reconciliation.csv` between
  the IMF figure and Comtrade's count: valuation basis for 56, partner attribution for Serbia. For a partner flagged
  at FOB, `reason`, `reason_usd` and `unexplained_usd` give the largest bridge once valuation is taken out
  (`is_reason_fob`), its dollars and the unexplained remainder: partner attribution for Serbia, revision vintage for
  Australia, Samoa, the Solomon Islands and Palau, a remainder of $0 for all five.
- `data/comtrade/freight_by_code.csv` is computed by the PySpark job `tariffatlas/spark/freight_by_code.py` and is
  the dbt mart `freight_by_code` row for row: per partner and 6-digit code with trade (154,337 rows, 217 partners),
  value_usd, Census's customs value, charges and CIF of the code's 10-digit lines from that partner in the trade's
  year (2023), fob_to_cif (customs over CIF), partner_fob_to_cif (from `valuation_basis.csv`), basis (`census` for
  153,683 codes, `partner` for 654, $883,800,807 of $3,043,406,781,630), reason (why Census gives no ratio) and
  value_fob_usd. Fiji's mineral water (2201.10) 0.9170, its other waters (2201.90) 0.6306, the partner 0.7227.
- `data/comtrade/valuation_basis.csv` is the dbt model `int_valuation_basis`, written beside the reconciliation: per
  partner in `totals.csv` (218 with the world), Comtrade's totals at CIF and FOB, the freight between them,
  `fob_to_cif` and `freight_share_of_fob` (Fiji 0.7227 and 38.4%, the world 0.9721 and 2.9%).
- `data/comtrade/comtrade_imf_reconciliation.csv` is the dbt mart of the same name, written by every warehouse build
  and by the DAG's `reconcile` task: per partner with codes and an IMF figure for 2023 (203), seven rows, one per
  bridge from the IMF figure to the codes, in whole dollars, with where each step starts and ends, the IMF figure,
  the codes, Comtrade's chapter 99, `is_reason`, `is_reason_fob` and Census's customs value, charges and imports for consumption. The
  IMF's US figure is Comtrade's total at FOB to the dollar for 114 of the 203; Census's 2023 customs value today
  equals it for 28 of 201, since Census revises the last three years each June.
- `data/imf/notes.json`: the IMF publishes no footnote per partner for its US figures. What it publishes is in the data
  message: the series is named "Imports of goods, Cost insurance freight (CIF), US dollar" with `VALUATION="CIF"`,
  the source is "Country Authorities; National Summary Data Pages (NDSPs)", every observation is `DERIVATION_TYPE="M"`
  ("Mixed-type data") and the series is `OVERLAP="OL"`, whose description warns of "timing differences in the
  collection, processing and publication". The figure is nonetheless the US customs value (Panama's $527,130,936 is
  Comtrade's FOB to the dollar). Census's definitions say what its totals count.
- Partner codes come from Comtrade's reference list, not from ISO numbers. Where an ISO code has two current
  Comtrade codes, trade is under the one that takes in attached territories: France 251 (not 250), Switzerland 757
  (not 756), Norway 579 (not 578); India is 699. Taiwan has code 158 in the list, but its trade is recorded under
  490, "Other Asia, nes": US imports of 847130 in 2023 are $2,092,159,370 under 490 and none under 158.
- With each code's value the partner files keep Comtrade's net weight in kilograms (`net_wgt_kg`, which Comtrade
  estimates for some codes) and its quantity (`qty`) in the unit its code names (`qty_unit_code`: 5 items, 6 pairs,
  7 liters, 8 kilograms, 11 dozens, -1 none; the list is Comtrade's
  https://comtradeapi.un.org/files/v1/app/reference/QuantityUnits.json). They were added on 2026-12-10 by reading
  the same cached answers again: every value is unchanged.
- The stored value is the one Comtrade marks as primary. For the 13,206 records of Canada, Mexico and China it equals
  Comtrade's CIF value. The totals differ from the WITS tables (Canada $429.6 billion), which is why only shares are
  taken from them.
- `data/comtrade/covered_shares.csv` is computed, not downloaded: `python -m tariffatlas.spark` (PySpark, local mode;
  three jobs in order) adds each partner's trade by code up to the 16 WITS product groups with the dollars on the lists of US
  notes 50 and 52 for its country-wide heading and the covered share; 1,337 rows for the 86 partners with a live
  country-wide heading (131 of the 217 with trade, such as Laos, have none), written on 2026-12-12. Columns: partner, year, heading, product_group, imports_usd, listed_usd (on a list the code alone
  decides), conditional_usd (on a list with a condition only), covered_share, covered_share_if_conditions_met,
  basis and lines_usd. Every partner's rows are on the even split (basis `even split`) except Canada's and Mexico's:
  the step `covered_shares_hts10` rewrote their 32 rows on 2026-12-17 with each code measured by its 10-digit lines
  in every chapter (below), basis `10-digit lines` on all 32 groups, lines_usd their Comtrade dollars (Canada's
  Chemicals 97.4% of its dollars, the codes with no line in the 12 months keeping the even split).
- `data/comtrade/covered_share_codes.csv` is computed by `tariffatlas/spark/covered_shares_hts10.py` (written on
  2026-12-17): for Canada and Mexico, every 6-digit code of their 2023 Comtrade trade (8,559 rows) with the share of it
  the unconditional lists of US note 52 take out of their country-wide heading. Columns: partner, year, heading, hs6,
  basis (`10-digit lines` for the 7,893 codes whose lines in `data/census/usmca_monthly_hts10_all/` add up to more
  than $0 over November 2025 to October 2026, `even split` for the 666 with no line in those months), imports_usd
  (Comtrade), subheadings, listed_subheadings, even_listed_share (listed subheadings over subheadings, kept for every
  code), lines, line_usd and line_listed_usd (Census's dollars of the code's lines and of its listed lines over the 12
  months), line_listed_share (blank on the even split), listed_share and conditional_share (the shares used),
  first_month and last_month. A line is listed when an entry of 2, 4, 6 or 8 digits lifting the partner's heading
  starts its number or an entry of 10 digits is its number (the seven 10-digit entries of note 52(b) that lift Canada's
  and Mexico's headings; the claims mark the same lines). Mexico's 7106.91 (unwrought silver) is 100% listed by line,
  50% by the even split; Canada's 1205.10 (rapeseed) 18.66% by line (the single line 1205.10.0010), 0% by the even
  split. The dbt model `int_note52_code_shares` gives the same line shares from the same files (the dbt test
  `covered_share_codes_match_the_dbt_lines`, within a cent); on Snowflake the file would land in
  `RAW.COVERED_SHARE_CODES` (infra/snowflake.tf, never applied).
- `data/census/usmca_claims_hts10_all.csv` is computed by `tariffatlas/spark/usmca_claims_hts10.py` (written on
  2026-12-18) from `data/census/usmca_monthly_hts10_all/`: Canada's and Mexico's imports summed by year, month,
  partner and 10-digit line in every chapter, 176,391 rows over November 2025 to October 2026 (12 MB). Columns: year,
  month, partner, hts10, hs6, imports_usd, claimed_usd (program S or S+ on a rate provision that is not dutiable),
  claimed_dutiable_usd (S or S+, dutiable), program_free_usd (rate provision kind `program`), dutiable_usd, in dollars
  with cents (all whole here). $743,909,852,529 claimed free of $995,478,566,781. The dbt model
  `usmca_claims_monthly_hts10_all` sums the same files (the dbt test `usmca_claims_hts10_all_match_the_spark_job`,
  within a cent on every row; `tests/test_usmca_claims_all_chapters.py` repeats the sums in plain Python); on Snowflake
  the file would land in `RAW.USMCA_CLAIMS_HTS10_SPARK` (infra/snowflake.tf, never applied).
- `data/comtrade/ordinary_rates.csv` and `data/comtrade/non_ad_valorem.csv` are computed by the second job, from
  the trade by code and the ordinary (column 1 general) rates of HTS chapters 1 to 97, written on 2026-12-12. One row
  per partner and product group (2,802 rows, 217 partners): imports_usd, ad_valorem_usd (on subheadings whose rate is Free or a plain
  percentage), other_usd (specific, compound or other rates, not averaged), unmatched_usd (codes with no line),
  ad_valorem_lines, other_lines, simple_average and weighted_average (percent; blank in a group with no ad valorem
  subheading), fob_to_cif (the group's FOB / CIF: its codes' own ratios from `freight_by_code.csv`, weighted by
  trade, which its AVEs by code are each scaled by at their own ratio; Fiji's Food Products 0.704363), then ave_usd, ave_lines, simple_average_with_ave and weighted_average_with_ave, filled in by the third
  job (the trade and lines at rates per unit with an ad valorem equivalent, and both averages over the ad valorem and
  AVE lines). `non_ad_valorem.csv` lists the 39,354 partner subheadings behind other_usd with their rate text and
  trade. Each code's trade is split evenly over its 8-digit subheadings.
- `data/comtrade/unit_values.csv` is computed by the third job (`tariffatlas/spark/unit_values.py`), written on
  2026-12-12: one row per line of `non_ad_valorem.csv` (39,354), with hs6_trade_usd, the rate's unit (kg, each, doz.,
  liter), hs6_quantity (the code's net weight, or its quantity in that unit), unit_value_cif_usd (Comtrade's trade
  over that quantity), fob_to_cif (the code's own FOB / CIF from `freight_by_code.csv`), freight_basis (census, or
  partner where Census has no line), unit_value_usd (at FOB: the CIF one times fob_to_cif), specific_usd (dollars
  per unit), ad_valorem_part, ave_cif and ave (percent, at CIF and at FOB, the customs value duty is charged on),
  subheadings (of the 6-digit code), spread (yes when the code has more
  than one) and reason (why there is no AVE; blank when there is one). 27,370 rows have an AVE.
- `data/comtrade/unit_values_hts8.csv` is computed by the fourth job (`tariffatlas/spark/unit_values_hts8.py`) from
  `data/census/imports_hts10_units.csv`: one row per line of `non_ad_valorem.csv` (39,354), with census_year (2025),
  census_lines, census_value_usd and census_units (the subheading's 10-digit lines from that partner), value_usd and
  quantity of the lines that have a quantity in the rate's unit (kg, t, kg contents, each, doz., liter, bbl, pf.liter,
  pr., m2, gross, line/gross, thousand, kg content, kg sugars, clean kg; for a watch rate, the number of watches from
  the movement line, and for a rate on two metals, each metal's content kilograms), unit_value_usd,
  specific_usd, second_unit, second_quantity and second_specific_usd (a rate of two amounts), ad_valorem_part, ave,
  ave_hs6 (the AVE by 6-digit code of `unit_values.csv`, at FOB, for comparison; Census's own values are customs
  value and need no scaling) and reason. 11,784 rows have an AVE. It also
  fills seven more columns of `ordinary_rates.csv`: ave_hts8_usd, ave_hts8_lines, simple_average_with_ave_hts8,
  weighted_average_with_ave_hts8, covered_share_with_ave and covered_share_with_ave_hts8 (percent of the group's
  imports at an ad valorem rate or with an AVE by code, by subheading) and scenario_basis (`subheading` or `code`, the
  averages a scenario from trade by code starts from; blank where neither exists).
- The 17 partners without trade by code (the US Virgin Islands, which have no Comtrade code, and 16 with an empty
  file) and the 131 with trade but no live country-wide heading use the flat coverage assumption; for the 131 no
  extra duty applies, so it changes nothing.
  Taiwan's trade by code is stored, but WITS has no US table for it; its rows of covered_shares.csv and
  ordinary_rates.csv give it a country scenario, a diversion page and a row in the every-origin scenario, at the
  ordinary rate of its own goods.

## US imports from Canada and Mexico entered under USMCA (Census)

`python scripts/refresh.py census` downloads Census's monthly U.S. Imports of Merchandise files (up to 300 MB each)
into the git-ignored `.cache/census`, reads the Canadian (country code 1220) and Mexican (2010) lines of their
`IMP_DETL.TXT` (fixed width, 688 characters; layout at
https://www.census.gov/foreign-trade/reference/products/layouts/imdb.html), adds them up by 6-digit code, program
indicator and rate provision, and stores one file per month, `data/census/usmca_monthly/YYYY-MM.csv`, from April 2025:
each month's file's year to date less the file before it (January's year to date alone). A month already stored is
not read again, so a new file from Census adds one month; the latest month is found by asking for each month's file
from the month before today backwards (a HEAD request). The nine months of 2025 add up exactly to December's year to
date less March's, the April-to-December period stored before (28,829 lines of partner, code, program and rate
provision, every amount equal); no month of the 19 has a negative value. Values are
imports for consumption in dollars (`value_usd`), with the dutiable value and the calculated duty beside them.
Census's international trade API has the same rate provision (variable `RP`), but on 2026-12-11 every call without a
key was redirected to its "missing key" page, and a key needs a sign-up, so the files are used. Canada $611.9 billion
and Mexico $947.2 billion over the 19 months, all chapters; 73.1% and 74.7% entered free with a USMCA claim (76.9%
and 76.3% of chapters 1 to 97, the part the mart `usmca_claimed_share` uses). The share fell through 2026: Canada's
chapters 1 to 97 were 84.4% claimed in December 2025 and 69.4% in October 2026.

`python scripts/refresh.py census_monthly_hts10` reads the same zips again for the lines of 13 chapters (40, 44, 70,
72, 73, 74, 76, 83, 84, 85, 87, 90 and 94, `census.CLAIM_CHAPTERS`; picked out by their first two characters before
decoding) and keeps each 10-digit number apart instead of adding it up to its code:
`data/census/usmca_monthly_hts10/YYYY-MM.csv`, one file per month as above (each month its file's year to date less
the file before it, line by line), 289,099 rows in 19 files (14 MB), read in 76 seconds on 2026-12-16. These are the
chapters where the passenger-vehicle list (note 33(b)), the wood-product lists (note 37(b), (d) and (f)), the steel
and aluminum derivatives (note 16(c)) and the truck lists (note 38(b), (c) and (i)) name lines of 8 and 10 digits;
`census.claim_chapters` works them out of `data/hts/list_codes.csv`, and the refresh stops if the lists name a line
in another chapter. Until 2026-12-16 the files held chapters 44, 87 and 94 alone (47,021 rows). Each month's lines add up to the 6-digit file of the same month, partner by partner, code by code, program by
program and rate provision by rate provision, to the dollar (the dbt test `usmca_claims_hts10_add_up_to_hs6`, and
`tests/test_usmca_claims_hts10.py` in plain Python on two months).

`python scripts/refresh.py census_hts10_all` reads the same zips for every chapter, 01 to 97 (`census.ALL_CHAPTERS`),
for the latest 12 months only, the lines of Canada (Census code 1220) and Mexico (2010) picked out by chapter and
country before decoding: `data/census/usmca_monthly_hts10_all/YYYY-MM.csv`, same columns, 348,920 rows in 12 files
(November 2025 to October 2026, 16 MB), read in 50 seconds from the cached zips on 2026-12-17. A month that leaves
the window is deleted at the next refresh. Every month's lines add up to its 6-digit file in every chapter, partner,
code, program and rate provision, to the dollar (the dbt test `hts10_all_lines_add_up_to_census_hs6`, and
`tests/test_note52_lines_all_chapters.py` in plain Python over the 12 months); in the 13 claim chapters they are
the rows of `usmca_monthly_hts10/` exactly. 96 chapters have a line (77 is reserved). On Snowflake the files would
land in `RAW.CENSUS_MONTHLY_HTS10_ALL` (infra/snowflake.tf, never applied). The claims of every chapter are read
from these files by line too (the incremental dbt model `usmca_claims_monthly_hts10_all` and the Spark job
`usmca_claims_hts10`, whose sums each month hold to the 6-digit claims code by code to the dollar, the dbt test
`usmca_claims_hts10_all_add_up_to_hs6`).

Why April: in January and February 2025 no Canadian or Mexican line had rate provision 19; in March, when Executive
Orders 14231 and 14232 freed goods entered free under USMCA from the duty of heading 9903.01.10 (from March 7),
Canada's lines at 19 came to $22.6 billion and Mexico's to $30.6 billion in that month, while those at 18 fell. Census's
download page did not list the 2026 files when the April-to-December period was stored, but the files for January to
October 2026 answer at the same address pattern (checked 2026-12-11; November's did not yet).

**Rate provision codes**, quoted from https://www.census.gov/foreign-trade/reference/rpcodes.html (which lists 17;
the page at /reference/codes/rp.html does not). Kind is this project's: `program` marks the two codes of a free
entry under a special program or a free chapter 99 rate. The same rows are the dbt seed
`warehouse/seeds/rate_provisions.csv`.

| Code | Kind | Census's definition |
|---|---|---|
| 00 | free | Articles entered into bonded warehouses or Foreign Trade Zones, duty not applicable. |
| 10 | free | Free under specific provisions for free status prescribed in Rates of Duty columns of HTS chapters 01 to 97, inclusive; or free under certain special classification provisions in HTS chapter 98 except those referred to, by HTS number, elsewhere in this list of rate provision codes. |
| 11 | free | Articles entered into the U.S. Virgin Islands from foreign countries for which no duty is calculated. |
| 13 | free | Free as articles to be processed under bond for exportation, including processes which result in articles manufactured or produced in the United States (see HTS number 9813.00.0520); or free for manufacture in bonded warehouse and export. |
| 14 | free | Free as supplies for certain vessels and aircraft. Includes equipment and repairs to vessels if duty remitted. |
| 16 | free | Free as articles imported by or for the United States Government which otherwise would be dutiable under specific provisions in HTS chapters 01 to 97, inclusive, were it not for the following provisions for free entry in HTS chapter 98, subchapter VIII |
| 17 | free | Free for HTS numbers 9817.00.92, 9817.00.94, or 9817.00.96. |
| 18 | program | Free under provisions established by legislation, Presidential Proclamation, or administrative action not covered by a more specific free rate provision. Free items specified in chapter 99 of the HTS and articles claiming free entry under special programs such as the Generalized System of Preferences (GSP) are assigned rate provision code 18. |
| 19 | program | Free under provisions for the free status prescribed in Rates of Duty columns of HTS chapter 99. |
| 61 | dutiable | Dutiable at rates prescribed in the General Rates of Duty column of HTS chapters 01 to 97, inclusive. |
| 62 | dutiable | Dutiable at rates prescribed in the Rates of Duty column labeled "2" of HTS chapters 01 to 97, inclusive. |
| 64 | dutiable | Dutiable at rates prescribed in the Special Rates of Duty column in HTS chapters 01 to 97, inclusive. |
| 69 | dutiable | Dutiable at rates prescribed in Chapter 99 of HTS. Duty reported. |
| 70 | dutiable | Dutiable at various or special rates prescribed in Rates of Duty columns of HTS chapters 01 to 97, inclusive. No duty calculated. |
| 79 | dutiable | Dutiable at rates prescribed in Rates of Duty columns of HTS chapter 99. No duty calculated. |

**Program indicators** (country subcodes) found on Canadian and Mexican lines, quoted from
https://www.census.gov/foreign-trade/reference/codes/csc.html. The file writes "0" as "00" and pads the letters
with a space.

| Code | Census's description |
|---|---|
| 0 | Country of Origin: No special programs claimed |
| 1 | Country of Shipment: Country of Shipment, Country of Origin Unknown |
| C | Agreement on Trade in Civil Aircraft |
| K | Agreement on Trade in Pharmaceutical Products |
| L | Uruguay round Concessions on Intermediate Chemicals for Dyes |
| S | U.S. - Mexico-Canada Trade Agreement: Immediate or staged elimination of duties and barriers to trilateral trade in goods originating in the United States, Mexico, and Canada. |
| S+ | U.S. - Mexico-Canada Trade Agreement: Designated for certain agricultural tariff rate quota (TRQs) goods, agricultural staging goods, and textile tariff preference level (TPL) goods. |

A dollar counts as **entered free under USMCA** when its program is S or S+ and its rate provision is of kind free
or program; with S or S+ and a dutiable rate provision it is **claimed but dutiable** (mostly section 232 goods).
Taken as the issue first proposed, a free entry under a special program (18 or 19, any program) as a claim, the
share is nearly the same overall (82.63% against 82.24% of Canada's chapters 1 to 97) but wider in some groups; both
are kept in the mart. Chapters 98 and 99 are left out of the mart's groups. The real lines of three codes are
stored in `tests/data/census/` and checked by hand to the dollar against the nine 2025 months added up
(`tests/test_census.py`).

## Antidumping and countervailing orders

ITA's AD/CVD search page is a web application; the list it shows comes from a public JSON address
(`api/public/cases`, read from the page's own settings), which needs no key. It gives 1,664 cases, of which 1,214 are
open: 843 antidumping (A-) and 371 countervailing (C-). It has no HTS codes and no order dates.

`python scripts/refresh.py adcvd` then searches the Federal Register once for each open case number among ITA's
notices (newest first, up to 500 results), keeps the notices whose title shows they print the scope (an order, an
amended order or a continuation after a sunset review; not the monthly lists of cases, reviews or rescissions), and
downloads the newest of them, up to four, until one prints HTS numbers. When that notice does not say when the order
was published, the order notice itself is downloaded too. A notice that continues several orders at once is used for
all of them. Of each notice only the bracketed case numbers, the scope section (and the appendices it points to) and
the first background paragraph are stored, 1,866 KB. The run takes about two hours; downloaded texts are kept in
`.cache/adcvd` (not committed).

- 907 open cases (644 antidumping, 263 countervailing; 291 on China) have a stored notice whose scope names HTS
  numbers, 14,051 numbers in all. The order date is known for 849 of them, from the order notice or the sentence "On (date), Commerce published ... the order".
- 307 open cases are listed in `data/adcvd/gaps.csv` with their reason: 306 have no stored notice that prints HTS
  numbers in the scope, and 1 is on a country the map does not have (Kosovo). In a sample of 25 of the 306, searched
  again by hand, 21 had no order or continuation notice at all, only investigation notices: the case is still being
  investigated, or ended without an order, though ITA's list still calls it open (aluminum extrusions from 2023 are
  among them). 3 had a scope notice in which the reader finds no HTS number, and 1 had no Federal Register notice.
  So most gaps are not orders, but some are, which is why the worksheet names the origin's gaps.
- An HTS number is read when written with dots and at least six digits (8202.39, 8202.39.00, 8202.39.0040 or
  8202.39.00.40). Four-digit headings ("headings 8202 to 8205") are not read.
- The scope reader takes the text under "Scope of the Order(s)" up to the next section of the notice, and the
  appendices when the scope points to one. A notice that sets several orders at once gives all of them the numbers of
  all its scopes, which for orders on one product from several countries are almost always the same.


### Deposit rates of each producer and exporter

`python scripts/refresh.py rates` searches the Federal Register for each of the 907 orders with a stored scope (the
same search as above, kept in `.cache/adcvd/search`), and downloads the final results of the three newest reviews
and the order notice; when there is no order notice in the online text, the final determination. Of each notice
only the rate tables as printed (fixed-width text, so that columns can be told apart, with the words just above
each table, back to the previous table), the sentence giving the period of review or investigation, the cash
deposit section and any appendix that lists the companies not examined one by one are kept, 5.8 MB for 1,480
notices. The run took about 25 minutes with two processes on 2026-12-10; nothing failed. On 2026-12-12 the excerpts
were cut again from the same downloaded texts (kept in `.cache/adcvd`, nothing fetched), to add the appendices and a
longer text above each table; the retrieval date stays 2026-12-10.

On 2026-12-14 the excerpts were cut again, from the same downloaded texts, to keep also the paragraphs of the cash
deposit section that state a rate in words (at most 12 a notice), each table's heading, the sentence of an order
notice that sends the reader to the final determination for its rates, and a list of companies printed in a footnote.
The search results of each case (also cached) gave the final determination for the 10 orders whose notice points
to one, and the order notice for 2 more, which the earlier choice had passed over (float glass products from China,
2026-06647; raw flexible magnets from China, countervailing, E8-21719, which replaces its reprint Z8-21719): 12
documents were fetched, and 1,491 are stored, 7.7 MB.

- 889 orders have a rate read: 385 from at least one review, 504 from the order notice (or the final determination
  it points to) only. 865 have a rate for all others (the all-others rate, or the country-wide rate of China,
  Vietnam, Russia and the other non-market economies). 287 of the 291 orders on China have rates.
- 6,993 company rows; 2,766 of them, under 121 orders, are exporter and producer pairs. 16 rows under 5 orders
  are in dollars per kilogram (frozen fish fillets from Vietnam, garlic from China); they are shown, not counted.
  18 rows under 5 orders are read from sentences, not tables (cement from Japan, pencils from China, and one company
  each in reviews of polyethylene bags from Thailand, polyester staple fiber from Taiwan and hand trucks from China).
  Every row keeps the line or sentence it was read from and the heading it is printed under.
- 96 notices print a rate for the companies not selected for individual examination. 90 notices, under 51 orders,
  list those companies in a way the reader splits: numbered, without numbers, as exporter and producer pairs (4
  notices, 726 rows), or in a footnote (1 notice): 3,803 items, 4,133 names (an item naming several companies,
  separated by semicolons, gives a row for each). The 6 left (aluminum sheet from Turkey, raw honey) name none.
- Each notice on several countries keeps, as `docket`, the case numbers in the order its head prints them
  ("[C-570-061, C-533-876]"; `cases` is sorted). Three notices whose tables carry no usable country are placed by
  that order, checked against the title and anything printed beside the rows: biodiesel from Argentina and
  Indonesia (2017-28480), polyester staple fiber from China and India (2018-05371) and cold-drawn mechanical tubing
  from China and India (2018-02045). Each row so placed is printed under "rows N of M in the order the head lists
  ...".
- 18 orders are listed in `data/adcvd/rate_gaps.csv`, each with its reason: 9 have no review result and no order
  notice in the online text (the Federal Register's online text starts in 1994); 6 have as their only stored notices
  Commerce's yearly lists of old orders it did not revoke, which print no rates; 2 are suspended by an agreement
  (sugar from Mexico, uranium from Russia), which sets no rates; and 1 has an order notice that points to a final determination the Federal
  Register's search for the case does not return (pressure pipe from China, countervailing, E9-6103).
- A notice published on 2026-12-10, the CTL plate review from Korea, is the newest stored; the oldest is from 1995.

## WTO notices against US goods

`python scripts/refresh.py wto_notifications` asks the WTO's public document search (docs.wto.org, no sign-in) for
the notices under Article 12.5 of the Agreement on Safeguards (symbol G/SG/N/12/*) of each member in
`tariffatlas/sources/wto.py` and keeps those circulated from 1 January 2025. Each is downloaded as a PDF through
`directdoc2.aspx` (G/L/1237/Suppl.2 is the file `1237S2.pdf`) and read with pypdf.

- `data/wto/notices.jsonl`: all 23 notices found, with their whole text, symbols, date, member, and whether they are
  a proposal and against the US.
- `data/wto/notices.csv`: the 18 against the US (the UK 10, India 4, the EU 3, Japan 1). Each has its status and the
  sentence that states it (`status_quote`), the sentence giving the measure's form (`form_quote`), the US measure it
  answers (`measure_quote`), the extra rate the notice states, if any, and its number of product lines. A test holds
  every quote word for word to the stored text. All 18 are `proposed`: none is yet reported in force, suspended or
  withdrawn.
- `data/wto/notice_lines.csv`: the 6,260 product lines of the EU's three notices, by annex: 108 of G/L/1237/Suppl.1
  and 1,221 of Suppl.2, each at 25%, and 4,931 of G/L/1574, with no rate (the EU chooses "from among" them). Each
  line keeps its 8-digit CN code as printed and its 6-digit HS code. No HS code is on the rated lists of two notices.
- `data/wto/us_exports_hs6.csv`: US exports in 2025 by 6-digit HS code to each place a listing notice taxes (the 27
  EU members; the EU has no single Comtrade partner code), from the UN Comtrade preview API (`flowCode=X`, FOB),
  asked by the same batches of codes as the imports and cached in `.cache/comtrade`.

- `data/eurostat/imports_from_us_cn8.csv` (`python scripts/refresh.py eurostat_cn8`, and the Airflow task of the same
  name): each EU member's imports from the US in 2025 by 8-digit CN line (`partner`, `year`, `cn8`, `hs6`,
  `value_eur`), from Eurostat's Comext (dataset DS-045409, flow 1, partner US, `VALUE_IN_EUROS`), one SDMX-CSV call a
  member: 112,285 lines with trade, from 2,033 for Croatia to 6,845 for France. The answer holds every level of the
  nomenclature; only the 8-digit lines are kept. Lines Eurostat keeps confidential (codes ending in X, such as
  `90XXXXXX`, given only by chapter) match no listed line and are left out; their euros per member are in the manifest
  (`confidential_eur`; Germany EUR 200,491,849 of EUR 70.07 billion, the Netherlands EUR 369,185,594). Values are in
  euros at the member's border (CIF), the partner being the country of origin; only the split of each 6-digit code
  between its lines is used, so neither the currency nor the valuation matters.
- `data/eurostat/listed_codes.csv` and `listed_groups.csv`, written by the PySpark job `eu_listed_lines` from the two
  files above: for each notice, member and 6-digit code the notice lists (56,374 rows), the code's CN lines with
  trade, the printed ones, their euros and the share the printed lines hold; and for each product group and all
  products (1,377 rows) the euros of all codes, of the codes listed at 6 digits whole (`upper_eur`) and of the printed
  lines alone (`listed_eur`). The mart `partner_measures_on_us` sets each code's share on its US export dollars, and
  `tests/test_eu_listed_lines.py` holds the two together within a cent.
- `data/census/exports_sb8.csv` and `exports_hs6.csv` (`python scripts/refresh.py census_exports_sb8`, and the Airflow
  task of the same name): US exports in 2025 to each EU member (`partner`, `year`, `sb8`, `hs6`, `value_usd`; the
  totals file without `sb8`), from Census's December 2025 export file, whose year to date is the whole year. Each line
  of `EXP_DETL.TXT` to a member's Schedule C code (Germany 4280) is summed over domestic exports and re-exports and
  over customs districts, then to 8 digits (60,974 lines) and to 6 digits (50,346 codes); in all $412.55 billion, of
  which $346.58 billion domestic and $65.97 billion foreign. Values are FOB at the US port. A dbt test holds the lines
  of each member and code to the code's total to the dollar.
- `warehouse/seeds/schedule_b_cn_lines.csv` (written by the same step from `tariffatlas/schedule_b.py`): for each of
  the 89 codes a notice lists only in part, each Schedule B 8-digit line with US exports to the EU and the CN lines it
  holds (557 rows), with both descriptions and one of four rules: `national digits agree`, `same goods, other digits`,
  `spans CN lines` and `Schedule B does not split the code`, the last three with a reason in words. The lines whose
  digits differ were matched by hand from the two descriptions. CN lines tied to a place of production (EU wines,
  Scotch whisky, Calvados) are left out of a US line's set, since US goods cannot be those; what the US re-exports of
  them is stated in the reason (for 2208.30, $50,979,550 of the line's $409,057,385). A dbt test holds every
  exported line of those codes to a row of the seed.

The notices of the UK, India and Japan list no products, so the mart has no rows for them, and the app says why.
The other five notices of the period are kept in `notices.jsonl` but not used: G/L/1565 (India's consultations with
the EU), G/L/1583 (the UK on Türkiye), G/L/1586 and G/L/1624 (the UK on Canada) and G/L/1623 (Brazil on the EU).

## Bound rates by tariff line

`python scripts/refresh.py bound_lines` (and the Airflow tasks `bound_schedule`, `bound_merge` and `bound_lines`) reads
each Schedule of `tariffatlas/bound_refresh.py` from the WTO's Consolidated Tariff Schedules pages on ttd.wto.org. The WTO's bulk
download of the same data asks for an e-mail address and a captcha, so it is not used; the pages need no account.
They load their table through Livewire, so `tariffatlas/sources/cts.py` reads the page, then asks
`/en/livewire/update` for each page of 25 lines in turn, about one call a second, and keeps every answer in
`.cache/cts` (6,168 pages for the twelve Schedules). A tariff line is a row with line details; subheadings ("----- Other:") are skipped. The
line number is the code plus the suffix column (Japan prints 2710.11 and suffix 04 for 27101104).

Each Schedule is fetched on its own (`bound_refresh.fetch_schedule`): its lines and the HS edition its page names are
staged in `.cache/bound_schedules` (`<code>.csv`, `<code>.edition.json`), a failure leaves `<code>.failed.txt` with
its reason, and a Schedule already staged is not asked for again. `bound_refresh.merge` then writes
`bound_lines.csv`, `bound_editions.csv` and `bound_places.csv` only when every Schedule asked for is staged;
otherwise it writes `data/wto/bound_gaps.csv` (`schedule`, `member`, `reason`, one row per Schedule missing, as
`data/comtrade/gaps.csv` for Comtrade) and keeps the three files as they were, so the averages never mix Schedules of
two refreshes. The file is empty (a header) after the refresh of 20 December 2026. To read the Schedules afresh,
delete `.cache/bound_schedules` and `.cache/cts`. The United Kingdom's own Schedule is not read: both its CTS pages
answer "No results found" (19 December 2026), and the country page and the map say so.

- `data/wto/bound_lines.csv`: one row per line (`schedule`, `part`, `line`, `hs6`, `description`, `bound_text` as
  printed, `kind`, `bound_rate`). "Free" reads as 0 and "12,5%" as 12.5; "Unbound", "U" or nothing as unbound; any
  other text (a duty per unit, a compound or mixed duty) as non ad valorem, with no rate.

  | Schedule | Lines | Ad valorem | Per unit or compound | Unbound | 6-digit codes |
  |---|---|---|---|---|---|
  | BRA | 10,688 | 10,688 | 0 | 0 | 5,051 |
  | CAN | 9,370 | 8,864 | 479 | 27 | 5,237 |
  | CHN | 7,351 | 7,351 | 0 | 0 | 5,224 |
  | EUN | 10,324 | 9,261 | 1,063 | 0 | 5,224 |
  | IND | 5,368 | 3,662 | 323 | 1,383 | 5,051 |
  | JPN | 7,678 | 7,146 | 471 | 61 | 5,224 |
  | KOR | 12,343 | 11,112 | 118 | 1,113 | 5,205 |
  | MEX | 6,251 | 6,174 | 77 | 0 | 5,051 |
  | CHE | 8,476 | 1,432 | 6,963 | 81 | 5,052 |
  | AUS | 6,119 | 5,848 | 55 | 216 | 5,204 |
  | VNM | 8,199 | 8,179 | 20 | 0 | 5,388 |
  | TWN | 9,145 | 8,971 | 174 | 0 | 5,387 |

  Switzerland's Schedule (LIX, authentic in French) binds most lines in francs per 100 kg gross ("320.00 Fr./100 kg
  brut" for semi-manufactured gold); its 1,432 ad valorem lines are all "0%". A zero duty per unit ("0.00 Fr./100 kg
  brut", 328 Swiss lines, 15 of the EU's and 15 of Canada's) is read as per unit like any other, so it is not
  averaged. Schedule LIX binds Liechtenstein as well, which is not placed: WITS gives it no applied rates and its US
  exports are not stored.

- `data/wto/bound_places.csv`: the 38 places on the map each Schedule binds (EUN to the 27 EU members).
- `data/wto/us_exports_bound_hs6.csv`: US exports in 2025 by 6-digit code to the eleven places not already in
  `us_exports_hs6.csv` (`partner`, `year`, `hs6`, `value_usd`), asked like the EU's: Canada $305.1 billion, Mexico
  $320.3 billion, China $88.5 billion, Japan $75.0 billion, Switzerland $68.7 billion, Korea $63.8 billion, Taiwan
  $50.4 billion, Brazil $42.5 billion, India $42.3 billion, Australia $30.2 billion, Viet Nam $15.0 billion.
  Comtrade has Taiwan as partner 490, "Other Asia, nes", as for US imports.
- `data/wto/bound_editions.csv`: the HS edition of each Schedule (`schedule`, `hs_edition`, `quote`, `url`): HS2002
  for EUN, JPN and CHN, HS2007 for IND, MEX, BRA and CHE, HS2012 for CAN, KOR and AUS, HS2017 for VNM and TWN.
- `data/wto/bound_gaps.csv`: the Schedules that did not come in at the last merge, with the reason (none now).
- `data/wto/bound_groups.csv`, written by the PySpark job `bound_rates` from the files above and the correlation
  seed: per place and WITS product group (and All Products; 646 rows) the lines of each kind, the simple bound
  average, the US exports, the dollars put on a line of the Schedule (each code's shared evenly among its lines), split
  into those under a code it prints (`direct_usd`) and those reached through the correlation (`correlated_usd`, of
  which `merged_usd` under a code merged from codes bound differently), the dollars on no line (`unmatched_usd`),
  those on ad valorem, unbound and per-unit lines, the trade-weighted bound average and the same over direct matches
  only (`bound_weighted_direct`).
- `data/history/bound_rates_by_group.csv`: the dbt mart `bound_rates_by_group`, the same columns with WITS's MFN
  averages (2023), the gaps, the binding flag and the overhangs, kept by the date of its inputs (`as_of`, the latest
  of the `bound_lines`, `us_exports`, `wits` and `hs_correlation` retrieval dates), with the three shares
  `direct_share`, `correlated_share` and `unmatched_share`. The rows dated before the correlation have it filled as
  all direct.

### Equivalents of the duties per 100 kg (Switzerland)

`python scripts/refresh.py bound_unit_aves` (and the Airflow task `bound_unit_aves`, after `bound_merge`) turns
Switzerland's bound duties of the form "N.NN Fr./100 kg brut" into ad valorem equivalents by the method of the WTO's
draft guidelines TN/MA/20 (16 January 2007; paragraphs 6, 12, 13(b), 18 and 19). Nothing is downloaded that the
dollars did not already ask for: the weights come from the same Comtrade answers in `.cache/comtrade`, and the rate is
one IMF call. The duties per piece, per litre and per unit of application are not converted.

- `data/wto/us_exports_bound_weights.csv`: `partner`, `year`, `hs6`, `value_usd`, `net_wgt_kg` (blank when Comtrade
  has none) and `net_wgt_estimated` (Comtrade's own flag).
- `data/wto/bound_exchange_rates.csv`: `place`, `currency`, `year`, `national_per_usd` (CHE, CHF, 2025,
  0.8313558333333335).
- `data/wto/bound_unit_aves.csv`, written by the PySpark job `bound_unit_aves`: one row per Swiss line bound per
  100 kg under a code the US exported in 2025 (3,302 rows; 247 reached through the HS correlation), with the duty, the
  rate, the dollars and kilos used, the `basis` of the unit value (`reported` 637, `heading` 642, `estimated` 1,768,
  blank with the `reason` "no weight" 255), the unit value per 100 kg and the `ave` in percent. The dbt model
  `int_bound_unit_aves` computes the same rows, and the mart `bound_rates_by_group` adds `ave_usd`,
  `ave_reported_usd`, `ave_heading_usd`, `ave_estimated_usd`, `ave_share`, `ave_fallback_share`,
  `bound_weighted_ave`, `bound_weighted_ave_reported`, `gap_weighted_ave` and `overhang_weighted_ave` (blank for the
  other places and for the rows dated before 21 December 2026).

Limits: the duty is on the gross weight, Comtrade's on the net (AVE too low for packed goods); the values are FOB,
not the CIF of paragraph 18 (AVE too high); they are US export prices only; the guidelines are written for
non-agricultural goods and are used here for the agricultural lines too (2207.1000 among them); a code's dollars are
split evenly over its lines, in and out of a tariff quota alike.

### HS editions and the correlation tables

The Schedules are kept in older editions of the HS than the 2025 trade (HS2022), so some traded codes are not
printed: matched code for code, Japan's 20.90% of US goods, China's 34.13%, the EU's 21.93%, Brazil's 14.85%,
Mexico's 11.28%, Canada's 7.93%, Korea's 6.10% and India's 5.26% fell on no line (and of the four added later,
Australia's 12.54%, Switzerland's 6.81%, Viet Nam's 4.66% and Taiwan's 4.23%). `python scripts/refresh.py
hs_correlation` fetches the WCO's four Table II PDFs from wcoomd.org (the WTO's docs.wto.org, which links the same
tables, was down for maintenance) and keeps each page's layout text in `data/hs/wco_table_ii.jsonl` (100 pages, with
the table, the page and the URL), and the codes of each edition in `data/hs/hs6_codes.csv`.
`tariffatlas/sources/hs_correlation.py` reads the pages into `warehouse/seeds/hs_correlations.csv`, one row per pair of
old and new 6-digit codes (3,244: 1,193 from HS2002, 617 from HS2007, 661 from HS2012, 773 from HS2017), with
`partial` (the old code was printed "ex"), the `relation` within the table (1:1, 1:n, n:1, n:n), the codes as printed,
the page, the file and a `note`. The tables print two codes wrongly ("28933.34" for 2933.34; "0712,34" and
"ex8704,51" with commas); the note says so. Rows the tables give in words ("Applicable subheadings, in particular
...") are not made pairs: 16 in the 2017-2022 table and 5 in the 2012-2017 one. A dbt test checks that both codes of
every row are printed on its page (the old one on it or an earlier page of the same table), and every walk ends on a
live HS2022 code except for five codes the tables give no successor by number (3002.19, 8541.50, 4823.12, 4823.19,
2916.36). After the walk, at most 0.11% of any of the first eight Schedules' US goods are on no line; Taiwan's
1.48% ($744.5 million) is the most of the twelve, nearly all of it 8541.59 ($739.3 million, other semiconductor
devices), which HS2017's 8541.50 went to by one of the rows in words. Canada's lines in
chapters 98 and 99 (special classifications) are in no WITS group and are left out of the groups.

## Typed by hand

- `data/programs.json` gives each tariff action (a group of chapter 99 headings) a status: in force, ended or
  lapsed. Each status carries a quote, and a test checks that the quote appears word for word in a
  stored Federal Register document.
- `data/events.json` lists the 27 signed tariff actions used as event dates, each with a direction (raise or
  lower), and the actions left out with the reason (for example, a day that paused some duties and raised others).
  These choices, and the mapping from product groups to industries, are the author's. Five actions also carry
  `announced`: the first dated public announcement a stored document gives (the UK deal on 2025-05-08, the Japan
  framework on 2025-07-22 and the China meeting on 2025-10-30, each quoted from the action's own text; USTR's notices
  proposing the Brazil and 60-economy section 301 tariffs, 2026-11158 and 2026-11296, dated by their publication on
  2026-06-04 and 2026-06-05). The pre-event window ends the day before that date instead of the signing date.

## Dated history

`data/history/` is not downloaded: it is written from the stored files above by the dbt project in `warehouse/`
(dbt-duckdb, run on this computer by `scripts/refresh.py`; no account). It keeps every state each record has had,
one row per period, so a refresh no longer loses the day before.

| File | One row per | Checked columns (a change starts a new period) | Dated by |
|---|---|---|---|
| `data/history/headings.csv` | chapter 99 heading and period | rate text, rate kind, points, countries named, status | the later of the `hts` and `fedreg` retrieval dates |
| `data/history/ordinary_lines.csv` | line of chapters 1 to 97 that prints a rate, and period | general, special and column 2 rate text | the `chapters` retrieval date |
| `data/history/wits_rates.csv` | WITS reporter, partner and product group, and period; the bound rates sit on the rows whose partner is WLD, and the groups "Manufactured products" and "Primary products" have rows with only bound columns | year, the four averages, the two duty-free shares, and the bound year, bound average, share of lines bound and MFN average of the bound year | the later of the `wits` and `wits_bound` retrieval dates |
| `data/history/scenario_list_coverage.csv` | date, product-list heading, partner and WITS product group (the dbt mart, not a snapshot: each build adds its date and replaces the rows of the same date) | partner's US imports by code, the dollars and share on the heading's list, codes named, the heading's rate and status; for a list given by a condition, its paired heading (`int_condition_pairs`) and the listed dollars that heading names (`paired_usd`, at `paired_points`, or `paired_points_lower` where two paired headings name a code) and does not (`unpaired_usd`); for a list with a partner's tariff-rate quota, the quota heading, its rate, the share of the year's vehicles within it (`quota_fill`, 100,000 / 111,723 for the UK's cars), the dollars of its subheadings (`quota_usd`) and those within it (`within_quota_usd`) | `as_of`, the later of the `lists` and `comtrade` retrieval dates |
| `data/history/usmca_claimed_share.csv` | date, months, partner (Canada, Mexico), scope (`all`; `note52`, the trade off the unconditional lists of US note 52; or a list heading for the trade off that list; every scope but `all` also off the passenger-vehicle and wood lists, read by 10-digit line in chapters 44, 87 and 94 from `data/census/usmca_monthly_hts10/`) and WITS product group (the dbt mart, kept like the one above; 414 rows: 32 whole groups, 30 off note 52's lists, 352 off the eight section 232 lists read on 2026-12-11) | US imports for consumption over every month held (April 2025 to October 2026), dollars entered free under USMCA, claimed but dutiable, free under rate provision 18 or 19, dutiable, the claimed share and the 18-or-19 share, codes | `as_of`, the later of the `census` and `lists` retrieval dates |
| `data/history/usmca_claimed_share_recent.csv` | date, window (`all months`; `latest 12 months`; `weighted`, each month 0.5 ^ (months before the latest / 6)), the rule in words, the months it spans and takes in, partner, scope (those of `usmca_claimed_share` and `A+B`, the trade off both lists of each of the 78 pairs of live lists) and WITS product group (the dbt mart `usmca_claimed_share_recent`, kept like the one above; 9,054 rows) | the same dollars and shares as weighted sums over the window (plain dollars for the first two windows), and for the scopes `all` and `note52` the lowest, highest and latest monthly claimed share | `as_of`, the later of the `census` and `lists` retrieval dates |
| `data/history/partner_measures_on_us.csv` | date, partner (each EU member), WTO notice, member, circulated, status, the year of the US exports (2025), WITS product group or `All Products` (the dbt mart `partner_measures_on_us`; 1,374 rows) | US exports to the partner in the group, the dollars under a code the notice lists, the covered share, the codes listed, the notice's rate, the extra duty in dollars and in points over the group's exports, and the trade-weighted rate on the listed goods (the last three blank for G/L/1574, which names no rate) | `as_of`, the later of the `wto_notifications` and `us_exports` retrieval dates |
| `data/history/vehicles_wood_off_lists.csv` | date, partner, the year of its trade by code (2023) and of the Census lines (2025), WITS product group holding chapter 44, 87 or 94 (Wood, Transportation, Miscellaneous) (the dbt mart `vehicles_wood_off_lists`; 558 rows) | the group's trade by code, the dollars Census's lines can split and those they cannot, the dollars on the passenger-vehicle list and on the wood lists (each 6-digit code's trade times the share of its 10-digit lines on the list), the dollars and share off both, and the same split in Census's dollars | `as_of`, the latest of the `lists`, `comtrade` and `census_hts10` retrieval dates |
| `data/history/list_pair_overlap.csv` | date, pair of live product-list headings (A before B), partner and WITS product group, where either list names some trade (the dbt mart, kept like the one above) | partner's US imports by code, the dollars on each list, on A only, on B only, on both and on either, the three shares, codes on both, and what a good on both pays (`on_both`: both add, A only, B only or not settled, with its points and the reason from the headings' texts and the notes' "shall not be subject to" lists); for a pair with a list given by a condition, that heading, its paired heading, the dollars the paired heading names on the stated list only and on both, at its points, and its rule with the other list (`paired_on_both`); for a pair with a quota list, the quota and the dollars within it on that list only and on both | `as_of`, as above |
| `data/history/list_set_overlap.csv` | date, set of two to five live product-list headings that all name some unit in common (`list_set`, in number order), partner every list reaches, WITS product group and exclusive part (`mask`, the sum of the bits of the part's lists: the lowest heading 1, then 2, 4, 8, 16) (the dbt mart, kept like the one above) | partner's US imports by code, the dollars on any list of the set, the dollars and share in the part, codes in it, and what a good in it pays (`on_part`, the headings charged, a mutually exclusive pair, a cap, and the points where they do not depend on the column 1 rate); on a part with a list given by a condition, the dollars its paired heading names, at its points, and its rule on the part (`paired_on_part`); on a part with a quota list, the dollars within the quota | `as_of`, as above |
| `data/history/list_set_rates.csv` | date, set, partner, part and list of the part (the dbt mart, kept like the one above) | the rate the partner pays on the list (heading, kind, points) and whether it is charged in the part and one of a mutually exclusive pair | `as_of`, as above |
| `data/list_sets/units.csv`, `pair_rules.csv`, `partner_rates.csv` | written by each dbt build for the Spark job `list_sets`: list heading and unit (with its 6-digit code and weight, `int_list_units`), pair of live list headings (`int_list_pair_rules`), list heading and partner (`stg_partner_list_rates`) | the split, what a good on both lists of a pair pays, and a partner's own heading on a list | the dbt build's, from the dates above |
| `data/list_sets/parts.csv` | set, partner, WITS product group and exclusive part, written by the Spark job `tariffatlas/spark/list_sets.py` | the columns of `list_set_overlap` without the date; the tests hold the two within a cent on every part | the Spark run's, from the files above |

`valid_from` is the first refresh date of a period and `valid_to` the refresh date that ended it (blank while it
holds). A heading's status, program and documents come from `data/programs.json` as the app reads it; dbt's copy of
the status rules gives every one of the 637 stored headings the same status as the app, and a test checks it.
The history starts with the stored data: headings and WITS on 2026-12-01, ordinary lines on 2026-12-09. The
duty-free shares and bound columns were added on 2026-12-10: the periods of 2026-12-01 have them blank (not
recorded then), and every WITS row has a new period from 2026-12-10, with the same averages and the new columns. A second
run on the same refresh date replaces that date's record; a refresh date older than the history is refused.
`data/programs.json` has no date of its own, so a status changed by hand there is dated by the next refresh.

## Product lists (US notes 16, 20, 31, 33 and 37 to 40)

A product-list heading names its goods only through its note. `tariffatlas/sources/list_notes.py` cuts each list
out of the chapter 99 PDF's text and `scripts/refresh.py notes` stores the excerpt (`data/hts/notes_lists.txt`,
144 KB), one row per list (`data/hts/lists.csv`) and one row per code (`data/hts/list_codes.csv`). The lists read
in this round, each with the heading's own words, its note and the Federal Register document that keeps its action
in force (`data/programs.json`):

| Heading | Rate the heading prints | Heading text (start) | Note | Codes | Federal Register |
|---|---|---|---|---|---|
| 9903.76.01 | + 10% | "Softwood timber and lumber products provided for in subdivision (b) of U.S. note 37" | 37(b) | 15 | 2025-19482, 90 FR 48127, 6 October 2025, "Adjusting Imports of Timber, Lumber, and Their Derivative Products Into the United States" |
| 9903.76.02 | + 25% | "Upholstered wooden furniture products provided for in subdivision (d) of U.S. note 37" | 37(d) | 4 | the same |
| 9903.76.03 | + 25% | "Completed kitchen cabinets and vanities and parts of kitchen cabinets and vanities provided for in subdivision (f) of U.S. note 37" | 37(f) | 3 | the same |
| 9903.74.01 | + 25% | "Medium- and heavy-duty vehicles as provided for in subdivision (b) of U.S. note 38" | 38(b) | 25 | 2025-19639, 90 FR 48451, 22 October 2025, "Adjusting Imports of Medium- and Heavy-Duty Vehicles, Medium- and Heavy-Duty Vehicle Parts, and Buses Into the United States" |
| 9903.74.02 | + 10% | "Buses and other vehicles classified in HTSUS heading 8702 as provided for in subdivision (c) of U.S. note 38" | 38(c) | 10 | the same |
| 9903.74.08 | + 25% | "Medium- and heavy-duty vehicle parts, as provided for in subdivision (i) of U.S. note 38" | 38(i) | 182 | the same |
| 9903.79.01 | + 25% | "Semiconductor articles as provided for in subdivisions (a) and (b) of U.S. note 39" | 39(b) | 3 | 2026-01052, 91 FR 2443, 20 January 2026, "Adjusting Imports of Semiconductors, Semiconductor Manufacturing Equipment, and Their Derivative Products Into the United States" |
| 9903.04.60 | 100% in all (a total, not an addition) | "Except as provided in heading 9903.04.61, patented pharmaceutical articles as provided for in subdivisions (c) and (d) of U.S. note 40" | 40(c) | 149 | 2026-06956, 91 FR 18183, 9 April 2026, "Adjusting Imports of Pharmaceuticals and Pharmaceutical Ingredients Into the United States" |
| 9903.91.01, .02, .03, .05, .06, .07, .08, .11 | + 25%, + 50%, + 100%, + 50%, + 25%, + 50%, + 100%, + 25% | "... articles the product of China, as provided for in subdivision (b) [to (j)] of U.S. note 31" | 31(b), (c), (d), (f)(i), (g), (h), (i), (j) | 348, 2, 10, 18, 5, 5, 1, 3 | 2026-20510, 91 FR 64212, 7 October 2026, "Continuation of Actions: China's Acts, Policies, and Practices Related to Technology Transfer, Intellectual Property, and Innovation" |
| 9903.91.04 | + 25% | "... on or after January 1, 2025, and before January 1, 2026, articles the product of China, as provided for in subdivision (e) of U.S. note 31" | 31(e) | 1 | the same; ended on the heading's own closing date, so in no scenario |

- How the counts were checked: by the PDF's own numbering where it has one (note 31(b): "numbered in the
  implementing notice as numbers (5) through (352)", so 348; 31(f)(i): (1) to (19) with (3) "Deleted", so 18) and
  otherwise by the printed rows (note 38(i): 45 rows of four and two codes alone, 182). `tests/test_list_notes.py`
  holds each count on the stored excerpt.
- Lists printed in words: 31(e), (h) and (i) name their codes inside a sentence ("described in statistical
  reporting number 6307.90.9870"); the reader takes every code of the sentence except the chapter 99 heading.
- Conditions, quoted into the `condition` column, not applied: 39(b) (a logic chip within two bands of total
  processing performance and DRAM bandwidth), 40(c) with 40(d) (patented medicines only; generics go to 9903.04.67
  at no extra duty), 37(g) (cabinets that are not wooden go to 9903.76.04), 38(e) and 38(l) (goods of the listed codes
  that are not medium- or heavy-duty vehicles or their parts), and 33(c) for the older vehicle list.
- Drones, note 43(c): (1) to (3) under 9903.08.21 (100 points), with the kind of drone of each code in `title`, and
  (4) under 9903.08.22 (25 points); (3) and (4) print the same six codes of 8806, told apart by thermal imaging. Note
  43(a) makes the headings 9903.08.21 to .26 "mutually exclusive" (`exclusive_with`). Note 43(d) applies 9903.08.23
  (the UK, + 10%) and 9903.08.24 (the EU, Japan, Korea, Switzerland, Liechtenstein and Taiwan, 15% with the column 1
  rate) "to articles provided for in subdivision (c) of this note" when their critical components and technology are
  certified to come from those countries or the US: it prints no code, so each takes the 16 distinct codes of
  (c)(1) to (4) (`SAME_CODES` in the reader), and the certification is its `statement`. Their headings name "EU"
  among their countries, which the list marts read as each of the 27 members (macro `reaches`).
- Lists given by a condition instead of codes (`statement`, the note's first sentence, which the user must state
  before a scenario takes the list): 9903.08.23 and .24 (above), 9903.74.09 (note 38(j): parts certified for US truck production or repair;
  every chapter but those of "chapters 72, 73 or 76", one row of two digits per chapter, without the codes of notes
  38(i) and 33(g), the `excludes` column), 9903.91.12 (31(k)(i): intermodal chassis under 8716.39.0090, 8716.90.30
  and 8716.90.50, from 10 January 2027; its rate, printed per subheading, is not read as one number) and 9903.91.14
  (31(l)(i): ship-to-shore gantry cranes of 8426.19.00, also of other countries with Chinese parts or owners, from
  10 January 2027).
- The heading a good of such a list falls to when it does not meet the condition: `warehouse/seeds/condition_pairs.csv`,
  one row per conditional heading, with the words of the stored note or heading it rests on (a dbt test finds each
  quote in the stored text): 9903.08.23 and .24 to 9903.08.21 or .22 (note 43(a), "mutually exclusive"), 9903.74.09
  to 9903.74.08 (note 38(j)(ii) keeps 38(i)'s codes off 9903.74.09's list, so no uncertified truck part is on
  9903.74.08's), 9903.91.12 to 9903.91.13 (that heading's "except as provided in heading 9903.91.12") and 9903.91.14
  to 9903.91.15 (note 31(l)(i)).
- Tariff-rate quota, note 33(i): heading 9903.94.31 charges 7.5% on top in place of 9903.94.01's 25% on the UK's
  passenger vehicles of 12 subheadings (8703.22.01 to 8703.90.01), up to 100,000 vehicles a year from 1 January 2026
  (65,205 for 2025) and 25,000 a quarter; "Articles entered in excess of this quantity are subject to all applicable
  tariffs" (heading 9903.94.32 and the list's 25%). Stored in `data/hts/quotas.csv` by `list_notes.quotas`.
- Stacking: the paragraphs of notes 33(a), 33(f), 38(a), 38(h) and 39(a) that end "shall not be subject to:" are
  stored too, and the headings they name (ranges such as "9903.82.04–9903.82.26" written out) are the
  `not_subject_to` column. The mart `list_pair_overlap` reads them beside the headings' "Except ..." clauses.
- Stacking rules a proclamation sets beyond the schedule's text: `warehouse/seeds/stacking_rules.csv`, one row per
  pair of headings, typed in from the stored Federal Register text (`data/federal_register/documents.jsonl`), with
  the document number, the clause and the sentence quoted word for word (a dbt test finds each quote in its
  document). Eight rows: Proclamation 10984 (document 2025-19639), clause (12), for truck parts against car parts
  (one of the two duties), and clause (9) for passenger vehicles against trucks (one of the two); Proclamation 11055
  (document 2026-16979), clause (3), for the drone headings against section 301 lists 1 and 3 and the car parts list,
  and for the UK's certified drones against the car parts list (both add), and clauses (3) and (4) for the EU's
  certified drones against the car parts list (`cap, then add`: the cap of 15% with the column 1 rate first, the
  addition after it; a dbt test checks that the cap's heading is a total and the other an addition). The app reads
  the same seed for the cap a shipment's worksheet applies (the app's Docker image copies it). A rule may quote an
  annex by naming it at the start of its clause ("Annex I, paragraph 2"); the dbt test then looks for the quote in
  that annex alone (`stg_document_parts`).
- Partners' own headings for the same goods (wood of the UK, Japan, the EU, Korea and Taiwan, 9903.76.20 to .24;
  patented medicines of Japan, the EU, Korea, Switzerland and Liechtenstein, 9903.04.62) are not separate lists:
  their codes are the same notes' (d), (f) and (c); type their rate in on the country page.

## Tableau extract

`data/tableau/` is not downloaded either: the history step of `scripts/refresh.py` writes it from the dbt models of
`warehouse/models/marts/tableau/` with the Tableau Hyper API (`scripts/tableau_extract.py`; free, no account).

| File | What it holds |
|---|---|
| `data/tableau/tariff_history.hyper` | Tableau extract, schema `Extract`, seven tables. `rates` (fact): one row per refresh date, reporter, partner and WITS product group, with the WITS averages, duty-free shares, bound year, bound average, MFN average of the bound year, share of lines bound, binding flag and overhang of the `data/history/wits_rates.csv` period that held that day (35,349 rows). `countries`: each code the fact uses, with its name from `data/countries.csv` and WLD as World (220). `product_groups`: each group with its kind and HS chapters (23). `refreshes`: each date the history starts or ends a period, with the headings and ordinary lines in the schedule, added and ended (3). `list_coverage` (second fact): the dbt mart `scenario_list_coverage` of the build, one row per list heading, partner and group of the newest coverage date (42,254). `usmca_claims` (third fact): US imports from Canada and Mexico by month (first of the month), partner, scope (`all`, or `note52` for the trade off note 52's unconditional lists) and WITS product group, with the dollars entered free under USMCA and their share, from the 19 stored Census months (1,178). `partner_measures` (seventh fact): the mart `partner_measures_on_us` of the build, per partner, WTO notice and group (1,374). `wto_notices`: one row per notice against US goods, with its member, date, status and status sentence, rate, form sentence and whether it lists products (18). `lists`: one row per product-list heading, with its note, legal basis, program, status, rate kind and points, countries named, number of codes, condition and the headings its goods are not subject to (29). `bound_groups` (ninth fact): the mart `bound_rates_by_group` of the build, per place whose WTO Schedule was read line by line and group, with `bound_rated_usd` (trade-weighted bound rate times its dollars) and `mfn_rated_kusd` and `mfn_weight_kusd` (WITS's MFN rate on US goods times the imports it rests on, and those imports), so a set of rows divides sums (646) |
| `data/tableau/tariff_history.twb` | Tableau workbook written by hand, reading the extract beside it: overhang by country and group, applied against bound over time, headings added or ended per refresh, (from a second data source) the share of each partner's imports on each product list in force, and (from a third) Canada's and Mexico's USMCA claimed share by month, summed claimed dollars over summed imports, and (from a seventh) the share of US goods each WTO notice lists and the points it would add, by country and group, one notice a page, and (from a ninth) the trade-weighted room under the bindings on US goods by country and group. Never opened in Tableau Desktop |

The refresh dates are those of the history (2026-12-01, 2026-12-09 and 2026-12-10 today). Bound rates were first
stored on 2026-12-10, so earlier dates have no bound rate and no overhang. No heading has been added or ended since
the first record, so the third sheet shows zeros until a refresh brings one.

## Power BI files

`data/powerbi/` is not downloaded either: `scripts/warehouse.py` (and the history step of `scripts/refresh.py`)
writes it on every build from the dbt models the Power BI project in `powerbi/` reads, each file sorted by its key
so that a rebuild gives the same bytes. `tableau_rates.csv`, `tableau_countries.csv`, `tableau_product_groups.csv`
and `tableau_refreshes.csv` hold four tables of the Tableau extract above, row for row, and `tableau_lists.csv` its
list dimension (48 rows, with each conditional list's paired heading and the words it rests on, and the quota heading
of a list with one); `tableau_usmca_claims.csv` the monthly USMCA claims fact (1,178 rows: month, partner,
scope `all` or `note52`, product group, imports, claimed dollars and share); `powerbi_dates.csv`
has one row per day from the first month of claims (2025-04-01) to the last refresh date, with whether a refresh fell
on it and whether it starts a month of claims; `tableau_wto_notices.csv` the notice dimension (18 rows, keyed on
symbol); `tableau_quota_fill.csv` the UK's car quota filled month by month for 2026 (12 rows, keyed on quota heading and
month: each month's mark, `actual` for 2026's own count or `stand-in` for 2025's, the year counted, the date the
actual figures run to, cars, dollars, the year's limit, the quarter's room and cars within, and each month's cars and
dollars within and beyond). The
model reads the two list marts, `usmca_claimed_share_recent` and `partner_measures_on_us` from
`data/history/` above.

## Synthetic

Two sets of made-up data exist, and every page that shows them says so. Neither has a public replacement: no source
publishes single importers' entries, and the benchmark needs returns with a known, planted effect.

- `data/synthetic/shipments.csv`, the sample of 60 shipments on the "Many shipments" page, made by
  `scripts/make_synthetic_shipments.py`. No real importer's entries are in it.
- The returns that test the event study in `benchmarks/run.py`, made by `scripts/make_synthetic_returns.py` at run
  time and not stored.

## Known gaps

- WITS: 49 of 235 countries and territories have no table of rates charged on all partners; each gap and its reason
  is in `data/wits/gaps.csv` and on the "Sources and gaps" page.
- Bound rates: 75 of 235 places have no bound average in the World Bank's series (not WTO members, or no schedule
  in the WTO's databases; Taiwan is a member but is left out of the series). Groups of all, manufactured and primary
  products only, simple averages only.
- Bound rates by tariff line: twelve Schedules read (38 places); the others are not read yet, and the United
  Kingdom's has no rows in the CTS. Lines bound per unit have no rate and are left out of the averages (so
  Switzerland, 36% of whose US goods are on such lines, gets no overhang), and the Schedules' older HS editions leave
  4% to 34% of a place's US goods under codes they do not print, of which the correlation leaves at most 1.48%
  (Taiwan) on no line (see above). WITS has no applied rates for Taiwan, so its bound averages have no overhang.
- HTS chapters 1 to 97: 229 of 11,414 general rates are not computed (see above); their lines are still found.
- HTS: the rate text of 65 of 637 chapter 99 headings could not be read into a number; they are listed, not used.
- Federal Register: the annexes of 38 presidential documents are printed only as page images (one image a page, at
  the Federal Register too); their position and page count are stored, their words are not, so they cannot be quoted
  or searched.
- Census: USMCA claims are stored for Canada and Mexico only, April 2025 to October 2026; claims Customs later
  denied are still counted.
- AD/CVD orders: 307 of 1,214 open cases cannot be found by code (see above and `data/adcvd/gaps.csv`).
- AD/CVD deposit rates: 18 of the 907 orders have no rate read (see below and `data/adcvd/rate_gaps.csv`).
