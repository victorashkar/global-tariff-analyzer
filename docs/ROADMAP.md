# Roadmap

What a trade-compliance analyst or customs broker would still need, most useful first. Each item should arrive with
its tests and its part of HOW_IT_WORKS.md.

## 1. Data the results wait for
- The product lists of the 38 proclamations whose annexes are printed only as page images (read from the PDF's
  images, then matched to the US notes the lists now come from).
- Bound rates by line for the Schedules not read yet (the other WTO members on the map; the UK once its Schedule has
  rows in the CTS): one line each in `tariffatlas/bound_refresh.SCHEDULES`, read as one more mapped Airflow task.
  Taiwan needs an applied rate from outside WITS before it can have an overhang. Switzerland's equivalents per 100 kg
  would be closer with Swiss import unit values on a gross-weight, CIF basis (Swiss customs statistics) in place of US
  export prices, and its duties per piece, litre and unit of application are still not converted.
- Partner measures against the US, what is left: the measures as enacted, not only as notified: the EU's
  implementing regulations and the UK's, India's and Japan's own lists once they publish them, with the date each
  applies from.

## 2. Shipments
- The rates of the 18 orders still not read (`data/adcvd/rate_gaps.csv`): the 9 whose notices predate the Federal
  Register's online text and the 6 whose only stored notices are yearly lists of old orders need the printed
  Federal Register or ITA's own rate list; pressure
  pipe from China (countervailing) needs its 2009 final determination, which the case search does not return. The
  scopes of orders whose notices predate the Federal Register's online text.
- Drawback conditions the stored text does not hold: the annexes (13)(a) of 2026-06960 points to (page images), and polysilicon's paragraph (8) of 2026-16400, whose headings are not in
  the stored schedule yet.
- USMCA rules of origin, what is left: the 178 ways to qualify kept as text, whether a supplier's own non-originating
  materials make the good's change of classification (Article 4.11.3 is applied to value content only), the chapter notes of chapters 61 to 63 (sewing
  thread, pocket bags, fabrics that must be formed in the region), Canada's and Mexico's lines for the three items
  Section C leaves out (only the US text prints lines for them), and of the automotive Appendix the change of heading
  of its Article 2, the parts of Tables B to G, heavy trucks and the averaging periods.
- KORUS and CAFTA-DR rules of origin, what is left: the 112 and 129 ways kept as text and the 8 of KORUS Annex 4-A
  (10-digit tariff items, "from: (a) ... or (b)"), the visible lining rules of chapters 61 and 62 and the Annex 4-A
  rules of 42.02, 70.19 and 94.04; the triacetate filament yarn rule change requested under KORUS Article 4.2.3
  (pending on ITA's page), once proclaimed; a bought-in fabric traced to its yarns (the supplier block takes yarns only), a fiber traced to
  its own rule in turn, and supplier blocks for the goods of a set; the chapter and section notes of both annexes;
  and of cumulation, whether CAFTA-DR Appendix 4.1-B is in force for Mexican or Canadian materials (its footnote 1)
  and the square meter limits of its paragraphs 2 and 3, which no stored record holds.

## 3. Models
- More than one partner in the tariff game. In this model one more round of answers changes nothing, since each
  country's best tariff does not depend on the other's; a model where it does needs general equilibrium.
- The UK's car quota: the order of entry within a month (entries by date, which Census does not publish), now valued
  at the month's average; and the November and December 2026 files when Census publishes them, which replace 2025's
  stand-ins on the next refresh.
- Census 2025 lines by 10 digits for the trade by code of 2023, once Comtrade has 2025.
- The USMCA claims of the months before November 2025 by line outside the 13 claim chapters (the files of every
  chapter keep the latest 12 months only), for the windows of every month and weighted.

## 4. Event study
- Forward placebo draws on the returns after 30 October 2026. The design that moves each group of windows on by its
  own offset is built and runs on every refresh, but the 14 groups cover 196 trading days and only 147 are free;
  once about 49 more trading days of returns arrive with no new action, check whether its tries find draws, and read
  its p-values beside the backward side.

## 5. Question box and map
- Fix the question box's four recorded misses (two wrong refusals, two off-topic answers); the frozen set will show
  the change against its record of 21 December 2026.

## Done
A scenario of several duties at once (21 December 2026): `/scenario` takes up to 30 rows of country, product group
and duty (extra points, a total rate, or blank for the live duty) and runs them by the every-origin page's two-level
CES, with tiles, a bar chart by origin, a sortable table, sources, an Excel workbook of formulas and a three-step
guide. Worked by hand for 20 points on China's and 10 on Vietnam's clothing ($7.58 billion of US imports lost, $3.65
billion diverted, $5.28 billion of extra duty); one row equals the country's diversion page.

Two countries in one question (21 December 2026): the question box reads every country a question names (stored
names, the schedule's aliases, adjectives, each once), answers two in side-by-side columns from the Two countries
page's functions (`comparison.py`) with a sentence setting the two rates against each other (China's ordinary US rate
on machinery 1.05% against Vietnam's 0.45%), and refuses three or more. Before the change the 50 questions and their
score were frozen in `benchmarks/frozen/questions_2026-12-21.json` (37 of 39 answered from an expected source, 36
first, 9 of 11 refused); `benchmarks/run.py` scores them on every run and a test holds the figures. The new set adds
12 questions (10 naming two countries, 2 naming three): 47 of 49 answered, 11 of 13 refused.

Ad valorem equivalents of Switzerland's bound duties per 100 kg (21 December 2026): the 6,889 lines bound in "Fr./100
kg brut" are turned into percentages by the WTO's draft guidelines TN/MA/20: francs over the dollars per 100 kg of US
exports to Switzerland (Comtrade's value over net weight) at the IMF's 2025 rate, the heading's unit value where
Comtrade estimated the weight or has none, counted apart. A PySpark job (the eleventh Databricks task, with its
Terraform twin), a Snowflake RAW table with grants (planned, never applied), the dbt model `int_bound_unit_aves` held
to the job within a cent and to the stored CTS rows, and the Airflow task `bound_unit_aves` after `bound_merge`. 31.01%
of US goods to Switzerland get an equivalent; the bound rate with them is 0.36 points under the applied one, so the
map gives the reason with the share converted, and the country page the groups with room (Fuels 15.61 points).
KORUS and CAFTA-DR accumulation and cumulation (20 December 2026): a material marked as originating in a Party
counts as originating when the box is ticked (KORUS Article 6.5.1, CAFTA-DR Article 4.5.1, quoted from the stored
text on its row), Canadian and Mexican materials count under CAFTA-DR only for a good of chapter 62 (Appendix 4.1-B,
left to the reader's check of its footnote 1), and any other country is refused with a message. Cotton trousers of
6203.42 sewn in Guatemala fail with their Honduran denim uncounted and meet with it counted; a Korean cable of 8544.42
goes from 40.00% to 65.00% by build-down. The origin workbook's Accumulation switch is live with a Party column held
to the Parties by list validation and reaches the page's result at 0 and 1; the brief has a slide of the materials
counted by cumulation; SharePoint has a *Cumulation* column.
USMCA Article 4.11.3 from the supplier's costs (20 December 2026): a non-originating material bought from a supplier
can carry the supplier's figures on its line (`supplier Mexico 1500`), and when the supplier produced it in Canada,
Mexico or the United States only the supplier's own non-originating materials stay in VNM. The page shows each such
material before and after and quotes the article on the rows it changes; the origin workbook moves the value out of
VNM by formulas over a supplier column per material; the brief has a slide of VNM before and after; and SharePoint's
*Supplier costs used* column marks the checks that rest on a supplier's figures. A boiler part of 8402.90 with a
shell machined in Mexico goes from 35.00% and 18.75% to 65.00% and 56.25% and meets its rule, on the page, in the
workbook's formulas and on the slide; the same shell from China changes nothing.
Bound rates by line of Switzerland, Australia, Viet Nam and Taiwan, one paced Airflow task per Schedule (20 December
2026): `bound_refresh.SCHEDULES` holds twelve Schedules (101,312 lines, 38 places), each with the HS edition its CTS
page names (Switzerland HS2007, Australia HS2012, Viet Nam and Taiwan HS2017), and US exports of 2025 by code to the
four. `refresh_trade` reads each Schedule in its own mapped task `bound_schedule` (pool `cts`, its own pause, six
retries with a doubling wait, staged so a rerun asks only for those missing), and `bound_merge` writes
`bound_lines.csv` only when all came in, listing any missing one with its reason in `bound_gaps.csv`. The map gives
Australia 3.78 and Viet Nam 2.48 points of room on US goods; Switzerland (36% of its US goods on lines bound per
100 kg) and Taiwan (no applied rate in WITS) get the reason instead, and the UK's page says its Schedule has no rows
in the CTS.
Forward placebo draws that move each group of overlapping windows by its own offset (19 December 2026): a fifth
design of `tariffatlas/placebo.py`, `grouped_forward`, splits the 27 real pre-event windows into the 14 groups that
share days, moves each on by its own offset drawn with the seed (39 to 93 allowed per group) and keeps a draw only if
the moved groups share no day, touch no blocked day and end inside the data. `sql/moved_window_days.sql` counts by
group and offset (871 pairs) and `sql/shared_event_days.sql` within and between groups, beside numpy, before a run
goes on. It runs as the parallel Airflow task `placebo_grouped_forward`, and the US stocks page and both CSVs show it
beside the backward and whole-set forward sides. On the stored data no draw fits: the groups need 196 days, 147 are
free; the closest of 10,000 tries left 8 of 14 groups sharing a day.
Placebo windows after the real actions as well as before (19 December 2026): the shifted design of
`tariffatlas/placebo.py` takes offsets on both sides, as two parallel tasks of `airflow/dags/refresh_markets.py`
(`placebo_shifted`, moved back, and `placebo_shifted_forward`, moved on) and two steps of `scripts/refresh.py
placebo`, wherever the whole moved set fits; the stored file says how many runs each side drew. For every offset
`sql/moved_window_days.sql` and numpy count the moved days on a real window or past the data's end (both must find
none), and the shared days of forward offsets are counted by `sql/shared_event_days.sql` as for backward ones. The
US stocks page shows both sides with the share of placebo averages beyond each real one (moved back: 29.5% on average
in the 12, 24.3% in the 49). Moved on, no offset fits yet for either set: the closest of the 55 offsets that keep the
set in the data (38 days on) puts 19 of 27 windows on or next to a real one. Pre-event averages below 5% against the
backward side are unchanged, 1 of 24 and 4 of 98.
USMCA claims read line by line outside the 13 claim chapters (18 December 2026): the PySpark job
`usmca_claims_hts10` (the tenth task of the Databricks bundle and the Terraform job, written and planned, never
deployed) and the incremental dbt model `usmca_claims_monthly_hts10_all` sum Canada's and Mexico's imports and claims
by month and 10-digit line in all 97 chapters from `data/census/usmca_monthly_hts10_all/` (176,391 rows); dbt tests hold
the lines to the 6-digit claims by month to the dollar and the Spark file to the model within a cent. Snowflake gets
`RAW.USMCA_CLAIMS_HTS10_SPARK` (never applied), Airflow the task `census_claims_all`, which the docker compose service
runs. `int_usmca_note52_split_lines` picks out the 77 codes outside the 13 chapters that note 52 lists in part, and the
scope `note52` takes their claims line by line: Canada's 2827.39 (other chlorides) off the lists is 98.94% claimed, not
the code's 43.48%; Canada's Chemicals off the lists 92.71%, not 92.61%; the central lost sales $6,552,201,482 for
Canada (from $6,554,189,987) and $16,405,758,475 for Mexico (from $16,405,883,258).
The UK's car quota on its own year (18 December 2026): `scripts/refresh.py census_quota_year` and the Airflow task
`census_quota_year` read the UK's lines under the quota's twelve subheadings from every 2026 monthly Census file
published (168 lines, January to October, 79,181 cars), with the UK's totals by 6-digit code and month from the same
pass, which the dbt test `quota_year_lines_add_up_to_census_hs6` holds the lines to month by month to the dollar.
`quota_fill_monthly` fills 2026 from 2026's own months, marked actual, and from 2025's only for November and December,
marked stand-in, with the date the figures run to (2026-10-31). No quarter of 2026 passes its room (22,115, 23,411,
23,962 and 24,634 cars against 25,000, 25,000, 27,885 and 26,589), so 100% of the cars' dollars are within, against
81.75% on 2025's months, and the UK's transport equipment on the car list pays $493,262,921.05, not $703,143,657.52.
The country page shows the quarters with their mark, room used, the month the limit was reached and the date; the
Tableau fact and the Power BI table carry the mark and the date, with four new measures and two workbook formulas
followed in Python to the page within 0.01 points; Snowflake gets `RAW.CENSUS_QUOTA_YEAR` from Terraform (never
applied). A first quarter crossing 25,000 in March is worked by hand in Python and dbt.
KORUS rule changes under Article 4.2.3 read from Proclamation 10053, dated (18 December 2026): the proclamation and
USTR's notice of its date stored page by page from the Federal Register API, with Annex VI of USITC Publication 5060,
the page of HTSUS General Note 33 printing the rule today and KORUS Article 4.2.3 to 4.2.5; the amended way of 54.08
(cuprammonium rayon yarn of 5403.39, effective August 1, 2024) is the seed `fta_rule_amendments` with nine quotes in
`fta_rule_amendment_quotes`, and the dbt test `fta_rule_amendments_quote_their_sources` finds each on its page and
holds the printed way to `fta_origin_rules`. The origin page applies the printed way to a good entered before the date
and the amended way from it, and says which with every source quoted: a dyed cupro fabric woven in Korea from
Japanese cupro yarn fails on 31 July 2024 (100.00% of its weight over 7%) and meets on 1 August 2024. The workbook's
Origin check and Sources sheets and the brief's *Rule in force* slide name the source and date.
A bought-in yarn traced to its supplier's fiber (18 December 2026): a supplier block on the origin page gives each
bought-in yarn's code, where it was spun and its fibers with where each was formed; the yarn's own rule, read from
the stored rules by SQL (cotton yarn: KORUS rule 672, CAFTA-DR rule 401, 52.01-52.07, fiber forward), is applied to
the fibers formed outside the Parties with de minimis by weight, and the finding replaces the user's `originating`
mark, which stands only where no supplier is given. Yarn spun in Korea from US cotton is originating and from Indian
cotton is not; the T-shirt of 61.09 knit from each meets and fails its rule (95.00% of the body), and stripes of
Indian-cotton yarn at 8.00% of the body fail KORUS's 7% and pass CAFTA-DR's 10%. The workbook's Suppliers sheet
decides each yarn by formula and feeds the Origin check, the brief has a *Bought-in yarns* slide, and the seed
`yarn_supplier_traces` with its dbt test holds the six yarn rules used to stored rule rows.
KORUS and CAFTA-DR sets traced good by good (18 December 2026): CAFTA-DR Article 3.25.9 (Treatment of Sets) stored
from USTR's Chapter Three and quoted in `korus_textile_provisions` (agreement CAFTA-DR, found in its passage by the
dbt test); each good of a set given with its materials is run through the rule of its own code (Annex 4-A or 6-A,
Annex 4.1; de minimis by weight or value; short supply where KORUS allows it) and counted as the rule finds it, a good
without materials kept as typed and marked so. The 9% and 11% sets of HOW_IT_WORKS traced (the gloves' Chinese yarn
90.00% of their weight): 9.00% originates, 11.00% does not; the CAFTA-DR set with the gloves typed originating fails
at 14.00%. The Sets sheet traces each good by formula over a Set materials sheet, the set slide names the goods
traced and typed, and `publish-origin` writes the *Set origin* and *Set goods* columns to SharePoint (fake transport
only).
KORUS short supply and sets (17 December 2026): Annex 4-B, Appendix 4-B-1 and Article 4.2.8 stored from USTR's PDFs
and the paragraph of ITA's Korea Commercial Availability page that dates Annex 4-B's end, with the seeds
`korus_short_supply` (both lists print "No items.": two rows, no entry, counted against the stored text by a test)
and `korus_textile_provisions` (nine quotes, each found in its passage by a dbt test). The origin page applies
Section XI's Rules 1 to 3: a material marked short supply counts as originating only with the Rule for the good's
chapter, a stage it names, the user's tick, a stored entry and an entry date before January 1, 2017, so the Korean
T-shirt of Chinese cotton yarn fails with the tick and without it (95.00% of the body). Article 4.2.8: a scarf and
gloves set originates at 9.00% non-originating and does not at 11.00%. The same verdicts through the workbook's new
Short supply and Sets sheets with the formula evaluator, and on the brief's two new slides.
Each Schedule's HS edition converted to HS2022 (17 December 2026): `scripts/refresh.py hs_correlation` stores the
WCO's four correlation tables (Table II, HS2002 to HS2022) and the code lists of each edition, and reads them into
the dbt seed `hs_correlations` (3,244 pairs, each with its relation, printed codes and page); `bound_lines` records
each Schedule's edition from its CTS page. The recursive model `stg_hs_chains`, the app's SQLite walk and the Spark
job carry each Schedule's codes to HS2022: a split takes the old bound, a merge of differing bounds the highest,
flagged 'merged, bounds differ'. The mart, the country page, the map's note, Tableau and Power BI give the share of
US goods matched directly, through the correlation and unmatched. Unmatched falls to at most 0.11% for every
Schedule (from 5.26% for India to 34.13% for China); Mexico's room is 29.74 points, India's 31.28, Korea's 14.69.
Note 52's covered shares by 10-digit line in every chapter (17 December 2026): `scripts/refresh.py census_hts10_all`
and the Airflow task `census_hts10_all` keep Canada's and Mexico's imports by 10-digit line in all 97 chapters for
the latest 12 months (348,920 rows, November 2025 to October 2026, the zips in a `census-cache` compose volume), held
to the 6-digit files to the dollar by a dbt test. The Spark step `covered_shares_hts10` and `int_note52_code_shares`
read the listed share off the lines everywhere (7,893 of 8,559 codes), with the chapters as a parameter of the
Databricks task and its Terraform twin (local `census_all_chapters`), and Snowflake gets `RAW.CENSUS_MONTHLY_HTS10_ALL`
with its format and grants (never applied). The seven single-line entries of note 52(b) that reach the two partners
($37,629,158 in the 12 months) are now applied to the covered share and the claims alike. Mexico's unwrought silver is
100% listed by line, not 50%; Canada's Stone and Glass covered share goes from 34.54% to 19.04%, Mexico's from 63.97%
to 51.86%.
KORUS's textile rules of origin and textile de minimis (17 December 2026): Section XI of KORUS Annex 4-A (97 rules
of chapters 50 to 63, 109 ways, 101 read into a test) and Article 4.2.7 stored from USTR's PDFs and read by the same
reader into the seed `fta_origin_rules`, each way marked fiber, yarn or fabric forward (84 yarn, 11 fiber, 5 fabric),
with a dbt test that every rule's words are in the stored Section XI; "5403.42 through heading 54.08" is now read as
one range, which also corrected KORUS 96.19's exceptions. Four rules checked by hand (61.09-61.11, 52.01-52.07,
52.08-52.12, 50.07). The origin page applies the rule of a KORUS good of chapters 50 to 63 and Article 4.2.7: failing
fibers and yarns up to 7% of the weight of the component that determines classification, each line's share shown,
no non-originating elastomeric yarn, the article and the chapter rule quoted (a test finds each quote in the stored
text). Three Korean cotton T-shirts: Indian raw cotton meets the yarn-forward rule, Chinese yarn fails (95.00%),
Chinese nylon and viscose stripes are saved (4.00% + 2.50% = 6.50%); the same verdicts through the workbook's new De
minimis sheet with the formula evaluator, and on the brief's de minimis slide.

Bound rates by the 16 WITS product groups and a trade-weighted bound average from the bound rate of every line (16
December 2026): `scripts/refresh.py bound_lines` and the Airflow task `bound_lines` read the final bound duty of
every line of eight WTO Schedules (the EU's, Japan's, China's, India's, Canada's, Mexico's, Korea's and Brazil's;
69,373 lines, 34 places) from the WTO's public Consolidated Tariff Schedules pages, with US exports of 2025 by code to
those places; the PySpark job `bound_rates` (the ninth task of the Databricks bundle and the Terraform job) and the dbt
mart `bound_rates_by_group` average the ad valorem lines simple and weighted by US exports, with unbound and per-unit
lines counted apart; the country page shows all 16 groups, the map the trade-weighted overhang, Tableau a ninth fact
and sheet, Power BI a table, a page and the measure `Overhang, trade-weighted (points)`. Mexico had 29.59 points of
room on what it buys from the US, India 31.08, Korea 16.43, China 1.79, Canada 0.62, Germany 0.26; Japan none
(before the HS correlation above).
The EU's listed share exact with Eurostat's CN lines (16 December 2026): `scripts/refresh.py eurostat_cn8` and the
Airflow task `eurostat_cn8` fetch each EU member's 2025 imports from the US by 8-digit CN line from Eurostat's Comext
(112,285 lines, `data/eurostat/imports_from_us_cn8.csv`); the mart `partner_measures_on_us` counts only the share of a
listed code's euros its printed lines hold, marks each row `8-digit lines` or `6-digit upper bound` and keeps the
6-digit figures beside the exact ones; the PySpark job `eu_listed_lines`, the eighth task of the Databricks bundle and
the Terraform job, sums the printed lines by code and product group, and Snowflake gains `RAW.EUROSTAT_CN8`. Germany's
9001.10 (optical fibres) is 1.22% listed by Suppl.2, not all of it, and Germany's notified points go from 1.74 to 1.71
(3.74% on the map, not 3.77%); Romania's fall most, from 2.05 to 1.65, and G/L/1574 reaches 35.27% of US exports to
the EU, not 37.77%.

The EU's listed share from the US side too (17 December 2026): `scripts/refresh.py census_exports_sb8` and the
Airflow task of the same name read US exports of 2025 to each EU member by 8-digit Schedule B line from Census's
December export file (60,974 lines, `data/census/exports_sb8.csv`, with 50,346 6-digit totals a dbt test holds them to
the dollar); the seed `schedule_b_cn_lines` ties the Schedule B lines of the 89 partly listed codes to CN lines (557
rows, with a reason wherever the digits differ); the mart `partner_measures_on_us` gains `covered_share_us` (basis
`Schedule B lines, US side`) and `share_gap`, and the country page shows both. Over the 27 members the US side lists
37.73% for G/L/1574 against 35.27% on the partner side and 37.77% at 6 digits, because $19.40 billion of the partly
listed codes sits on US lines that span printed and unprinted CN lines; Germany's 9001.10 is 1.22% on the CN side and
100% on the US side. Snowflake gains `RAW.CENSUS_EXPORTS_SB8` and `RAW.CENSUS_EXPORTS_HS6`.

Note 52's covered shares by 10-digit line in the 13 claim chapters (16 December 2026): the PySpark step
`covered_shares_hts10`, the seventh task of the Databricks bundle and of the Terraform job, measures each code of
Canada's and Mexico's trade in those chapters by the dollars of its listed lines in Census's latest 12 months instead
of the even split over its subheadings, writes `data/comtrade/covered_share_codes.csv` (8,559 codes, 3,099 by line)
and rewrites the two partners' rows of `covered_shares.csv`, each marked by its basis. Only four codes of chapter 90
differ: Canada's 9031.80 is 0.16% listed by line, not 50%, and Canada's Miscellaneous covered share goes from 96.57%
to 98.47% (Mexico's from 99.06% to 99.71%). The dbt model `int_note52_code_shares` takes the line share where it
exists, a dbt test holds every code's lines to its 6-digit trade and another the Spark file to the dbt lines, a new
mart `note52_covered_shares` gives the groups on Census's trade, and Snowflake gets `RAW.COVERED_SHARE_CODES` from
Terraform (never applied).
The UK's car quota filled by quarter from Census's monthly counts (16 December 2026): the UK's 2025 imports of the
quota's lines month by month (`data/census/quota_monthly_hts10.csv`, 213 lines adding up to December's 111,723 cars
and $7,211,473,115), the dbt mart `quota_fill_monthly` filling note 33(i)'s quota in order of entry, 25,000 a quarter
with the first quarter's unused vehicles carried to the third and the second's to the fourth, and 100,000 a year, and
`int_list_quotas` taking the share of dollars within from it in place of the year's 100,000 / 111,723. The first
quarter's 46,747 cars take 25,000, so 89,976 cars are within and 21,747 beyond; 81.75% of the dollars pay 7.5, not
89.51%, and the UK's transport equipment on the car list pays $703,143,657.52, not $613,963,674.59. A dbt test holds
every quarter to 25,000 plus what is carried into it and every year to 100,000; three made-up quarters are worked by
hand in tests. A Snowflake RAW table from Terraform with LOADER's and TRANSFORMER's grants, an Airflow task in
`refresh_trade`, a Tableau fact and a Power BI table with four measures.
USMCA claims by 10-digit line for the steel and aluminum derivatives and the truck parts (16 December 2026): the
monthly Census files by 10-digit number cover the 13 chapters where note 16(c), note 38(b), (c), (i) and the car and
wood lists name lines of 8 and 10 digits (289,099 rows in 19 files, up from 47,021 in chapters 44, 87 and 94), each
line marked on or off each list at every build (`int_usmca_hts10_list_marks`, `int_usmca_hts10_lines`), and the
claimed share read off those lists line by line instead of splitting a code's claims evenly over its subheadings.
dbt tests hold the lines to Census's 6-digit files by month to the dollar and the claims under the imports on every
line. Mexico's truck parts over the latest 12 months, by hand: 77.35% claimed free on $64.35 billion line by line,
79.20% on $59.53 billion by the even split. With the truck parts list chosen, Mexico's central lost sales go from
$39.30 to $39.22 billion; with no list from $16.43 to $16.41 billion, Canada's from $6.56 to $6.58 billion. The Tableau
fact and the Power BI claims measures carry the scopes off the steel list and off the truck parts list, followed in
Python to the app within 0.01 points; the Snowflake table names the chapters from a Terraform local and the Airflow
task checks them against the lists before reading. Never run against Snowflake or opened in Power BI.

Freight by code from Census's charges by 10-digit line (15 December 2026): general imports, charges and CIF by
country and 10-digit line from the December IMDB files of 2023 and 2025 (688,078 lines, which add up to Census's
country totals to the dollar for all 436 country-years), the dbt mart and PySpark job `freight_by_code` (a sixth task
of the Databricks bundle and the Terraform job, after covered_shares) giving each partner and 6-digit code its own
FOB / CIF: 153,683 of 154,337 codes from Census, 654 from the partner's ratio with the reason. The AVEs by unit
value, the ordinary-rate groups and the coverage report use it; Fiji's mineral water has 0.9170 for 0.7227 and its
AVE at FOB is 30.38% for 38.55%. The Snowflake table and the Databricks task were written and planned with
`terraform test` against mocked providers, never run against either service.

KORUS and CAFTA-DR product-specific rules of origin by code (15 December 2026): Part II of KORUS Annex 6-A (665
rules, 858 ways to qualify, 746 read into a test) and of CAFTA-DR Annex 4.1 (1,017 rules, 1,190 ways, 1,061 read)
from USTR's PDFs, as the dbt seed `fta_origin_rules` with a dbt test that every rule's and way's words are in the
stored text. The rule counts match the code lines each annex prints (665; 1,016 plus the two quota rules of 22.07),
and three rules per agreement were checked by hand (KORUS 0901.22, 04.01-04.10, 8402.90; CAFTA-DR 02.07, 52.08-52.12,
61.09-61.11). The origin page applies the rule of the good's code under both agreements: the change of chapter,
heading or subheading and the exceptions per material, de minimis under KORUS Article 6.6.1 and CAFTA-DR Article
4.6.1 with the exclusions of Annex 6-B and Annex 4.6, CAFTA-DR's textile de minimis by weight (Article 3.25.7 and
3.25.8), and the rule's build-up and build-down tests, each row quoting the rule. A Korean electric range that fails
the change of heading is saved by de minimis ($450, 4.50% of $10,000); a Guatemalan T-shirt of Chinese jersey fabric
fails the yarn-forward rule (0.19 of 0.2 kg); both give the same verdict on the page, through the workbook's
formulas and in the brief.

Deposit rates of the 50 orders not read and the 32 lists of companies not examined (14 December 2026): rates stated
in words in the cash deposit paragraph ("The cash deposit rate for Onoda will be 24.27", "are part of the China-wide
entity"), 18 rows under 5 orders; one table of several countries split by the country printed over its rows, or
named just above it, 11 orders; the final determination an order with no rates points to, found among the case's
documents and stored with the sentence that points to it, 10 orders; and per-class country-wide rates, a table head
of up to 14 lines and an order notice passed over before, 5 more. Orders with no rate fell from 50 to 20, each with
its reason. The lists of companies not examined are split when printed without numbers, as exporter and producer
pairs (726 rows from 4 notices; a separate rate belongs to the pair) or in a footnote: 90 notices, 3,803 items, 4,133
names; 6 notices that name no company are left. Every rate keeps the row or sentence it was read from and its
heading, shown on the shipment page, the workbook's Deposit rates sheet and the brief; a test checks all 7,018 rows
and 4,133 names against their quotes. Hand-checked on the page, the workbook's formulas and the brief: Onoda's cement
(24.27%, $24,270.00 on $100,000), Booyoung's brass rod from Korea (7.45%, $7,450.00) and Chen Hui's engines made by
Kohler Motors (336.61%, $336,610.00). `scripts/sharepoint_library.py changed` writes a new *Deposit rate* column (13th
in the provisioning template) where a kept version was worked out on the all-others rate and the order now gives the
company a different rate, only where the file does not already say so (fake Graph transport; never run against a
tenant).

Partner measures against US goods from WTO notifications (14 December 2026): `sources/wto.py` reads the 23
Article 12.5 notices circulated from 1 January 2025 from docs.wto.org, 18 against the US, each with its status quoted
word for word (all proposed) and its product lines (6,260, all the EU's; the UK's, India's and Japan's notices list
none). The dbt mart `partner_measures_on_us` matches them by 6-digit code to US exports of 2025 to the 27 EU members
(UN Comtrade, 50,236 rows); `tests/test_partner_measures.py` works Germany's minerals out by hand (29.83% of US goods
listed by G/L/1237/Suppl.1, 7.46 points), and a Power BI measure follows the app within 0.01 points for every partner
and group. The map and the country page add the points to WITS's rate on US goods (Germany 3.77%, Luxembourg 10.07%,
if applied), or give the reason nothing is added.

Trade-flow lines, two-finger zoom and browser tests of the map (14 December 2026): `/api/flows` gives each partner's
line from `recorded.shift`, the US imports page's figures: width 14 pixels times its imports over the largest
partner's (Mexico 14, Canada 10.0238, China 8.0717 for 2025, checked by hand in `tests/test_flows.py`) and one of
five classes of the change; the 31 countries with no IMF figure get no line and the reason. The map draws the lines
as great circles with a legend, a button and the F key, names the source and period on hover, and zooms and pans
with two fingers. Seven Playwright tests in `browser_tests/` (a click through to Brazil's page, the keys +, -, 0, M,
G and F, the widest line, China's line, Western Sahara's reason, a pinch and a two-finger pan, and no way to the
internet) run in their own image pinned by digest with `docker compose run --rm browser-tests` on an internal
network with the app container, and in a CI job that builds both images.

The uncertified share of a stated list at its paired heading, and the UK's car quota (14 December 2026): the dbt
model `int_condition_pairs` pairs each of the five conditional headings with the heading its note sends a good that
does not meet the condition to (the seed `condition_pairs`, each quote found in the stored chapter 99 text by a dbt
test), and `scenario_list_coverage`, `list_pair_overlap` and `list_set_overlap` charge the uncertified share at that
heading's points, unit by unit (`int_condition_units`); dbt tests hold every conditional heading to one pair and the
paired and unpaired dollars to the listed trade within a cent. The UK's drones at 40% certified pay
$1,422,100,844.80 on transport equipment, not $88,881,302.80 ($1,422,020,215.15 claiming the lower heading); its
truck parts at 50% pay $1,350,778,693.71, the other half nothing, since note 38(j)(ii) keeps 9903.74.08's codes off
9903.74.09's list. The UK's car quota (9903.94.31, note 33(i)) is stored from its note (`data/hts/quotas.csv`) with
Census's 111,723 UK vehicles of 2025 (`data/census/quota_lines_hts10.csv`): 100,000 / 111,723 of the cars' dollars
pay 7.5, the rest 25, $613,963,674.59 on transport equipment instead of $1,643,570,034.25. The country page and CSV
show both parts of a stated list and the cars within and beyond the quota; Power BI splits `Listed duty` into
`Listed duty, certified` and `Listed duty, uncertified` and charges both in the two- and any-number-of-lists
measures, followed in Python to the app within 0.01 points; the Tableau list dimension carries the paired heading and
the quota heading.
USMCA claims by list from the monthly Census files by 10-digit number (14 December 2026): the claims of Canada and
Mexico in chapters 44, 87 and 94 are stored by line (`data/census/usmca_monthly_hts10/`, the incremental dbt model
`usmca_claims_monthly_hts10`, a Snowflake RAW table from Terraform, an Airflow task), each line marked on or off the
car and wood lists, and the claimed share is read off those lists line by line: Canada's transport equipment off the
car list 71.09% claimed over the latest 12 months instead of the whole group's 47.85%, its central lost sales $6.56
billion instead of $8.82 billion.

USMCA automotive Appendix for passenger vehicles and light trucks (14 December 2026): the Appendix to Annex 4-B
(Articles 1, 3, 6 and 7, Tables A.1 and A.2) stored from the Chapter 4 PDF, Table A.1 (17 core parts) and 15
thresholds as dbt seeds quoting it, read through SQL in the SQLite book; the origin page tests regional value content
of 75% by net cost, the core parts alone or as one super-core, 70% originating steel and aluminum and labor value
content of 40% (45% for a light truck) from purchases at US$16 an hour or more, technology (at most 10 points) and the
assembly credit (5). The origin workbook gains an Automotive sheet of formulas over named inputs, and a PowerPoint
brief of the origin check draws the four tests as an editable chart. A car at 75% buying 65% originating steel fails,
one at 38% labor value content fails and a light truck at 44% fails, on the page, through the formula evaluator and in
the brief's table.
USMCA's three items outside Section C and textile de minimis by weight (13 December 2026): the rules name 118
Party-specific items and Section C lists 115; the other three take their US lines from three passages of HTSUS
General Note 11 (stored, Revision 24 of 2026), in the dbt seed `section_c_supplement` with each quote (the annex's
words naming the item, General Note 11's lines, the change records of 8529.90.99, 8702.90.30 and 8702.90.60) held
word for word by a test, and the reading checked where the same passages print Section C's lines (8466.94.aa,
8702.10.bb); materials are matched on those 8 lines, and the page and workbook say where each came from. A textile
or apparel good (chapters 50 to 63, heading 96.19) takes de minimis by weight from Article 6.1.2 or 6.1.3 of Chapter 6
(stored), with a weight per material, the component's weight and the 7% limit on elastomeric content, each result
quoting the article; the workbook gains named weight inputs and a formula weight test switched on by
`Textile_good`. A knitted cotton shirt with 16 g of nylon in a 200 g body (8%) meets the rule, at 24 g (12%) it does
not, and 16 g of spandex (8%, over 7%) is refused, on the page and through the formula evaluator.
The coverage report and the AVEs on a like-for-like valuation basis (13 December 2026): the dbt model
`int_valuation_basis` takes each partner's FOB / CIF from `data/comtrade/totals.csv` (Fiji 0.7227, freight 38.4% of
the customs value; the world 0.9721, 2.9%). The report scales the codes and chapter 99 by it before setting them
against the IMF's customs value: at FOB only Serbia (Kosovo), Australia (93.27%) and Samoa (92.15%) are flagged, the
last two for the revision vintage and worked by hand in a test, with the CIF columns, flag and reason kept beside
them. The Spark job `unit_values.py` and `unit_values.sql` divide rates per unit by unit values at FOB (Fiji's
mineral water 0.3855% instead of 0.2786%), `ordinary_rates.py` and `ordinary_rates.sql` write the ratio into
`ordinary_rates.csv`, and the country page states the basis; Spark and SQLite agree within 0.01 points on all 27,370
AVEs. Comtrade's totals have their own typed Snowflake RAW table in Terraform (never applied).
Placebo draws for the pre-event window that share days as the real windows do (13 December 2026): a fourth design
in `tariffatlas/placebo.py` moves the whole set of 27 real pre-event windows by one random offset of trading days
(same seed, 2,000 runs), drawn from the 1,892 offsets that keep every moved window a candidate window, so each run
shares the real 51 and 18 days; numpy and `sql/shared_event_days.sql` must agree on every offset. It is the fourth
parallel task of `airflow/dags/refresh_markets.py`, `placebo_shifted`, runs on the 12 and the 49 industries, and the
US stocks page and both CSV files show its percentiles and p-values beside the other three designs, with Holm and
Benjamini-Hochberg over the pre-event averages. Pre-event averages below 5% against the placebo averages: 1 of 24
in the 12 (unchanged), 4 of 98 in the 49 (was 7). A three-event example is worked by hand in HOW_IT_WORKS.
Why Comtrade counts more than the IMF (13 December 2026): every value Comtrade publishes for US imports is CIF and
the IMF's US figure is the customs value. One Comtrade call for every partner's total at CIF and FOB
(`data/comtrade/totals.csv`), Census's 2023 and 2025 totals by country on every basis with its chapter 98 and 99
lines (`data/census/country_totals.csv`), and the IMF's and Census's published notes (`data/imf/notes.json`) feed
the dbt mart `comtrade_imf_reconciliation`, seven bridges from each of 203 partners' IMF figure to its codes, held by
a dbt test to add up to the dollar. The Airflow task `reconcile` builds it before `report`, which writes the largest
bridge as the reason of each of the 57 flagged partners: valuation basis for 56 (Fiji: $99,478,650 of freight and
insurance, 38.4% of the goods' value), partner attribution for Serbia (Comtrade's Serbia takes in Kosovo,
$102,535,262), each with an unexplained remainder of $0. Panama and Fiji are worked by hand from the stored files;
the Tableau extract has the bridges as a sixth fact with a waterfall sheet, one partner a page.

A share for a list on a stated condition and the importer's choice of one of two headings (13 December 2026): the
five lists given by a condition no code can show (the certified drones of note 43(d), certified truck parts, chassis,
cranes) take a share from 0 to 100% of the listed trade that meets it on the country page (field "Share meeting the
condition"; empty or out of range returns the page with a message naming the field), the rest charged as off the
list, and the certified drones are paired with the car parts list by the mart's rule (Proclamation 11055). Where a
good on two lists pays "one of the two" (Proclamation 10984, clauses (9) and (12)), the page, the shipment worksheet,
workbook and brief charge the heading claimed: the higher, the lower or a named one. Worked by hand: the UK's
certified drones at 40%, $88,881,302.80 of duty on $2,222,032,570 of transport equipment; UK machinery with car
parts at 40%, $399,759,457.42; Japan's $13,528,069 of 8704.60 at a 25% column 1 rate, $3,382,017.25 claimed as a truck
and $0.00 as a passenger vehicle; a $10,000 truck shipment $5,000 of duty instead of $7,500. Power BI has What-if
tables `Condition share` and `Claimed heading` feeding `Listed duty`, `Duty on two lists`, `Duty on three lists` and
`Duty on chosen lists`, followed in Python to the app within 0.01 points. The country CSV and the brief state the
share and the claim.
Four or more product lists at once (13 December 2026): the dbt mart `list_set_overlap` splits every set of live lists
that one unit is named by (and every smaller set whose pairs the rules settle) into its 2^n - 1 exclusive parts by
bitmask, with the pair rules folded over each part and each charged list at the partner's own rate in
`list_set_rates`: 66 sets (43 of two, 19 of three, 4 of four, all China's), 11,059 rows over 205 partners. dbt tests
hold the parts to the union, each part non-negative, and the pairs and triples to `list_pair_overlap` and
`list_triple_overlap` within a cent; a four-list set is worked by hand from a five-code refresh ($3,675 of duty, not
$6,375). The PySpark job `list_sets` writes the same 11,059 parts within a cent and is the fifth task of the
Databricks bundle and of the Terraform job, after covered_shares (neither deployed). The country page takes a fourth
list and more, the Tableau extract a fifth fact with a sheet, and the Power BI model the measure "Duty on chosen lists
(points)" driven by the list slicer, followed in Python to the app within 0.01 points in 866 set-and-group
comparisons. China's Metals on truck parts, metals, list 3 and car parts: 45.46 points, the same as on three lists,
since every such good on the truck parts list is also on the car parts list and pays one of the two.
Passenger vehicles and wood products taken out of country-wide scenarios (13 December 2026): every country's 2025
imports by 10-digit number in chapters 44, 87 and 94 (Census's December file, 22,538 lines from 187 countries, with
their 8,972 totals by 6-digit code, `scripts/refresh.py census_hts10`) feed the dbt models `stg_census_hts10`,
`int_vehicles_wood_lines` (each line on the car list of note 33(b), the wood lists of note 37(b), (d) and (f), or
neither) and the mart `vehicles_wood_off_lists` (558 rows: each partner's trade per group off both lists, each 6-digit
code split by its own lines). dbt tests hold the lines to the 6-digit totals and the dollars off the lists under the
group's imports. The country, diversion and every-origin pages charge the country-wide duty on the share off the lists
only, since heading 9903.05.90 leaves those goods to their section 232 heading. Japan's transport equipment is 22.1%
off the car list ($11,625,897,514 of $52,521,848,207, by hand), and its central lost sales fall from $26.27 billion to
$18.24 billion. The car list splits no 6-digit code; furniture codes are split (9401.61, 90.25% on the list for Japan).
On Snowflake the file lands in `RAW.CENSUS_HTS10`, created by Terraform with its own file format and grants (LOADER
inserts, TRANSFORMER selects) and appended by one COPY INTO; `terraform test` plans it against mocked providers. The
Airflow task `census_hts10` of `refresh_trade` fetches the file and builds the models.
Federal Register documents stored whole with their annexes (13 December 2026): the 21 texts that were cut at 24,000
characters are read again whole (`scripts/refresh.py fedreg_texts`), every document is split into its body and its
annexes by the annex headings in its text (`document_parts.jsonl`, 199 parts, 74 annexes in 61 documents, 38 of them
proclamations' page images), and a test holds every stored text to its length and its own filing line. The dbt
staging model `stg_document_parts` gives each part's words, a dbt test holds the parts end to end, and a stacking
rule may quote an annex by name. The Brazil action's status quotes a sentence of Annex I at character 55,259; the
question box finds it and names the annex. The annexes of Proclamation 11021 (58 page images) and of notice
2026-14542 (Annex I as text, Annex II with 86 page images) are counted by hand against the Federal Register's pages.
Reading the whole metals proclamation added drawback conditions (13)(c) and (13)(d), so steel of China no longer gets
the heading's refund.
Three product lists at once (12 December 2026): the dbt mart `list_triple_overlap` gives, per partner, WITS group and
set of three live lists that name a unit in common (19 sets, 1,616 rows over 200 partners), the dollars on each of the
seven parts on the split of `int_list_units`, with each pair's rule from `int_list_pair_rules` (the seed
`stacking_rules` first, then the headings' exceptions, also read by `list_pair_overlap`) and what a good on all three
pays, each partner at its own heading's rate. dbt tests hold the seven parts to the union, each part non-negative and
under the imports, and every pair to `list_pair_overlap`; a five-code refresh is worked by hand to the dollar. The
country page takes a third list, the Tableau extract a fourth fact with a sheet, and the Power BI model a table with
the measure "Duty on three lists (points)", followed in Python to the app within 0.01 points.
The 49-industry files in the event study, refreshed by an Airflow DAG of its own (12 December 2026): the French
49-industry daily file is read beside the 12-industry one, both windows, the calendar-time portfolio, the
shared-days t test and the three placebo designs run on both sets, and the US stocks page and its CSV files take
12 or 49 with Holm and Benjamini-Hochberg over all averages of the set chosen (196 for the 49). The markets refresh
is `airflow/dags/refresh_markets.py` (fetch, events, three placebo designs in parallel, a check that the SQL query
and numpy count shared days alike) in the docker compose Airflow image with the returns in a volume;
`scripts/refresh.py events placebo` keeps the same steps without Airflow. One average of the 196 is left after
correction by the t test (health services after duty increases, Holm 0.019), none against placebo days.
Drawback conditions a proclamation states on its listed headings (12 December 2026): the five conditions the stored
text sets, (8)(a) to (8)(c) of 2026-16979 on drones and (13)(a) and (13)(b) of 2026-06960 on metals, are quoted with
their paragraph in data/programs.json and a test holds each word for word inside its paragraph. A heading's drawback
comes back only when every condition is met: no order of the goods' type from any country, an origin the paragraph
names, and what the user ticks. The shipment page and its CSV show each condition and whether it is met; the Excel
drawback line is a formula over a named 1/0 input per condition, quoted on the Sources sheet; the PowerPoint brief
gains a drawback slide whose table and notes say which condition applied; the SharePoint library gains a *Drawback
rule* column and flags kept versions whose rule has changed. UK drones, value 23,456, 60% used in exports: 2,786.58
refunded with (8)(c) met, 1,393.29 without.
The latest 12 months of USMCA claims on the diversion and every-origin pages and in Power BI (12 December 2026): both
pages read Canada's and Mexico's share claimed off note 52's lists over November 2025 to October 2026 from
`usmca_claimed_share_recent`, as the country page does, and show the all-months and weighted windows beside it with
the result under each, in the page and in its CSV download. Canada's CES loss on its diversion page is $13.31 billion
(75.55% claimed), against $12.62 billion over all 19 months and $14.04 billion weighted; with every origin at once
Canada gains $0.22 billion (was $0.84 billion pooled). Canada's transport equipment is worked by hand from the stored
monthly files (47.85% claimed, a loss of $7,433,971,719 in the group). The Power BI model gains the monthly claims
(`tableau_usmca_claims`) and the mart as tables related to the country, product group and date tables on
dbt-tested keys, measures of the claimed share by window that a test holds to the mart within 0.01 points for Canada
and Mexico, and a page of their share by month.
Partners' own list headings at their own rate (12 December 2026): the headings a list's note names as setting its duty
for one partner (`stg_partner_list_rates`: 17 pairs of a list and a heading, 12 headings, 31 partners, such as
9903.94.43, Japan's car parts at 15% in all) joined to `scenario_list_coverage` and `list_pair_overlap` on heading and
partner, a dbt test holding one rate per heading and partner; the Tableau `lists` and Power BI `tableau_lists`
dimension keyed on the list and the rate heading (48 rows) and the overlap measure charging each side its own rate;
and the list parts and their stacking on the diversion pages. Japan's listed transport parts pay 12.60 points on the
country page and lose $408.5 million on the diversion page ($1.31 billion at 25), worked by hand; the Power BI
measure gives 1.07 points for the group, as the app.
USMCA origin by Party-specific tariff items (12 December 2026): the table of Annex 4-B Section C read from the stored
Chapter 4 PDF in pypdf's layout mode (140 items, 236 US lines, the row count tested against the stored text and three
rows by hand), so a good whose US line an item lists takes the item's rule (Section A(c)) and a material is matched on
an item's US lines; accumulation (Article 4.11.2) as a mark on a material and a box; and an Excel workbook of the
origin check whose tests are formulas. An electric fork-lift truck of 8427.10.40 (8427.10.aa) with a US mast does not
originate without accumulation (56.00% and 48.24%) and does with it (66.00% and 60.00%), on the page and in the
workbook's formulas.
USMCA Section C lines followed to today's lines (13 December 2026): the 33 US lines of Annex 4-B Section C that are
not lines of today's schedule (counted against the stored table), followed through four stored USITC change records
(13,161 entries) in 49 steps, each quoting its record's entries, to 45 lines of today in 48 pairs (19 lines
renumbered, 9 split, 3 merged, 2 both), as a dbt seed, a recursive staging model and a test that every line ends on a live line,
and the same walk in SQLite, so a good or material on today's line takes the item's rule. A chocolate milk drink of
2202.99.10 with $3,000 of milk powder takes the rule of 2202.90.cc and does not originate, on the page and in the
workbook's formulas (a Concordance sheet and a lookup), where the old subheading's rule would have let it.
Duty caps and the order of stacking (12 December 2026): the drone headings of a country and a certification,
9903.08.23 (UK) and 9903.08.24 (EU, Japan, Korea, Switzerland, Liechtenstein, Taiwan), read from note 43(d) with the
16 codes of subdivision (c) and the certification as the condition a user states (31 lists, 11,366 codes, tested
against the stored text); a heading naming "EU" reaches each member in the list marts. Three rows join the seed
`stacking_rules`: the EU drones' 15% "including any duty rate under Column 1" against the car parts list, a new
outcome `cap, then add` (the cap on column 1 and the drone duty first, the 25 points after it: Proclamation 11055,
clauses (3) and (4), and note 43(d)), the UK's drones against the car parts list (both add) and passenger vehicles
against trucks (one of the two, clause (9) of Proclamation 10984: $225.4 million of 8704.60 on both lists). The
shipment worksheet applies the cap as a line of its own, MIN(the drone duty without the cap, 15 - column 1); a German
docking-station part of $10,000 at 2.7% owes $270 + $1,230 + $2,500 = $4,000 of duty, checked on the worksheet, in
the workbook's formulas through the evaluator and in the brief's table; the Power BI measure of the duty on two lists
follows the cap with a What-if column 1 rate (Germany's machinery: 25.08 points at 2.7%); a kept version kept at
$14,047.14, which charged 9903.08.21 beside the cap, is marked changed when the SharePoint library is read back.

USMCA claimed share over recent months, off note 52's lists on the country page (12 December 2026): the dbt mart
`usmca_claimed_share_recent` reads the share over every month, the latest 12 months and every month weighted 0.5 ^
(months before the latest / 6), on the scopes of `usmca_claimed_share` plus the trade off both lists of each of the
78 pairs; dispatched date macros compile it for Snowflake, and a dbt test keeps each window between its lowest and
highest month. The country page reads the latest 12 months off note 52's lists (off the list, or both lists, with
product lists): Canada's central lost sales are $13.67 billion (75.55% claimed), against $12.93 billion over every
month (76.93%) and $14.40 billion weighted (74.11%); the page had shown $13.08 billion on each group's whole share.
The monthly claims are a third fact of the Tableau star, with a sheet of Canada's and Mexico's share by month.

Ad valorem equivalents per pair, square meter, gross, thousand and kilogram of content (12 December 2026): the
8-digit job reads rates per pair (pairs or dozen pairs), square meter, gross (or items / 144), line per gross,
thousand (or items / 1,000), and per kilogram of a metal content, of total sugars or of clean wool from Census's
CKG, KTS and CYK quantities; a content Census gives only as net weight, or two metals in one rate, keeps its reason.
11,100 lines have an AVE by subheading (was 10,582), Spark and SQLite agree within 0.01 points on all, and a pair, a
square meter and a kilogram of molybdenum are worked by hand from the stored Census quantities. `ordinary_rates.csv`
gains the coverage of both levels and `scenario_basis`: a scenario from trade by code starts from the averages by
subheading where they cover at least as much trade as those by code, less one point (2,319 of 2,802 rows). The
Databricks task and the Terraform job keep their parameters.

Ad valorem equivalents per ton, on entire contents, on two metals and on a watch's parts (13 December 2026): the
8-digit job converts rates per metric ton from Census's tons, rates per kg on the entire contents of a container
from its net kilograms, and measures line by line a rate on two metal contents (each metal's content kilograms on
its own 10-digit line) and the watch rates on the case, strap and battery (the movement line counts the watches,
each part's line carries its percentage). 11,784 lines have an AVE by subheading (was 11,100), Spark and SQLite
agree within 0.01 points on all, and a ton of barytes, Canada's lead ash and China's watches are worked by hand from
the stored Census quantities. Rates per kg on drained weight or on contents and container, and clocks' parts, keep
a stated reason: the stored files give neither weight, and clocks number their lines another way. The Databricks
task and the Terraform job keep their parameters: the line rules come from the stored schedule the job already reads.

The rest of the trade DAG's run and chapter 99 (12 December 2026): the last 65 partners Comtrade had refused were
merged by a run of `refresh_trade` in Docker with `TRADE_PARTNERS` set to the 66 of gaps.csv (19 minutes; their
answers were in the cache volume from the run of the night before), then the Spark jobs and the report. 233 of 234
partners have a file, 217 with trade (154,337 codes); gaps.csv lists only the US Virgin Islands, which have no
Comtrade code, and a refused partner's reason now names the batch and the throttle instead of quoting a
3,294-character address. A `chapter_99` task asks Comtrade's chapter 99 for every partner (data/comtrade/chapter99.csv),
and `coverage_report.csv` fills `chapter99_usd`, `chapter99_share_of_gap` and `share_with_chapter99`, with a note
naming the case: chapter 99 closes the gap of 34 of the 42 partners more than 5% short on codes, none is short
after it, and the 57 still flagged are all above the IMF total. A test works Australia's gap by hand (66.1% explained,
4.02% left). Every partner with trade but Taiwan has a WITS table, so the smaller ones join the every-origin scenario
on their own product groups; Estonia and Cyprus also on their covered shares (86 partners). The model check is
unchanged (58 origins, -0.148, p = 0.27). The bundle variable `partners` and Terraform's `databricks_partners` set
the job parameter's default, and a terraform test plans it with the 66-partner list. The dbt mart
scenario_list_coverage was rewritten to build under 2 GB (it needed more than 3.5 GB with 217 partners), with the
same output to the cent.

The product lists given by a code list in note 43 or by a condition, and the stacking rules a proclamation sets:
note 43's drone lists (9903.08.21, 16 codes; 9903.08.22, 6) read from the chapter 99 PDF with the note's "mutually
exclusive" headings; certified truck parts (9903.74.09, every chapter but 72, 73 and 76, less the codes of notes 38(i)
and 33(g)), intermodal chassis (9903.91.12) and ship-to-shore cranes (9903.91.14) as lists a scenario takes only on a
stated condition (29 lists, 11,334 codes, counts tested against the stored text). A dbt seed of stacking rules, each
quoting its stored Federal Register document, read by `list_pair_overlap` before the headings' exceptions: truck
parts against car parts now pay one 25-point duty, checked by hand on Malta's brakes. The Tableau and Power BI list
dimensions gain the new lists and the Power BI model a measure of the duty on two lists that follows the rule.
Deposit rates of companies not examined one by one: the appendix of each stored final results notice that lists the
companies not selected for individual examination is kept in `rate_notices.jsonl` and split at its numbered items
into `deposit_appendix_company` (3,042 items, 3,372 names, from 83 notices under 43 orders), joined to the notice's
rate for those companies in `deposit_rates_for_case.sql`; counts checked by hand on threaded rod from India (14),
rectangular pipe from Mexico (5) and softwood lumber, countervailing (215). The reader now also ties rows to their
country in notices on several countries and no longer reads antidumping tables "adjusted for subsidy offsets" for
the countervailing order: orders with no rate fell from 105 to 50, each with its reason. The worksheet, the
workbook's Deposit rates sheet and dropdown and the brief offer the names, tested to the cent with Absolute Lumber
Products ($10,640.00 and $14,080.00 on $100,000); the SharePoint template has an 11th column, the exporter and
producer chosen (written by the code, never applied to a tenant).
USMCA claims by month and off note 52's lists: Census's monthly files from April 2025 to October 2026 are stored one
per month (`data/census/usmca_monthly/`, the nine of 2025 equal to the April-to-December file they replace, line by
line); the dbt model `usmca_claims_monthly` is incremental by month on the key year, month, partner and code
(delete+insert on DuckDB, merge on Snowflake, through a dispatched macro), tested by building two hand-made months one
after the other, twice, to the same mart as one build; note 52's unconditional lists are the staging model
`stg_note52_lists` and the mart's scope `note52` is each group's trade off them; the diversion and every-origin pages
take the share claimed there for Canada and Mexico instead of half, with Canada's stone and glass worked by hand; and
Terraform adds `RAW.CENSUS_MONTHLY`, its file format and the grants (LOADER inserts, TRANSFORMER selects), covered by
`terraform test`. Never run on Snowflake or applied.
Ad valorem equivalents by 8-digit subheading: `scripts/refresh.py census_units` stores every country's 2025 imports
by 10-digit number with both quantities and their units under the 1,236 subheadings at a rate per unit (Census,
December file); a fourth Spark job, `tariffatlas/spark/unit_values_hts8.py`, adds them up to each subheading and gives
it its own unit value and AVE, rates per barrel, per proof liter and of two amounts included (barrels also from
liters; kilograms and liters without a stated density or strength are listed with that reason), and adds four columns
of averages to `ordinary_rates.csv`. `unit_values_hts8.sql` agrees within 0.01 points on all 10,051 AVEs; three Mexican
subheadings are worked by hand from the Census quantities; the task is the fourth of the Databricks bundle and of the
Terraform job, with its dependency and parameters tested; the country page shows both levels.
CBP's fees on barges, bulk carriers and private craft, and the exemptions of each arrival fee: the barge or bulk
carrier from Canada or Mexico ($152.15 an arrival up to $2,074.83 a year) and the private vessel or aircraft
($38.04 once a calendar year), with every fee of 19 CFR 24.22 now read from Table 1 of CBP Dec. 26-14 stored in
`data/fees/` and tested to the cent. Eighteen exemptions of 19 CFR 24.22 and 7 CFR 354.3 (ferries, passenger aircraft
of 64 seats or fewer, empty railroad cars, tugboats, government craft and the rest), each quoted with its paragraph
and checked word for word against the stored rule texts; an exempt arrival is a line of zero quoting it, and two whose
condition an entry of goods breaks are refused with the rule's words. The form and files take `barge`, `lakes barge`,
`private vessel`, `private aircraft` and `exempt`; a file of three barge arrivals stops at the limit on its 14th
arrival. The workbooks' Fees sheet has the new named inputs and the exemptions, each arrival a 1/0 flag per agency,
and the CBP line the MIN of the limit left for barges and private craft; the brief charts the new lines and its notes
say who pays each and why an exempt line is zero.
Kept shipment versions in a SharePoint document library: `customs/sharepoint.py` publishes a kept version's workbook
and brief through Microsoft Graph (an upload session above 4 MB) with ten library columns, and reads the library back
to mark the versions today's stored schedule changes, by their total and by the recorded changes since their schedule
date. The columns and two views are a PnP provisioning template, `sharepoint/provisioning.xml`, with a column
formatting that colours *Changed since kept*; a test holds the template to the fields written. Credentials come from
four environment variables only, and the shipment page links to the library when its address is set. Tested against
a fake Graph transport; never run against a real tenant.
Event windows before signing and tests that allow for events sharing days: a window of the 10 trading days before
signing, or before the first dated public announcement where a stored document gives one (five actions, each
quoted), beside the signing window; a calendar-time portfolio per industry and a t test whose variance adds the
covariance of events that share days, with shared days counted by `sql/shared_event_days.sql` and by numpy, which
must agree exactly. The three placebo designs run on the same pre-event windows. The page and both CSV files show
the new rows, with Holm and Benjamini-Hochberg over all 48 averages, and say how many events share days.
The APHIS fees left out and CBP's arrival fees on carriers: APHIS's $320.61 an aircraft, $862.54 a Great Lakes or
Cascadia vessel, $3.98 an air and $1.34 a cruise passenger (7 CFR 354.3, fiscal 2027), and CBP's user fees of
19 CFR 24.22 as adjusted by CBP Dec. 26-14 ($604.47 a vessel up to $8,237.06 a year; $7.60 a truck and $11.41 a
railroad car, $138.32 a year once prepaid). The user chooses whether the carrier passes on APHIS's fee, CBP's or both;
a file charges each arrival once. Both workbooks have a Fees sheet of named inputs and a CBP line with the MIN of the
yearly limit left; the brief charts each fee and its notes say who normally pays it.
The remaining section 232 and 301 product lists: the code lists of US notes 31(b) to (j), 37, 38, 39 and 40 (wood,
trucks, truck parts, buses, chips, patented medicines and the 2024 section 301 increases on China) read from the
chapter 99 PDF with each note's narrowing condition and the headings its goods are not subject to (24 lists, 11,214
codes, counts tested against the stored text). Both list marts take them as new heading rows; a pair's stacking
comes from the headings' exceptions and the notes. `int_list_units` takes subheadings from 10-digit lines too. The
Tableau extract gains the facts' list coverage and a `lists` dimension, the Power BI model the `tableau_lists`
dimension, a list slicer and an overlap measure for any picked pair.
The trade DAG run in Docker for the 40 largest partners by 2025 US imports (`TRADE_TOP_N=40`): fetch tasks ordered
by the IMF's figures with `priority_weight`, chosen with `TRADE_PARTNERS` and `TRADE_TOP_N`, run in a one-slot
Airflow pool `comtrade` the image creates, and a `report` task after `shares` that writes `coverage_report.csv`
(each partner's codes over its IMF total, flagged beyond 5%). The run took 1 hour 24 minutes; all 40 came in, 12 of
them after four refused tries. The 31 new partners' country pages, diversion pages and every-origin rows read their
own covered shares and ordinary rates. The Databricks job and its Terraform twin take the partner list as the job
parameter `partners`. The every-origin model's rank correlation with the record went from +0.147 to +0.219 (p =
0.10), still within chance.

The share of Canadian and Mexican imports entered free under USMCA (`usmca_claimed_share`): Census's monthly import
files (the API now wants a key) read by `sources/census.py` into US imports by 6-digit code, program indicator and
rate provision, April to December 2025; a dbt staging model, a seed of Census's rate provision codes and a mart of
the dollars entered free with a USMCA claim per partner and WITS group, on all trade and off each product list on the
split of `int_list_units`, with the share free under rate provision 18 or 19 beside it. dbt tests hold the shares
between 0 and 1 and the claimed dollars below imports; three codes are checked by hand to the dollar; compiled for
Snowflake, kept dated in `data/history/`. The Canada and Mexico scenarios use one share per group in place of the
condition_met range, which was the widest left: Canada's lost sales $11.25 billion ($8.16 to $13.74 billion) instead
of $26.37 billion ($8.84 to $43.04 billion).
A Power BI project over the history star (`powerbi/`): a PBIP whose model is TMDL text over the four Tableau tables,
a dbt date table and the marts `scenario_list_coverage` and `list_pair_overlap`, read from CSV files that
`scripts/warehouse.py` writes (rebuilt exactly in CI) or from Snowflake's MARTS schema by a parameter. Nine many-to-one
relationships onto dbt-tested unique keys; DAX measures for the dollar-weighted covered share, the overhang (blank
unless fully bound), the change in listed duty between two refreshes with the heading behind it, the overlap of two
lists and a What-if scenario duty; a report of three pages; offered as a zip on the What changed page. Tests parse
the TMDL and follow each measure's rule in Python to the app's figures for Canada, Mexico and China by group
within 0.01 points. Never opened in Power BI or connected to Snowflake.
Terraform for the warehouse and the Spark job (`infra/`): the Snowflake database `TARIFF_HISTORY` with schemas
`RAW`, `STAGING` and `MARTS` (the dbt layers, which the snowflake target now builds into), an XSMALL warehouse that
suspends after 60 seconds under a monthly credit monitor, the stage and file formats of `data/`, the roles LOADER,
TRANSFORMER and READER (select and usage on MARTS only), and the Databricks job of the bundle's three tasks on a
cluster sized by variable. Providers pinned and locked, no credential in code; `terraform fmt`, `validate` and
`test` (mocked providers) run in CI, and a Python test holds the names to dbt and the bundle. Never applied.
Two lists at once: the dbt mart `list_pair_overlap` gives, per partner, WITS group and pair of live lists, the
dollars on list A only, on B only and on both, compared unit by unit on the split of `int_list_units`, which
`scenario_list_coverage` now reads too (its committed CSV rebuilt unchanged), with what a good on both pays read from
the two headings' "Except ..." clauses. dbt tests hold the overlap under either list, the three parts to the union and
the shares between 0 and 1; a five-code refresh is checked by hand to the dollar. The country page adds a second list
and charges the stacked rate on the overlap, citing both headings. The dbt project has a Snowflake target: DuckDB-only
SQL behind `adapter.dispatch` macros, the history loaded from a stage with COPY INTO, compiled in CI with dummy
credentials and checked for DuckDB-only functions; never run against Snowflake.
Ad valorem equivalents of the ordinary rates per unit: the Comtrade reader keeps each code's net weight and quantity
with its unit code; `tariffatlas/spark/unit_values.py` gives each subheading of `non_ad_valorem.csv` its unit value
and AVE (per kg from the net weight, per item, dozen or liter only from a quantity in that unit), or the reason there
is none, flags unit values spread over several subheadings, and adds AVE-inclusive simple and weighted averages to
`ordinary_rates.csv`, which Taiwan's scenarios now use. `unit_values.sql` agrees within 0.01 points on all 6,708
lines. The three Spark jobs take `--base` and form a Databricks asset bundle (`databricks.yml`, `resources/`): one job
of three tasks on a job cluster over a Unity Catalog volume, tested by parsing and by running an entry point in local
mode, never deployed.
The trade DAG unattended in Docker: an app image (non-root, pinned requirements, read-only `data/`, a healthcheck
on the home page) and an Airflow image (Airflow, dbt, PySpark, Java 17) whose DAG now ends with the Spark job
(`shares`), started by `docker-compose.yml` with a named volume for the per-call Comtrade cache. The pause and
retry waits come from `TRADE_*` environment variables with the DAG's values as defaults. CI builds both images,
validates the compose file and runs the smoke test against the app container; a test runs the refresh twice over
one cache and checks that the second run asks only for the partner that failed.
The dated history as a Tableau extract: four dbt models (`warehouse/models/marts/tableau/`) give a star schema, a
fact of WITS averages, bound rates and overhang by reporter, partner, group and refresh date with dimensions of
country, product group and refresh (headings added and ended), written into `data/tableau/tariff_history.hyper` with
the Hyper API on every history step; a hand-written workbook with three sheets sits beside it, and the What changed
page links to both. Tests read the extract back against `data/history/` and check the workbook's fields.
A PowerPoint brief of a shipment or a file of shipments (`tariffatlas/customs/deck.py`, python-pptx): a title slide
with the shipment and the schedule's dates, the duty stack as a native bar chart with its table, the rule and
Federal Register document behind each line, the orders and deposit chosen and the rows not read, with speaker notes
on what the figures assume. Tests check its chart and table against the shipment worked example to the cent.
Product-list duties as scenario parts: the code lists of US notes 16(c)(i)-(v), 33(b) and (g) and 20(b), (d), (f) and
(s)(i), behind headings 9903.82.02, 9903.94.01, 9903.94.05 and 9903.88.01, .02, .03 and .15, read from the chapter
99 PDF (10,430 codes, `tariffatlas/sources/list_notes.py`). The dbt mart `scenario_list_coverage` (staging model per
input, WITS groups as a seed; tests that codes are unique per heading, shares lie between 0 and 1 and covered
dollars never exceed imports) gives each partner's dollars and share on each list by group, kept with its date in
`data/history/`. The country page adds one live list as a part of the scenario, on the listed share of each
group only, and cites the heading and its note.
Placebo days matched on each industry's own volatility before the event: a third design in `tariffatlas/placebo.py`
takes, for each candidate and event day and each industry, the standard deviation of the industry's daily returns over
the 60 trading days ending 11 days before the window, cuts each industry's candidate days into deciles of it, and
draws each industry's placebo days from the event's decile for that industry (same seed, 2,000 runs, no overlapping
windows). The measure comes from numpy and from `tariffatlas/sql/pre_event_volatility.sql` in SQLite, which must agree
within 1e-9. Per industry percentiles, empirical p-values and counts passing 5% per run sit under
`volatility_matched` in `data/markets/placebo.json`; the US stocks page and both CSVs show it beside the first two
designs, and the page says which question each design answers.
Placebo days matched to the market move: a second design in `tariffatlas/placebo.py` draws each placebo day from the
candidate days in the same decile of absolute market return over the window as the event day it stands in for
(same seed, 2,000 runs, no overlapping windows). Its percentiles and empirical p-values sit under `matched` in
`data/markets/placebo.json`; the US stocks page and both CSVs show them next to the first design's.
The ordinary US rate of each partner's own goods by product group, from its trade by code: the Spark job splits
each 6-digit code over its 8-digit subheadings and writes the simple and trade-weighted average of their ad valorem
ordinary rates (`data/comtrade/ordinary_rates.csv`), with the trade at specific, compound or other rates counted
apart and each such subheading listed (`non_ad_valorem.csv`); `tariffatlas/sql/ordinary_rates.sql` gives the same
figures in SQLite, within 0.01 points. Taiwan's country scenario (new), diversion page and every-origin row start from
these averages instead of the US MFN average over all origins, and its country page shows them with their source.
Placebo dates for the event study: the refresh keeps the French returns in the ignored cache, draws 2,000 sets of
17 and 9 trading days outside every event window with a fixed seed, runs the same averages and t tests on each and
stores only percentiles, empirical p-values of each average and its t, and how many averages passed 5% per run
(`data/markets/placebo.json`). The US stocks page and the tests CSV show them next to the t, rank and sign tests.
Product-specific rules of origin under USMCA: Annex 4-B read from USTR's Chapter 4 PDF into SQLite (`origin_rule`,
`origin_alternative`, `origin_code`; 1,037 rules, 1,239 of 1,417 ways to qualify read into a shift, allowed and
excepted codes and value-content thresholds, the rest quoted), and Annex 4-A's exclusions typed in as code ranges.
The origin content page takes the good's code and its non-originating materials, applies the rule of the code
with de minimis and the rule's own value test (either, both, or shift only), and quotes the rule on every row.
The deposit rate of each producer and exporter: the final results of each order's three newest reviews and its
order notice, read from the Federal Register into SQLite (`deposit_notice`, `deposit_rate`), with the newest rate
per company by the period it covers (`deposit_rates_for_case.sql`); rates for 802 of 907 orders. The shipment
worksheet lists the case's rates, lets the user choose the company, the exporter and producer pair or All others,
and says when it falls back to the all-others or country-wide rate; the workbook has a Deposit rates sheet, a
dropdown and an INDEX/MATCH lookup feeding the deposit line.
WITS bound rates and the share of duty-free lines: the WITS reader keeps the MFN and applied shares of duty-free
lines by product group, and the bound simple average, the share of bound lines and the MFN average of the same year
for all, manufactured and primary products (`data/wits/bound.csv`, World Bank indicators computed with WITS). A dbt
staging model and the mart `binding_overhang` give bound minus applied per country and group, with a flag where
lines are unbound or the averages are not comparable, and tests that no such group has an overhang; the bound
columns and duty-free shares are in the WITS snapshot. The country page shows the overhang and the map has it as a
sixth measure.
Covered shares for every partner with trade by code, as a PySpark job in local mode
(`tariffatlas/spark/covered_shares.py`): 6-digit trade split over 8-digit subheadings, the lists of notes 50 and 52
joined by prefix, imports, listed and conditional dollars and the covered share per partner and WITS group in
`data/comtrade/covered_shares.csv`, equal to the SQLite query to the dollar. The scenarios, the ranking and both
diversion pages read it for every partner with a row and say when one has none; Taiwan joins the every-origin
scenario and has a diversion page from its imports by code, at the US MFN rate of each group.
US imports by 6-digit code for every partner as an Airflow DAG (`airflow/dags/refresh_trade.py`): one task per
partner with six retries and a doubling wait, the per-call cache so a rerun asks only for what is missing, a merge
that lists the partners that never came in `data/comtrade/gaps.csv` with their reasons, then the manifest and the
dbt history; `scripts/refresh.py comtrade` runs the same steps without Airflow. Comtrade's code for each of 234
partners. Run here for ten partners: Germany, Vietnam, India, Japan, Korea and Taiwan added to Canada, Mexico and
China.
The shipment worksheet and a file of shipments as Excel workbooks with live formulas over named, coloured inputs
(value, ordinary duty, each chapter 99 layer, deposits, fees with the processing fee's MIN and MAX, landed cost,
drawback), a Sources sheet, a SUM totals row and the rows not read; half cents now round up as in Excel.
Other agencies' fees on the shipment worksheet, fiscal 2027: APHIS's inspection fee per vessel arrival, truck
crossing or railroad car (a transponder or prepaid car stops paying once the year's fee is reached), shared once by
the rows of a file on the same arrival; the surcharge on a formal entry filed on paper, added after the processing
fee's cap; and FDA prior notice for food as a step without a fee.
The antidumping and countervailing orders in force (ITA's case list, with the HTS numbers of each scope read from
its Federal Register notice) in SQLite: the shipment worksheet lists the orders on the origin whose scope names a
matching code, with the case number, the order date and a link to the notice, fills in the case, and says that the
written scope decides and that the deposit rate depends on the producer; the drawback table applies a proclamation's
rule for goods under an order with the same lookup.
Dated history of each refresh with dbt on DuckDB (`warehouse/`), kept as CSV in `data/history/`, and the What
changed page between two dates with the Federal Register document behind each new status; a kept shipment version
lists the changes since it was kept. The goods lists of US notes 50 and 52 in SQLite (10,877 entries): a code on a list loses the country-wide duty on the
shipment worksheet, which quotes the note and the entry; lists with a condition, such as USMCA goods of Canada, are
claimed by heading. The scenarios for Canada, Mexico and China take the covered share of each product group from US
imports by code. HTS chapters 1 to 97 in SQLite: the ordinary rate, its unit and the agreement rates looked up by code on the shipment
form and in files, with the 8-digit parent's rate for a 10-digit line and column 2 for Cuba, North Korea, Russia and
Belarus. Recorded US imports by partner, 2022 to 2025, from the IMF. Shipment worksheets, batches, origins, break-even prices, kept versions and worked example. Antidumping and
countervailing deposits, informal entries with the fiscal 2027 fees, first-sale value, and drawback following each
proclamation's quoted rule. Regional value content by four methods under USMCA, KORUS and CAFTA-DR, with a worked
example. Diversion with a duty on the other origins, and every origin under its own duty at once. The optimal tariff,
the terms-of-trade gain, the two-country tariff game and the patience free trade needs when it repeats every year,
under punishments harsher or milder than the optimal tariff, with which of them are credible, with constant
elasticities or straight lines (the slider then ending at the prohibitive tariff, with an Excel table of live
formulas). CES and SMART diversion. Tariff structure, escalation and
effective protection. Exact p-values, rank tests and corrections. Ranking and two-country pages. Map keys.
