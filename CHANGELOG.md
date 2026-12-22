# Changelog

All changes a user would notice. Versions follow [semantic versioning](https://semver.org/).

## [Unreleased]

### Added

- A Scenario page sets duties on several origins at once: rows of country, product group (or all groups) and duty,
  in extra points or as a total rate, starting from each country's live US duty when the duty is left blank. A
  dashboard beside the rows shows the extra duty collected, the US imports lost and the trade diverted to other
  origins, a bar chart of the change by origin and a table by country and group that sorts by any column, with
  sources and dates, from the every-origin page's two-level CES (20 points on China's and 10 on Vietnam's clothing:
  $7.6 billion of imports lost, $3.6 billion diverted, $5.3 billion of extra duty). The rows stay in the address and
  the page works without JavaScript; with it the dashboard redraws as rows change, in both themes and without motion
  under reduced motion. A three-step guide opens on the first visit and can be closed and reopened. The scenario
  exports as an Excel workbook whose impact rows are formulas over the rows. Wrong input (an unknown country, a
  negative or non-numeric duty, more than 30 rows) gets a message naming the row. ([#220])

- The Ask page answers a question about two countries ("Is China's duty on machinery higher than Vietnam's?",
  "Compare Mexico and Canada on steel") in two columns, one per country, with the same figures as the Two countries
  page: country-wide chapter 99 headings and the ordinary US rate for the product group named, or each country's
  rate on US goods when the question asks that, every line with its source and year. A sentence above the columns
  sets the two rates against each other (China 1.05%, Vietnam 0.45%: China's is 0.60 points higher) and says so
  when one has no figure. The columns stack on a phone. A question naming three or more countries is refused with a
  request to ask about two. The first 50 test questions are frozen with their score (37 of 39 answered from an
  expected source) and scored again on every benchmark run; the current set adds 12 two- and three-country
  questions. ([#219])

- Switzerland's bound duties set per 100 kg now have ad valorem equivalents, so its room under the bindings can be
  averaged: the francs per 100 kg over the dollars per 100 kg of US exports to Switzerland under the code, at the
  IMF's 2025 rate, by the WTO's draft guidelines TN/MA/20, with the heading's unit value where Comtrade estimated the
  weight or has none (counted apart, never folded in). The country page has a section with the groups and the largest
  lines, the map's note gives the share of US goods converted (31.01%) and why there is no room over all (bound 0.22%
  against an applied 0.58%), and the Tableau fact and Power BI table carry the share and the room by group (Fuels
  15.61 points). Built as a PySpark job, a Databricks task and its Terraform twin, a Snowflake RAW table, a dbt model
  held to the job within a cent and an Airflow task after `bound_merge`. ([#218])

- The punishment slider of the optimal-tariff page can use straight-line demand and supply instead of constant
  elasticities (a switch, or `shape=lines` in the address without JavaScript). The slider then ends at the
  prohibitive tariff, where trade stops; the chart, redrawn with a short fade (none under reduced motion), marks the
  optimal and prohibitive tariffs, and the page explains why a punishment above the prohibitive tariff changes
  nothing. An Excel export of the table works each row out with live formulas over named inputs. With every
  elasticity 1 and a punishment of twice the optimal tariff, free trade needs d = 0.375, by hand, on the page and in
  the workbook. ([#215])

- The repeated tariff game on the optimal-tariff page takes any punishment from 0% to 300% of the punisher's optimal
  tariff: a slider (keyboard accessible, and a plain form without JavaScript) redraws the smallest discount factor at
  which you and the partner keep free trade, with a line chart of that patience against the size of the punishment,
  in both themes, and a table of the same figures beside it. The page says which part of the curve is credible: a
  punishment above the optimal tariff costs the punisher too (the page gives the dollars a year), so it is not a best
  response and not subgame perfect. With equal sides (elasticities 2 and 4) free trade needs d of 0.549 at the optimal
  tariff, 0.347 at twice it, and cannot be held below half of it. `terms_of_trade.py` also gets straight-line demand and
  supply with a prohibitive duty, for the cases the tests work on paper. ([#207])

- Accumulation and cumulation under KORUS and CAFTA-DR on the origin page: end a material's line with the Party it
  originates in (Korea or the United States under KORUS; the United States, Costa Rica, the Dominican Republic, El
  Salvador, Guatemala, Honduras or Nicaragua under CAFTA-DR) and tick the box, and it counts as originating, with
  KORUS Article 6.5.1 or CAFTA-DR Article 4.5.1 quoted on its row. Under CAFTA-DR a Canadian or Mexican material
  counts only in a good of chapter 62 (Appendix 4.1-B), and the result says the Appendix's footnote dates must be
  checked; a material marked with any other country is refused with a message naming the Parties. The origin
  workbook's Accumulation switch, fixed at 0 for both agreements until now, is live, with a Party column held to the
  agreement's Parties by a list validation; the origin brief gets a slide of the materials counted by cumulation;
  the SharePoint library gets a *Cumulation* column. New worked examples: cotton trousers sewn in Guatemala that fail
  with their Honduran denim uncounted and meet with it counted, and a Korean cable whose build-down content goes from
  40.00% to 65.00%. ([#206])

- The origin page applies USMCA Article 4.11.3: a non-originating material bought from a supplier can end its line
  with the supplier's figures, such as `supplier Mexico 1500` (where the supplier made it, and what its own
  non-originating materials were worth). For a supplier in Canada, Mexico or the United States the work done there
  leaves VNM and only the supplier's non-originating materials stay; a supplier elsewhere changes nothing. The page
  shows each such material's value in VNM before and after, quotes the article on the rows it changes and gives the
  regional value content both ways; the material still takes the tariff-shift test and de minimis at its full value.
  The origin workbook gets a supplier column per material with live formulas that move the value out of VNM, the
  origin brief a slide of VNM before and after with the article in its notes, and the SharePoint library a *Supplier
  costs used* column (Yes or No) to filter the checks that rest on a supplier's figures. A new worked example, a
  boiler part with a shell machined in Mexico, goes from 35.00% (transaction value) and 18.75% (net cost) to 65.00%
  and 56.25%, and meets its rule. ([#204])

- The bound rates by line now cover Switzerland, Australia, Viet Nam and Taiwan (the WTO's Separate Customs
  Territory of Taiwan, Penghu, Kinmen and Matsu): twelve Schedules, 101,312 lines, 38 places, each with the HS
  edition its CTS page names. The map's room on US goods gives Australia 3.78 points and Viet Nam 2.48; Switzerland,
  which binds 6,963 of its 8,476 lines in francs per 100 kg (36% of what it buys from the US), and Taiwan, which has
  no applied rate in WITS, show their bound averages and say why there is no room figure instead of "not read". The
  UK's page now says why its Schedule is still out: its CTS pages have no rows yet. In Airflow each Schedule is its
  own mapped task `bound_schedule`, paced in a one-slot pool `cts` and retried with a doubling wait, and a rerun asks
  only for the Schedules missing; `bound_merge` writes `data/wto/bound_lines.csv` only when all came in and otherwise
  lists the missing ones with their reason in `data/wto/bound_gaps.csv`, leaving the stored lines untouched. ([#203])

- The event study has a fifth placebo design for the pre-event window: the real windows are split into the groups
  that share days (14 groups of 1 to 4 windows), and each group is moved on, after the actions, by its own random
  offset, keeping a draw only if no two moved groups share a day. Every draw keeps the real shared days, so it is as
  fair a comparison as moving the whole set, in far less room. It runs as one more parallel Airflow task
  (`placebo_grouped_forward`) and step of `scripts/refresh.py placebo`, and `sql/moved_window_days.sql` and
  `sql/shared_event_days.sql` now count by group, beside numpy. The US stocks page shows it beside the two sides of
  the shifted design, with how many offsets each group allows, and both CSVs carry its columns. On the returns to 30
  October 2026 no draw fits yet: the groups need 196 trading days and 147 are free, and the page says so, with the
  closest of 10,000 tries (8 of 14 groups still sharing a day). ([#194])

- Biodiesel from Indonesia (C-560-831) and fine denier polyester staple fiber from China (C-570-061) now have
  countervailing deposit rates, read from the order notices already stored. Neither notice prints the country over
  its rows (biodiesel's rows run on under a head naming Argentina; both fiber tables say "from China"), so the rows are
  placed by the order the notice's head lists its case numbers, and only when the title names the countries in the
  same order and no case number or country printed beside the rows says otherwise; when one does, the reader stops
  and the gap says why. PT Musim Mas pays 64.73% ($161,825.00 on $250,000 of biodiesel) and an exporter the fiber order
  does not name pays the all-others 42.66% ($20,732.76 on $48,600), on the shipment page, in its workbook and in its
  brief; before, no countervailing deposit was counted. The same reading corrects three partner orders: Argentina's
  biodiesel order no longer lists Wilmar and PT Musim Mas, India's fiber order pays its own 24.80% for all others
  instead of China's 42.66%, and India's cold-drawn mechanical tubing order gets its 22.40%. Orders with no rate fall
  from 20 to 18. The SharePoint review flags every kept version whose deposit was worked out with no stored rate and
  now has one, and the *Deposit rate* column now says "no stored rate" for such an order (run only against a fake
  Graph transport). ([#193])

- Fix the failing CI on main ([#182]).

- The event study's fourth placebo design (the real pre-event windows moved together by one random offset) now takes
  offsets on both sides: back before the actions, as before, and on after them wherever the whole moved set fits in
  the returns, which now run to 30 October 2026. Each side is its own parallel Airflow task (`placebo_shifted`,
  `placebo_shifted_forward`) and step of `scripts/refresh.py placebo`, the stored file says how many runs each side
  drew, and a new SQL query, `sql/moved_window_days.sql`, checks with numpy that no moved day falls on a real window
  or past the data's end. The US stocks page shows both sides with the share of placebo averages beyond each real
  one. Rerun for the 12 and 49 industries: moved back, the figures are unchanged (pre-event averages below 5%: 1 of
  24 and 4 of 98; mean share of placebo averages beyond the real one 29.5% and 24.3%, about the 25% chance gives);
  moved on, no offset fits for either set yet (56 trading days follow the last real window, and the closest offset
  still puts 19 of the 27 windows on or next to a real one), so that side drew 0 runs and the page says so. ([#184])

- Canada's and Mexico's USMCA claims are now read by 10-digit line in every chapter where note 52's lists name only part
  of a code, not only in the 13 chapters of the section 232 lists. Before, a code split between a listed and an
  unlisted line took its claims as if both lines were claimed at the code's rate: Canada's other chlorides (2827.39)
  off note 52's lists were counted 43.48% claimed, where the lines off the lists were 98.94% claimed. A PySpark job and
  an incremental dbt model sum the claims of all 97 chapters by month and line (held to the 6-digit files to the dollar
  and to each other within a cent), with a Snowflake RAW table, a tenth Databricks task and an Airflow task
  `census_claims_all`. On the country page Canada's Chemicals off note 52's lists go from 92.61% to 92.71% claimed,
  and the central lost sales from $6,554,189,987 to $6,552,201,482 for Canada and from $16,405,883,258 to
  $16,405,758,475 for Mexico (both still shown as $6.55 and $16.41 billion); on the diversion page other origins gain
  $2.40 billion from Canada's duty, not $2.41 billion. ([#183])

- The UK's car quota (9903.94.31, note 33(i)) is now filled with 2026's own Census months, the year its 100,000 and
  25,000 limits are in force, instead of 2025's: January to October 2026 are counted (79,181 cars), and only November
  and December still take 2025's months, marked as stand-ins. No quarter of 2026 has passed its room (Q1 88.46% of
  25,000, Q2 93.64%, Q3 85.93% of 27,885 with Q1's unused cars carried in), so every car is within and the UK's
  transport equipment on the car list pays $493,262,921.05 instead of $703,143,657.52. The country page shows each
  quarter marked actual, part actual or stand-in with its room used and the month the 25% rate starts to bite, and
  the date the figures run to; the Tableau quota fact and the Power BI quota table carry the same mark and date, with
  measures for the share of the year's limit and of a quarter's room used. ([#180])
- The origin page applies the KORUS rule of origin in force on the date of entry. USTR's Annex 4-A still prints the
  old rule of heading 54.08; Proclamation 10053 changed it (Annex VI of USITC Publication 5060) to let woven fabric
  come from cuprammonium rayon yarn of 5403.39, from August 1, 2024 (USTR's notice, 89 FR 54950). The proclamation and
  the notice are stored page by page from the Federal Register API with Annex VI and General Note 33's page, and the
  dbt seeds `fta_rule_amendments` and `fta_rule_amendment_quotes` are tested against them. A dyed cupro fabric woven
  in Korea from Japanese cupro yarn entered on 31 July 2024 fails the printed rule and entered on 1 August 2024 meets
  the amended one; the page says which rule applied and quotes each document with its page, and the origin workbook
  and brief name the rule's source and date. ([#179])
- The origin page can trace a bought-in yarn to its supplier's fiber under KORUS and CAFTA-DR. A supplier block gives
  the yarn's code, where it was spun, and each of its fibers with where it was formed; the yarn's own rule (cotton
  yarn's "from any other chapter", which raw cotton of the same chapter cannot meet) decides whether it is
  originating, and the good's rule counts it so. A material line ending `originating` is still taken on the user's
  word where no supplier is given, and the page says so. Cotton yarn spun in Korea from US cotton is originating and
  the T-shirt knit from it meets its rule; from Indian cotton neither does; stripes of Indian-cotton yarn at 8.00% of
  the body fail KORUS's 7% and pass CAFTA-DR's 10%. The origin workbook gains a Suppliers sheet of formulas and the
  brief a *Bought-in yarns* slide. ([#178])
- A set put up for retail sale on the origin page is now judged on each good's traced origin. Under each good, its
  non-originating materials can be listed on lines starting with `-` (with the weight of the part that decides its
  classification); the page runs the good through the rule of its own code, with de minimis by weight or value and
  KORUS short supply, and counts it as the rule finds it. A good given without materials keeps the origin typed for it
  and is marked typed. CAFTA-DR sets are now tested too, under Article 3.25.9 (10% of the adjusted value of the set),
  stored from USTR's Chapter Three. The Korean scarf and gloves set with the gloves knit from Chinese cotton yarn
  (90.00% of their weight) passes at 9.00% and fails at 11.00% without any origin typed; the CAFTA-DR set whose gloves
  were typed "originating" is found to fail at 14.00%. The workbook's Sets sheet gets one row per good with its traced
  origin as a formula over a new Set materials sheet, the brief's set slide names the goods traced and typed, and
  `scripts/sharepoint_library.py publish-origin` keeps an origin check in the SharePoint library with *Set origin*
  and *Set goods* columns (tested against a fake Graph transport only). ([#177])
- The origin page applies KORUS's short-supply rules (Section XI, Rules 1 to 3 of Annex 4-A) and its rule for goods
  put up in sets for retail sale (Article 4.2.8). A fiber, yarn or fabric can be marked as on the short-supply list
  of Appendix 4-B-1 and the claim confirmed with a tick; the page then checks the Rule for the good's chapter, the
  material's stage, the list and the date of entry, and shows each test. USTR's Appendix prints "No items." on both
  lists, and Annex 4-B ceased to apply on January 1, 2017 (ITA), so every such claim is refused with those words
  quoted: the Korean T-shirt knit from Chinese cotton yarn fails with the tick and without it. A set originates if
  every good in it does or its non-originating goods are worth no more than 10% of its customs value: a scarf and
  gloves set is linked at 9.00% (originates) and 11.00% (does not). The origin workbook gains a Short supply sheet and
  a Sets sheet of live formulas, and the brief a slide for each. ([#169])
- The EU's listed share of US goods is now also read from the US side. US exports of 2025 to each EU member by 8-digit
  Schedule B line come from Census's December export file (60,974 lines, held to Census's 6-digit totals to the
  dollar by a dbt test), and a seed of 557 rows ties the Schedule B lines of the 89 partly listed codes to the EU's
  CN lines, with a reason wherever the digits differ. The mart, the country page, the Tableau fact and a Power BI
  measure give the US-side share, its basis ('CN lines, partner side', 'Schedule B lines, US side' or '6-digit upper
  bound') and the gap in points. Germany's 9001.10: 1.22% listed on the CN side, 100% on the US side, where Schedule B
  has one line for the whole code. All 27 members under G/L/1574: 35.27% partner side, 37.73% US side, 37.77% at 6
  digits. ([#168])
- Bound rates by line now match the 2025 trade even where a WTO Schedule is printed in an older HS edition. Each
  Schedule's edition is read from its CTS page (HS2002 for the EU, Japan and China, HS2007 for India, Mexico and
  Brazil, HS2012 for Canada and Korea), and its codes are walked to HS2022 through the WCO's four correlation tables,
  stored as a dbt seed of 3,244 pairs of old and new codes with the page each is printed on. A split takes the old
  code's bound; a merge of codes bound differently takes the highest, keeps the range and is flagged 'merged, bounds
  differ'. The mart, the country page, the map's note, the Tableau sheet and a Power BI measure give the share of US
  goods matched directly, through the correlation and still unmatched; the unmatched share falls for every Schedule,
  to at most 0.11%. Mexico: unmatched 11.28% to 0.07% (11.21% now through the correlation), trade-weighted bound
  35.10% to 35.25%, room 29.74 points. India: unmatched 5.26% to 0.03%, bound 37.18% to 37.38%, room 31.28 points.
  Korea: unmatched 6.10% to 0.07%, bound 30.03% to 28.29%, room 16.43 to 14.69 points. The Snowflake tables and the
  Power BI and Tableau files were written, never run in those services. ([#167])
- Canada's and Mexico's covered shares are read by 10-digit line in every chapter, no longer split evenly over each
  code's subheadings outside the 13 chapters of the claims. A new refresh step and Airflow task keep the two
  partners' imports by 10-digit line in all 97 chapters for the latest 12 months, from Census's monthly files, and a
  dbt test holds them to the 6-digit files to the dollar. Mexico's unwrought silver is 100% listed (bullion and dore),
  where the even split said 50%; Canada's Stone and Glass covered share falls from 34.54% to 19.04% and Mexico's from
  63.97% to 51.86%, and Canada's central lost sales from $6.60 billion to $6.55 billion. The seven entries of note 52 that name a single 10-digit line and reach the two partners
  ($37.6 million in the 12 months, such as rapeseed for sowing) are now taken out of both the covered share and the
  trade the USMCA claims are read on. The country page states the basis of each group. Snowflake gets a RAW table for
  the new files and the Databricks task the chapters as a parameter (both written, never run there). ([#166])
- The pages have a light and a dark theme. They follow the system setting until the reader picks one with the
  new header button; the choice is kept for later visits and applied before the page is drawn, so it never flashes.
  Colours, spacing, type sizes, radius, shadow and motion are tokens of one stylesheet, and the map and the charts
  take their colours from them: every text colour reaches 4.5:1 contrast on every background and every map colour
  3:1 against the sea in both themes (the old palest map blue was 1.12:1 and now is 3.12:1). Tables scroll inside
  their own box with the header row and first column kept in view, so the shipment worksheet reads on a phone; forms
  stack to one column under 640 pixels and the links fold into a Menu button under 860. Hover, focus, opened details
  and a change of map measure are short transitions, all off under reduced motion. The README screenshots are
  retaken in both themes. ([#165])
- KORUS textile and apparel goods (chapters 50 to 63) are checked against their own rules of origin, from KORUS Annex
  4-A, which the origin page could not apply before. Each rule is read into the same form as the other KORUS rules
  and marked fiber, yarn or fabric forward; a good that fails only because of non-originating fibers or yarns in the
  component that determines its classification still qualifies when they weigh no more than 7% of that component
  (Article 4.2.7), with no non-originating spandex allowed. The page shows each failing yarn's share of the
  component line by line, quotes the article, and has a box for the rule's condition that the good was cut and sewn
  in Korea or the US. Three Korean cotton T-shirts are linked: one that meets the yarn-forward rule, one knit from
  Chinese yarn that fails, and one with Chinese nylon and viscose stripes (4.00% + 2.50% = 6.50%) saved by the 7%
  rule. The origin workbook gains a De minimis sheet whose shares and test are formulas, and the origin brief a de
  minimis slide. Reading "5403.42 through heading 54.08" as one range also adds 54.04 to 54.07 to the exceptions of
  KORUS 96.19. ([#158])
- Bound rates for all 16 product groups, simple and trade-weighted, from the bound duty of every tariff line of eight
  WTO Schedules (the EU's 27 members, Japan, China, India, Canada, Mexico, Korea and Brazil), read from the WTO's
  public Consolidated Tariff Schedules pages. The trade-weighted average weights each line by what the country buys
  from the US; unbound lines and lines bound per unit are counted beside the averages and left out of them. The
  country page has a new table "By product group, from the bound rate of every tariff line", and the map a new
  measure, the room under the bindings on US goods: Mexico 29.59 points, India 31.08, Korea 16.43, China 1.79, Canada
  0.62, Germany 0.26, and none for Japan, whose bound rates on what it buys from the US average below its applied
  ones. A PySpark job is the ninth task of the Databricks bundle and the Terraform job, the Airflow refresh gains the
  task `bound_lines`, Tableau a ninth fact and sheet, and Power BI a table, a report page and the measure "Overhang,
  trade-weighted (points)". ([#157])
- The EU's notified lists are matched to US exports line by line instead of by 6-digit code: each member's 2025
  imports from the US by 8-digit CN line (Eurostat's Comext) show how much of a listed code the printed lines hold,
  and only that part counts. Germany's optical fibres (9001.10) were counted whole although Suppl.2 lists only image
  conductor cables, 1.22% of the code. The map's rate on US goods with the notified duty falls for every EU member:
  Germany 3.74% (was 3.77%), Luxembourg 9.88% (was 10.07%), Romania 3.44% (was 3.84%). The country page shows the
  6-digit share in brackets where it differs, every row of the mart says its basis, the Airflow refresh gains a task
  that fetches the lines, Snowflake a RAW table from Terraform, and the Databricks job an eighth Spark task. ([#156])
- Canada's and Mexico's covered shares are measured by 10-digit line in the 13 chapters where their USMCA claims
  already are: a code's share on note 52's lists is the dollars of its listed lines over all its lines (Census, latest
  12 months) instead of an even split over its subheadings, and each row says which basis it used. Only four codes of
  chapter 90 come out differently (Canada's 9031.80, measuring instruments, is 0.16% listed by line, not 50%), so
  Canada's Miscellaneous covered share goes from 96.57% to 98.47% and Mexico's from 99.06% to 99.71%; Canada's
  central lost sales on the country page go from $6.58 to $6.60 billion and Mexico's from $16.41 to $16.43 billion.
  A new PySpark step is the seventh task of the Databricks bundle and the Terraform job, and Snowflake gains a RAW
  table for its output. ([#155])
- The UK's car quota (9903.94.31, note 33(i)) is filled month by month in order of entry from Census's 2025 monthly
  counts, at most 25,000 vehicles a quarter (unused vehicles carried from the first quarter to the third and from the
  second to the fourth) and 100,000 a year, instead of spreading the year's 100,000 over all 111,723 cars. The first
  quarter brought 46,747 cars, so 21,747 pay 25 although the year stays under 100,000: 81.75% of the cars' dollars
  pay 7.5, not 89.51%, and the UK's transport equipment on the car list pays $703.1 million on the country page,
  not $614.0 million. The fill by month is a new Tableau fact and Power BI table; the Airflow refresh gains a task
  that reads the monthly file, and Snowflake a RAW table from Terraform. ([#153])
- USMCA claims of Canada and Mexico are read line by line for the steel and aluminum derivatives (note 16(c)) and
  the truck parts (note 38): the monthly Census files by 10-digit number now cover the 13 chapters where a section
  232 list names lines of 8 and 10 digits (40, 44, 70, 72 to 76, 83 to 85, 87, 90, 94), each line is marked on or
  off each list, and the claimed share off a list no longer splits a code's claims evenly over its subheadings.
  Mexico's truck parts over the latest 12 months were 77.35% claimed free line by line, against 79.20% by the even
  split. With the truck parts list chosen, Mexico's lost sales on the country page go from $39.30 to $39.22 billion;
  with no list, Mexico's from $16.43 to $16.41 billion and Canada's from $6.56 to $6.58 billion. Tableau and Power BI
  gain the scopes off the steel list and off the truck parts list; the refresh and the Airflow task stop if the lists
  name a line in a chapter not yet read. ([#146])
- Freight by code: each partner and 6-digit code has its own FOB / CIF from Census's import charges by 10-digit line
  (December 2023 and 2025 files, `scripts/refresh.py census_charges`), with the partner's ratio only where Census has
  no line, and the reason. The AVEs by unit value, the ordinary-rate groups, the country page and the coverage report
  use it; Fiji's mineral water carries 0.9170 instead of 0.7227 and its AVE at FOB is 30.38% instead of 38.55%. A new
  PySpark job `freight_by_code` is the sixth task of the Databricks bundle and the Terraform job. ([#144])

- The origin page applies the product-specific rule of the good's code under KORUS and CAFTA-DR, as it does under
  USMCA: 665 KORUS rules (Annex 6-A) and 1,017 CAFTA-DR rules (Annex 4.1), read from USTR's PDFs into a dbt seed
  whose test finds every rule's words in the stored text. Each material is checked for the change and the
  exceptions; de minimis follows each agreement's own article (KORUS 6.6.1, CAFTA-DR 4.6.1, 10% of the adjusted
  value, with the exclusions of Annex 6-B and Annex 4.6; CAFTA-DR textiles by weight under Article 3.25.7 and 3.25.8);
  a rule's value test is scored by build-up and build-down. A Korean electric range is saved by de minimis ($450 of
  $10,000) and a Guatemalan T-shirt of Chinese jersey fabric fails the yarn-forward rule. The workbook's tariff-shift,
  de minimis and value-content formulas and its Sources sheet, and the brief's slides, cover both agreements. ([#143])
- Deposit rates are read for 30 more AD/CVD orders (887 of 907; 20 left, each with its reason): from sentences of
  notices that print no table (Onoda's cement from Japan, 24.27%), from one table of several countries split by the
  country over the rows (Booyoung's brass rod from Korea, 7.45%), and from the final determination an order points
  to. Lists of companies not examined printed without numbers, as exporter and producer pairs (Chen Hui with Kohler
  Motors, 336.61%) or in a footnote are offered by name: 4,133 names from 90 notices, up from 3,372 from 83. The
  shipment page, the workbook's Deposit rates sheet and the brief quote the row or sentence of the notice behind
  each rate and the heading it is printed under. The SharePoint library gains a *Deposit rate* column, which the
  `changed` review rewrites where a kept version was worked out on the all-others rate and the company now has a
  different rate of its own. ([#142])
- The measures partners have notified to the WTO against US goods since 2025 are stored and reach the map: 18
  notices of proposed suspension of concessions (the UK 10, India 4, the EU 3, Japan 1), each with its status quoted
  word for word (all are proposals) and its product list by HS code with the extra rate. A new map measure adds the
  notified duty to WITS's rate on US goods: Germany 2.03% + 1.74 points = 3.77% if applied, Luxembourg 2.28% + 7.79
  points. The country page lists the notices with their status and form sentences and, per product group, the share
  of US goods listed and the points added; the UK, India, Japan and partners with no notice say why nothing is added.
  `scripts/refresh.py wto_notifications` fetches them, Airflow runs it as a task, the dbt mart
  `partner_measures_on_us` matches the lists to US exports by code, Snowflake gets a RAW table from Terraform, and
  Tableau and Power BI carry the notice as a dimension. ([#141])
- The map draws trade-flow lines: a "Trade flows to the US" button (or F) draws a line from each partner to the US,
  as wide as its imports recorded by the IMF in the year chosen (Mexico, the largest in 2025, 14 pixels; China 8.07)
  and coloured by their change since the year compared with (China red at -29.7%, Taiwan and Vietnam blue), with a
  legend and a hover that names the source and the years. Countries with no IMF figure have no line and say why.
  Two fingers zoom and move the map or turn the globe on a touch screen, and M and G switch the measure and the
  globe from the keyboard. Playwright tests that click the map, press its keys, check the flows and pinch run with
  `docker compose run --rm browser-tests` and in CI. ([#134])
- A list taken on a stated condition charges the share that does not meet it at the heading its note pairs it with,
  instead of nothing: an uncertified drone of the UK or the EU at 9903.08.21's 100% (or 9903.08.22's 25% where the
  importer claims the lower and that heading names the code). The UK's drones at 40% certified now pay $1.42 billion
  on transport equipment instead of $88.9 million. Uncertified truck parts still pay nothing more: note 38(j)(ii)
  keeps 9903.74.08's codes off 9903.74.09's list. The UK's cars pay the quota's 7.5% (9903.94.31) on 100,000 of the
  111,723 vehicles Census counts for 2025 and 25% on the rest: $614.0 million on transport equipment instead of $1.64
  billion. The country page shows both parts of a stated list and the cars within and beyond the quota, and its CSV
  carries them; the Power BI model splits the listed duty into a certified and an uncertified part, and the Tableau
  list dimension names each list's paired heading and quota. ([#133])
- Canada's and Mexico's USMCA claimed share is read off the passenger-vehicle and wood lists line by line: Census's
  monthly files are now also stored by 10-digit number in chapters 44, 87 and 94 (`data/census/usmca_monthly_hts10/`,
  `scripts/refresh.py census_monthly_hts10`), so cars that are claimed but pay their own section 232 duty no longer
  pull down the share applied to the trade off the car list. Canada's transport equipment off note 52's lists goes
  from 47.85% claimed to 71.09% over the latest 12 months; Canada's central lost sales on the country page from $8.82
  billion to $6.56 billion, Mexico's from $18.65 billion to $16.43 billion; on the diversion page Canada's loss from
  $8.62 to $6.50 billion; with every origin at once Canada gains $4.63 billion (was $2.58 billion) and Mexico $1.38
  billion (was a loss of $0.49 billion). The three pages say how the share is read, and their CSV exports carry the
  new shares. The Power BI claims measures and the Tableau extract follow. ([#132])
- The origin page tests a passenger vehicle or light truck against the four tests of the USMCA automotive Appendix:
  regional value content of 75% by net cost, the core parts of Table A.1 at 75% each or averaged as one super-core,
  70% originating steel and aluminum among the producer's purchases, and labor value content of 40% (45% for a light
  truck) from purchases at US$16 an hour or more, R&D and IT wages (at most 10 points) and the assembly credit (5).
  Each threshold quotes the stored Appendix. The origin workbook gains an Automotive sheet whose four tests are
  formulas over named inputs, and a new PowerPoint brief of the origin check shows the tests as a chart PowerPoint can
  edit. Four invented vehicles are linked from the page. ([#131])
- The USMCA origin check knows the US lines of the three Party-specific items the rules name but Section C does not
  list: 8483.50.aa (8483.50.40, .60, .90), 8529.90.cc (8529.90.83, .93 and .99, now .98) and 8702.90.bb (8702.90.30
  and .60, now .31 and .61), read from HTSUS General Note 11 and kept in the dbt seed `section_c_supplement` with each
  quote. A material on one of those lines is matched as the item (a flywheel of 8483.50.90 in a press of 8462.10), and
  the page lists every item a rule names with its US lines and where they come from; the workbook's Items and Sources
  sheets say the same. ([#130])
- Textile and apparel goods (chapters 50 to 63, heading 96.19) take USMCA de minimis by weight (Articles 4.12.4,
  6.1.2 and 6.1.3) instead of the note that it was not applied: give the weight of the good or of the component that
  decides its classification, and each material's weight on its line (`0.016 kg` or `16 g`, `elastomeric` for stretch
  yarn). Failing materials up to 10% of that weight are forgiven unless their elastomeric content passes 7%, and each
  result quotes the article. The origin workbook has named weight inputs, weight and elastomeric columns, and a
  formula weight test switched on by `Textile_good`; its Sources sheet quotes Article 6.1. A worked shirt is linked
  from the page. ([#129])
- `coverage_report.csv` flags each partner on its codes at FOB, the customs value the IMF's figure is, instead of
  Comtrade's CIF: at FOB only Serbia (Kosovo), Australia (93.27%, newly flagged) and Samoa (92.15%, newly flagged)
  are more than 5% off, where 57 were at CIF. The CIF share, flag and reason stay beside the FOB ones
  (`share_cif`, `share_with_chapter99_cif`, `flagged_cif`, `reason_cif`; new `fob_to_cif`, `comtrade_fob_usd`,
  `chapter99_fob_usd`, `share_fob`, `share_with_chapter99_fob`), and the new `data/comtrade/valuation_basis.csv` gives
  every partner's FOB / CIF. The ad valorem equivalents by 6-digit code divide by unit values at FOB: each is higher
  by the partner's freight share (Fiji's mineral water 0.3855% instead of 0.2786%; over all 27,370 AVEs the
  trade-weighted average goes from 4.82% to 4.90%). `unit_values.csv` keeps the CIF unit value and AVE beside them,
  `ordinary_rates.csv` and its export on the country page gain `fob_to_cif`, and the country page says which basis
  its AVEs use. ([#122])

- The origin page and workbook follow the 33 US lines of USMCA Section C no longer in the schedule to today's lines
  through four stored USITC change records, so a good or material on today's line (such as a chocolate milk drink
  of 2202.99.10, once 2202.90.10) takes the Party-specific item's rule; the page shows each renumbering with its
  revision and date, and the workbook gains a Concordance sheet that its "Rule applied" cell looks up. ([#121])
- The US stocks page tests the 10 days before each action against a fourth placebo design: the real set of windows
  moved back together by one random offset (1,892 allowed, 2,000 runs), so every run shares the real 51 and 18
  days instead of 5.7 and 1.3. Its percentiles and p-values sit beside the other three designs in the pre-event
  tables; `event-tests.csv` gains `shifted`, `shifted_t`, `shifted_holm` and `shifted_bh` (corrections over the
  pre-event averages) and `event-placebo.csv` a fourth design. Pre-event averages below 5% against the placebo
  averages: 1 of 24 in the 12 industries (unchanged: health and drugs before eased duties, p 0.005 now 0.013), 4 of
  98 in the 49 (was 7); against the placebo t, 0 of 24 (unchanged) and 2 of 98 (was 3); none after Holm or
  Benjamini-Hochberg. The markets DAG has a fourth parallel task, `placebo_shifted`. ([#120])

- `coverage_report.csv` says why each of the 57 partners it flags is above the IMF total instead of "Comtrade and
  the IMF differ": new columns `reason`, `reason_usd` and `unexplained_usd`, and the note in dollars. Comtrade's
  values for US imports are CIF and the IMF's customs value, so for 56 the reason is freight and insurance (Fiji,
  138.2%: $99,478,650 on $259,299,981 of goods); for Serbia it is Kosovo, which Comtrade counts inside Serbia
  ($102,535,262). The bridges for every partner are in `data/comtrade/comtrade_imf_reconciliation.csv`, and the
  Tableau workbook has a waterfall sheet of them, one partner a page. ([#119])

- The country page asks for the share of a stated list's trade that meets its condition (0 to 100%, "Share meeting
  the condition") instead of all or nothing, and charges the rest as off the list; an empty or out-of-range share
  returns the page with a message naming the field. The certified drones of note 43(d) can now be taken with the car
  parts list. Where a good on two lists pays one of the two, a new field chooses the heading the importer claims (the
  higher, as before, the lower, or a named heading): Japan's electric goods vehicles of 8704.60 at a 25% column 1 rate
  owe $0.00 claimed as passenger vehicles instead of $3,382,017.25 as trucks. The analysis CSV gains
  `stated_list_heading`, `condition_share`, `on_any_list_share` and `claimed_heading`. ([#118])
- The shipment worksheet charged both 9903.74.01 and 9903.94.01 on a good entered under both (a $10,000 truck of
  8704.60: $7,500 of duty); it now charges the claimed one ($5,000) and shows the other at $0.00 with Proclamation
  10984's clause. The form takes the heading claimed and the share of the value meeting a stated condition (the
  rest pays the heading it would replace, such as 9903.08.21 for an uncertified drone); the workbook keeps the share as
  an input, and the brief's table states the share and the claim. ([#117])
- The Power BI model has two What-if tables, `Condition share` and `Claimed heading`, read by the list measures. ([#110])

- The country page takes a fourth product list and more ("And list 4", offering only lists that make a stored set).
  Each group is cut into the exclusive parts of the lists chosen (the goods on exactly those lists), each part paying
  the rule of its lists, and a table shows the parts. China's Metals on truck parts, metals, list 3 and car parts pay
  45.46 points of the listed trade, not 46.63 list by list. The analysis CSV has the further lists' headings and the
  share and points on all lists. The Tableau extract has a fifth fact of the parts, and the Power BI model the measure
  "Duty on chosen lists (points)". ([#109])
- Passenger vehicles and wood products are taken out of the country-wide scenarios. They pay their own section 232
  heading, and the country-wide headings leave them out (9903.05.90). The country page charged Japan's country-wide
  duty on all of its transport equipment; it is now charged on the 22.1% off the car list, from Census's 2025 lines by
  10-digit number. Japan's central figures, US imports side: lost sales $18.24 billion (was $26.27 billion), extra
  duty $6.91 billion (was $9.78 billion), and lost sales in Transportation $2.67 billion (was $10.70 billion). Korea's
  lost sales are $14.13 billion (was $21.62 billion), Germany's $16.85 billion (was $20.66 billion), Canada's $8.82
  billion (was $13.67 billion) and Mexico's $18.65 billion (was $27.26 billion). The diversion and every-origin pages
  use the same shares: Canada's diversion page shows -$8.62 billion (was -$13.31 billion), and all US imports in the
  every-origin scenario fall by $185.29 billion (was $212.52 billion). The page says each group's share off the lists, and the analysis CSV
  gains `vehicles_wood_share` and `off_vehicles_wood_charged`. New: `scripts/refresh.py census_hts10`, the dbt mart
  `vehicles_wood_off_lists` (`data/history/vehicles_wood_off_lists.csv`), the Snowflake table `RAW.CENSUS_HTS10` in
  Terraform, and the Airflow task `census_hts10`. ([#108])
- Federal Register documents are stored whole instead of cut at 24,000 characters (21 of 125 were cut), each split
  into its body and its annexes (`data/federal_register/document_parts.jsonl`, 74 annexes in 61 documents; a dbt
  staging model `stg_document_parts`). The question box searches each annex and names it in the source, a status can
  quote an annex (the Brazil section 301 action now quotes note 50 from Annex I), and the metals proclamation's
  drawback has its four conditions instead of two: steel of China no longer gets the 9903.82.02 refund it was shown
  (worked example E: 0.00 instead of 9,290.16). `scripts/refresh.py fedreg_texts` reads the cut texts again. ([#107])
- The ordinary US rate by subheading now counts 684 more lines: rates per metric ton, per kg on the entire contents
  of a can, a rate on copper and lead content (each metal from its own Census line) and the watch rates on the case,
  strap and battery (each part from its own Census line, the movement line counting the watches). China's cheap
  wrist watches of 9102.11.30 pay 9.31% in all, Switzerland's of the same line 1.42%, and Switzerland's
  miscellaneous group averages 1.37% instead of 0.63%. Rates on drained weight or on contents and container stay
  apart with the reason. `unit_values_hts8.csv` and `ordinary_rates.csv` are written again. ([#106])
- The country page takes a third product list after two ("And a third list", `?list3=`): each group's trade is cut
  into seven parts (each list only, each pair only, all three), counted once, each paying the rule of the lists it is
  on, with the analysis CSV gaining the third list's columns. A Chinese steel leaf spring on the metals list, list 3
  and the car parts list pays car parts and list 3 (50 points), not all three (100). The dbt mart
  `list_triple_overlap` (`data/history/list_triple_overlap.csv`) holds the 19 sets of three that name a good in
  common; the Tableau extract gains it as a fourth fact with a sheet, and the Power BI model a table and the measure
  "Duty on three lists (points)" for three lists picked on the list slicer. ([#105])
- The US stocks page and its CSV files offer 12 or 49 industries (`?industries=49`). The 49 come from Ken French's
  49-industry daily file, through both windows, the calendar-time portfolio, the t test adjusted for shared days and
  the three placebo designs, with Holm and Benjamini-Hochberg run over all 196 averages of the 49 (48 for the 12).
  Steel works, machinery and fabricated products are industries of their own instead of parts of manufacturing.
  The markets refresh is an Airflow DAG, `refresh_markets` (fetch, events, the three placebo designs in parallel, a
  check that SQL and numpy count shared days alike), run by the docker compose Airflow image with the returns in a
  `french-cache` volume; `scripts/refresh.py events placebo` runs the same steps without Airflow. ([#98])
- Drawback follows the conditions a proclamation sets on its own duty, each quoted with its document and paragraph:
  (8)(a) to (8)(c) of 2026-16979 on drones and (13)(a) and (13)(b) of 2026-06960 on metals. The heading's refund
  counts only when every condition is met; the app checks orders of the goods' type from any country and the
  origin, and the user ticks the rest on the form. The shipment page and CSV show each condition and whether it is
  met, the Excel drawback line multiplies named 1/0 inputs such as `Drawback_2026_16979_8c`, the PowerPoint brief
  gains a drawback slide when a share exported is given, and the SharePoint library a *Drawback rule* column that
  flags kept versions whose rule has since changed. A metals heading's manufacturing refund that used to count
  without any check (9,290.16 in case E of the worked example) now needs both conditions confirmed. ([#97])
- The diversion and every-origin pages read Canada's and Mexico's USMCA claims off note 52's lists over the latest 12
  months, as the country page does, instead of pooling all 19 months, and show every month pooled and the weighted
  window beside it with the share and the change under each; their CSV downloads carry the same. Canada's CES loss
  on its diversion page is $13.31 billion (was $12.62 billion), Mexico's $25.42 billion (was $23.96 billion). The
  Power BI model gains the monthly claims and the mart `usmca_claimed_share_recent` as tables, measures of the claimed
  share by window and a page of Canada's and Mexico's share by month; its date table now starts in April 2025. ([#96])
- A product list charges each partner the rate of its own heading where the list's note names one: Japan, the EU,
  Korea and Taiwan pay 15% in all on cars and car parts (9903.94.41 to .67) instead of 25 points on top, the UK 10
  points on wood products. The list marts, the Tableau `lists` and Power BI `tableau_lists` dimension (now keyed on
  `rate_key`, 48 rows) and the overlap measure take these rates, and the diversion and every-origin pages take product
  lists, cutting each group into the goods on the list and the rest. ([#95])
- The origin page applies the rule of a USMCA Party-specific tariff item to the good's US line: the table of Annex
  4-B Section C (140 items, 236 US lines) is read from the stored Chapter 4 PDF, so an electric fork-lift truck of
  8427.10.40 takes the rule of 8427.10.aa (which excepts 85.01 motors) instead of the rule of 8427.10, and a material is
  matched on an item's own US lines ("except from tariff item 7321.90.aa" is 7321.90.10, not all of 7321.90).
  Materials can be marked CA, MX or US and counted as originating under accumulation (Article 4.11.2) with a new box.
  The page exports the origin check as an Excel workbook whose tariff-shift, de minimis and regional value content
  tests are formulas over named inputs, with an Accumulation switch and a Sources sheet quoting the rule, the item's
  row of Section C and Articles 4.11 and 4.12. ([#94])
- The EU drones' 15% cap "including any duty rate under Column 1" (heading 9903.08.24) is applied as a line of its
  own on the shipment worksheet, before an addition: MIN(the drone duty without the cap, 15 - column 1), with
  Proclamation 11055's clauses (3) and (4) quoted. A $10,000 German docking-station part (8537.10.91.70, 2.7%) also on
  the car parts list owes $270 + $1,230 + $2,500 = $4,000 of duty, not the $1,500 of the other order. A drone heading
  the cap replaces (9903.08.21 or .22, entered beside it) is listed but no longer charged: the same shipment with
  9903.08.21 entered too owes $4,047.14 with fees, was $14,047.14. The Excel workbook computes the cap with a live MIN
  over named inputs, the PowerPoint brief draws the cap line and quotes its rule, and a kept version in the SharePoint
  library whose total the cap changes is marked Changed when the library is read back. ([#93])
- The drone headings of a country and a certification, 9903.08.23 (UK) and 9903.08.24 (EU, Japan, Korea,
  Switzerland, Liechtenstein, Taiwan), are read from US note 43(d) with the certification as the condition a user
  states: 31 product lists, 11,366 codes. A heading that names "EU" now reaches each member nation in the list marts. ([#86])
- Three more stacking rules a proclamation sets, each quoting its stored Federal Register document: the EU drones' cap
  against the car parts list (`cap, then add`, a new outcome of `list_pair_overlap` with `cap_points` and
  `after_cap_points`), the UK's drones against the car parts list (both add) and passenger vehicles against trucks
  (one of the two: $225.4 million of 8704.60 on both lists pays 25 points, not 50). The Power BI measure "Duty on two
  lists (points)" follows the cap, with the column 1 rate chosen on a new What-if slicer. ([#85])

- Canada's and Mexico's country pages read the share entered free under USMCA over the latest 12 months (November
  2025 to October 2026) and on the trade off note 52's unconditional lists (off the chosen list, or off both lists
  when two are chosen), instead of each group's whole share over all 19 months. Canada's central lost sales are
  $13.67 billion (was $13.08 billion), Mexico's $27.26 billion (was $24.16 billion). A table beside the claims shows
  the lost sales over every month ($12.93 billion for Canada, 76.93% claimed), the latest 12 months ($13.67 billion,
  75.55%) and weighted to recent months with a half-life of six months ($14.40 billion, 74.11%). The analysis CSV
  gains the scope and months of each group's share. New dbt mart `usmca_claimed_share_recent`
  (`data/history/usmca_claimed_share_recent.csv`); the Tableau extract gains the monthly claims as a third fact and
  the workbook a sheet of the claimed share by month. ([#84])
- Footwear, float glass, pencils, buttons, bulbs, pins and ores taxed per kilogram of their metal content now have an
  ad valorem equivalent by subheading, from Census's pairs, square meters, gross, thousands and content kilograms:
  11,100 subheading lines have one (was 10,582). China's footwear averages 13.35% with them, against 10.93% by code;
  Brazil's 6402.99.80 shoes at $9.74 a pair pay $2.85 a pair, 29.24%. The country page shows how much of each group's
  trade each level of averages covers and which one the scenario starts from: the averages by subheading where they
  cover at least as much as those by code, less one point. `ordinary_rates.csv` and its export gain those three
  columns. ([#83])
- Every partner Comtrade has a code for is now stored: the last 65 it had refused (Ukraine, Kenya, Panama, Estonia,
  Cyprus, Cuba and 59 more) are merged, so US imports by code cover 217 partners with trade (154,337 codes, was
  145,199) and gaps.csv lists only the US Virgin Islands, which have no Comtrade code. A refused partner's reason now
  names the batch and the throttle instead of quoting the whole address. Each partner's Comtrade chapter 99
  ("commodities not specified") is stored, and the coverage report fills its chapter 99 columns and says in a note
  whether chapter 99 closes a gap: it closes the gap of 34 of the 42 partners more than 5% short on their codes
  (Singapore, Ireland, the Netherlands, Hong Kong ...), none is short after it, and the 57 still flagged are all
  above the IMF total. Estonia and Cyprus move to their own covered shares (86 partners), which moves the
  every-origin scenario's change in all imports from -$210.98 billion to -$210.97 billion; the model check is
  unchanged (rank correlation -0.148, p = 0.27). The Databricks bundle and its Terraform twin take a partner list as
  the job parameter's default, and docker compose caps dbt's DuckDB at 2,500 MB so the history step fits a 6 GB VM. ([#82])
- The country page offers five more product lists: drones of US note 43 (9903.08.21, 100 points on 16 codes;
  9903.08.22, 25 points on drones without thermal imaging), and, on a stated condition, parts certified for US truck
  production (9903.74.09), intermodal chassis and ship-to-shore cranes (both shown from 10 January 2027). A list on a
  stated condition is charged only when you tick that the goods meet it. Two lists at once now follow a
  proclamation's stacking rule where one is stored: a part on both the truck parts and car parts lists pays one
  25-point duty (Proclamation 10984, clause (12)) instead of 50, so Malta's $5,222,089.50 of brakes on both owe
  $1,305,522.38 instead of $2,611,044.75, and Mexico's $52.21 billion on both owe $13.05 billion instead of $26.11
  billion. Drones with and without thermal imaging pay one of their two duties. The Tableau extract and the Power BI
  model carry the new lists, and Power BI gains a measure of the duty on two lists. ([#81])
- The 23 partners that came in on the retries after those (Andorra, the Cayman Islands, the Cook Islands, Nauru,
  the Holy See and 18 more) are merged, ten of them with trade and 13 with an empty answer: US imports by code now
  cover 154 partners with trade (145,199 codes, was 144,870), gaps.csv lists 66 (65 refused, the US Virgin Islands
  without a code) and the coverage report 154, 40 of them flagged (the Holy See at 94.1%). The Spark jobs write
  ordinary rates for 154 partners (2,093 rows) and 35,891 unit values, 24,748 with an AVE by code and 10,051 by
  subheading; covered shares are unchanged (84 partners). The history marts gain a coverage date, 2026-12-12, on
  which every row of 2026-12-11 is unchanged and the new partners' rows are added. ([#74])
- HOW_IT_WORKS gave 36.48% as the plain average of China's 16 group shares on list 3; that figure averaged the rows
  of two coverage dates. The average of the 16 shares of one date is 41.66% (against 24.17% dollars over dollars). ([#73])
- The 25 partners that came in on the next retries of Comtrade's refused partners (Anguilla, Bhutan, Iran, Mali,
  Niger, the Palestinian territories, Tajikistan and 18 more) are merged: US imports by code now cover 144 partners
  with trade (144,870 codes, was 143,845), gaps.csv lists 89 (88 refused, the US Virgin Islands without a code) and
  the coverage report 144, 39 of them flagged (no chapter 99 figure is stored for the new ones, so they are judged on
  their codes alone). The Spark jobs write ordinary rates for 144 partners (2,024 rows) and 35,836 unit values, 24,722
  with an AVE by code and 10,049 by subheading; covered shares are unchanged (84 partners), since none of the 25 is
  named by a live country-wide heading. ([#72])
- The deposit rate of a company a review did not examine one by one is now offered by name: the appendix of each
  stored final results notice that lists those companies is read (3,042 companies from 83 notices under 43 orders)
  and each name gets the rate that review set for them, not the all-others rate. On the shipment worksheet, the
  workbook's Deposit rates sheet and dropdown and the brief, Absolute Lumber Products now deposits 10.64% and 14.08%
  on lumber ($10,640.00 and $14,080.00 on $100,000; All others was 6.04%), and Canfor's countervailing rate moves from
  12.12% to 14.08%, since the 2024 review lists it. The SharePoint library template gains an 11th column, the exporter
  and producer chosen, so that kept versions can be filtered by company. ([#71])
- Deposit rates are read for 857 of the 907 orders (was 802); the 50 left in `data/adcvd/rate_gaps.csv` each give
  their reason. 21 countervailing orders on China no longer show the China-wide antidumping rate as their rate for
  all others, and rows printed under another country of a notice no longer appear under the wrong order. ([#70])

- The diversion and every-origin pages for Canada and Mexico now count as meeting the USMCA condition each group's
  share of the trade off the unconditional lists of US note 52 that was claimed, instead of half, and name the
  months used; their CSV exports carry the share and the months. Canada's CES loss on its diversion page falls from
  $25.68 billion to $12.62 billion and Mexico's from $40.88 billion to $23.96 billion; with every origin at once
  Canada goes from -$12.09 billion to +$0.84 billion and all US imports from -$231.75 billion to -$210.98 billion.
  The model-against-record check moves from -7.31% and a rank correlation of -0.143 to -6.66% and -0.148. ([#69])
- The USMCA claims now run from April 2025 to October 2026 (Census's monthly files of 2026 were published after all),
  stored one file per month in `data/census/usmca_monthly/`; `scripts/refresh.py census` reads only months not stored
  yet. The nine months of 2025 add up exactly to the April-to-December file they replace. In dbt,
  `usmca_claims_monthly` is incremental by month (unique key year, month, partner, code; delete+insert on DuckDB,
  merge on Snowflake), note 52's unconditional lists are the staging model `stg_note52_lists`, and the mart
  `usmca_claimed_share` gains the scope `note52`. Claims fell through 2026, so the country scenarios' central loss
  moves from $11.25 to $13.08 billion for Canada and from $21.14 to $24.16 billion for Mexico. Terraform adds
  `RAW.CENSUS_MONTHLY`, its file format and the grants on it (LOADER inserts, TRANSFORMER selects); never applied. ([#62])
- The 20 partners that came in when Comtrade's refused partners were asked again are merged: US imports by code now
  cover 119 partners with trade (143,845 codes, was 139,555), gaps.csv lists 114 (113 refused, the US Virgin Islands
  without a code) and the coverage report 119, 25 of them flagged. The Spark jobs write covered shares for 84 partners
  (1,306 rows; Angola, Bahrain and Malta added), ordinary rates for 119 (1,779 rows) and 35,537 unit values, 24,512
  with an AVE by code and 10,033 by subheading. The every-origin comparison is unchanged (30 of 58, -0.143) because
  the three new origins each sold the US less than $5 billion in 2024; the model's total moves from -7.32% to -7.31%.
  The tests that named Bahrain or Malta as a country without trade by code now use Estonia and Cyprus. ([#61])
- Rates per unit now also get an ad valorem equivalent from each 8-digit subheading's own unit value, from the US
  Census Bureau's 2025 imports by 10-digit number with their quantities and units (`scripts/refresh.py census_units`,
  21,431 rows for 179 partners), by a fourth Spark job, `unit_values_hts8.py`, which is also the fourth task of the
  Databricks bundle and of the Terraform job. Rates per barrel, per proof liter and of two amounts are converted:
  10,033 of 35,537 listed lines get an AVE this way ($267.5 billion of trade, $198.0 billion of it fuels per barrel),
  and Mexican crude at 5.25 cents a barrel is 0.085%. `ordinary_rates.csv` and its export gain four columns of
  averages with these AVEs, and the country page shows the AVE by code (6-digit, Comtrade) and by subheading (8-digit,
  Census) side by side, line by line, saying which is which; the scenarios still use the averages by code. ([#60])
- The 59 partners with trade that the run over every partner brought in are merged: US imports by
  code now cover 99 partners (139,555 codes, was 100,922 for 40), gaps.csv lists 134 partners (133 refused by Comtrade,
  the US Virgin Islands without a code) and the coverage report 99, 19 of them flagged. The Spark jobs write covered
  shares for 81 partners (1,267 rows), ordinary rates for 99 (1,500 rows) and 33,558 unit values (23,106 with an AVE),
  and the history and the Tableau extract carry the new partners. The every-origin model against the 2024 to 2025
  record: rank correlation -0.143 (p = 0.28, was +0.219) and 30 of 58 directions right (was 36): the lists take out
  most of the oil of Venezuela, Guyana, Nigeria and Iraq, so the model now has them doing better than all imports, and
  they did worse. ([#59])
- A shipment can bear the arrival fees of a barge or bulk carrier from Canada or Mexico (`barge`, or `lakes barge`
  on the Great Lakes or Cascadia), which pays CBP $152.15 an arrival up to $2,074.83 a year instead of a ship's
  $604.47, and of a private vessel or aircraft, which pays CBP $38.04 once a calendar year. A new choice, "Arrival
  exempt because" (`exempt` in a file), offers the 18 exemptions of 19 CFR 24.22 and 7 CFR 354.3, such as a ferry,
  a passenger aircraft of 64 seats or fewer or an empty railroad car: the exempt fee stays on the worksheet as $0.00
  quoting its rule. Every CBP arrival fee is now read from the stored text of CBP Dec. 26-14. The workbooks add the
  new fees and the exemptions to the Fees sheet and a 1/0 exemption flag per agency to each arrival; the brief
  charts the new lines and its notes say why an exempt line is zero. ([#58])

- A team can keep shipment versions in a SharePoint document library: `scripts/sharepoint_library.py publish` uploads
  a kept version's Excel workbook and PowerPoint brief through Microsoft Graph with library columns for entry date,
  origin, HTS code, total duty and fees, schedule date and the version's id, and `scripts/sharepoint_library.py
  changed` lists the kept files whose total today's stored schedule changes, or that a recorded change since their
  schedule date can move, and marks them in a *Changed since kept* column. `sharepoint/` holds the library's PnP
  provisioning template and the column formatting that colours that column. It needs four `SHAREPOINT_*` environment
  variables and does nothing without them; the shipment page links to the library when its address is set. Never run
  against a real tenant. ([#57])
- The US stocks page adds a window of the 10 trading days before each action's signing, or before the first dated
  announcement a stored document gives (the UK, Japan and China deals and USTR's two section 301 proposals), to
  catch leaks and announcements. Every average is also tested by a calendar-time portfolio and by a t test whose
  variance adds the covariance of events that share days; before signing, 12 of 18 duty-raising and 5 of 9 easing
  actions share days, counted by a SQL query that must agree with numpy. Holm and Benjamini-Hochberg now span 48
  averages, the placebo designs run on the new window too, and both CSV exports (event-tests, event-placebo) and
  events.csv carry the new columns and rows. Nothing passes after correction except one pre-event placebo reading
  the page explains away. ([#50])
- A shipment can bear the arrival fees of a commercial aircraft ($320.61 to APHIS) and of a Great Lakes or Cascadia
  vessel ($862.54 instead of $3,059.61), and CBP's own user fee on the arrival of a vessel ($604.47, at most $8,237.06
  a calendar year, so the 14th arrival pays $378.95 and later ones nothing), a truck ($7.60) or a railroad car
  ($11.41), up to $138.32 a year once prepaid. A new choice, `carrier_fees` (aphis, cbp or both), says which fees the
  carrier passes on; rows of a file on one arrival pay each once. The Excel workbooks gain a Fees sheet with every
  fee as a named input, its payer and its rule, including the air and cruise passenger fees ($3.98 and $1.34) that
  are never charged to an entry; the PowerPoint brief charts the CBP fee and says in its notes who pays each. ([#49])
- Seventeen more product lists can be added to a country scenario: section 232 softwood timber, upholstered
  furniture, kitchen cabinets, medium and heavy trucks, buses, truck parts, semiconductors and patented medicines
  (US notes 37 to 40), and the 2024 section 301 increases on China of US note 31 (solar, electric vehicles and
  syringes, polysilicon and chips, graphite, magnets and batteries, masks, gloves, tungsten). 24 lists, 11,214 codes.
  Where a note narrows its list by a condition (chips' technical bands, branded medicines, wooden cabinets), the page
  quotes it and calls the share an upper bound; three headings whose notes give only a condition are listed, not read. ([#48])
- What a good on two lists pays now also follows the notes' "shall not be subject to" lists: Mexico's $564,203,628 of
  steel springs on both the metals and car-parts lists pay the car-parts duty only (note 33(f)), no longer both. ([#47])
- A product list's dollars now count codes whose subheading is printed only as a 10-digit line: China's trade on
  section 301 list 3 goes from $89.59 billion to $105.88 billion, Mexico's metals share from 56.21% to 57.99%. ([#46])
- The two-lists mart (list_pair_overlap) now sums a group's imports once and walks only the codes either list names,
  instead of joining all 253 pairs of the 23 lists in force to every traded code; the build that ran out of memory in CI
  (12.4 GiB) peaks at 2.8 GB on a laptop and gives the same data/history/list_pair_overlap.csv byte for byte.
  The local dbt profile now caps DuckDB at 6 GB (`TARIFF_WAREHOUSE_MEMORY` to change it), so a model that grows too
  big fails on any machine, not only on the CI runner: the old mart fails under the cap, the current build passes at 3 GB. ([#38])
- The Tableau extract gains a `list_coverage` fact and a `lists` dimension with a fourth sheet; the Power BI model
  gains the `tableau_lists` dimension and a list slicer, and its overlap measure works for any two lists picked. ([#37])
- The 40 partners the US imported most from in 2025 (94.4% of US imports) now have US imports by 6-digit code, up
  from nine: the United Kingdom, France, Italy, Ireland, Thailand, Switzerland, Malaysia, Brazil and 23 others leave
  the coverage assumption. Their country pages, diversion pages and every-origin rows use the share of each product
  group the exemption lists leave to the duty, and their country pages show the ordinary US rate on their own goods
  beside the all-origin average. Their country scenarios' central lost sales, added up, go from $142.72 billion to
  $104.35 billion (Ireland $11.60 to $5.90 billion, Saudi Arabia $3.17 to $0.30 billion, Cambodia $1.86 to $2.35
  billion). The every-origin model against the 2024 to 2025 record: rank correlation +0.219 (p = 0.10, was +0.147)
  and 36 of 58 directions right (was 33). ([#36])
- The trade DAG fetches the largest partners first (by the IMF's 2025 figures), takes `TRADE_TOP_N` beside
  `TRADE_PARTNERS`, runs its fetch tasks in a one-slot Airflow pool `comtrade`, and ends with a `report` task
  writing `data/comtrade/coverage_report.csv`: each partner's codes added up against the IMF's total, flagged when
  more than 5% apart (seven are: Singapore, the Netherlands, Australia, Switzerland, the UK, Ireland, Costa Rica).
  The Databricks job takes the same partner list as the job parameter `partners`. ([#35])
- The Canada and Mexico country pages no longer let the share of trade that meets the USMCA condition of headings
  9903.05.93 and 9903.05.94 run from none to all: each product group uses the share of its US imports entered free
  with a USMCA claim from April to December 2025 (US Census Bureau monthly import files, by 6-digit code, program
  indicator and rate provision), shown in a table with its source beside the share free under rate provision 18 or
  19. Canada's lost sales go from $26.37 billion ($8.84 to $43.04 billion) to $11.25 billion ($8.16 to $13.74
  billion), Mexico's from $43.11 billion to $21.14 billion. With a product list chosen, the share is that of the trade
  off the list. The analysis CSV gains a `usmca_claimed_share` column. The dbt mart behind it is kept as
  `data/history/usmca_claimed_share.csv`; `python scripts/refresh.py census` fetches the data again. ([#34])
- The US stocks page adds a third placebo design: each industry's placebo days come from the same decile of that
  industry's own volatility (standard deviation of daily returns over the 60 trading days ending 11 days before the
  window) as the event day they stand in for, drawn per industry. Its p-values sit beside the first two designs' in
  the tests table, the placebo spread and both CSVs (`volatility`, `volatility_t`, `volatility_holm`; design
  "matched to each industry's own volatility"), stored under `volatility_matched` in `data/markets/placebo.json`,
  and the page says which question each design answers. The measure is also computed by
  `tariffatlas/sql/pre_event_volatility.sql`; the refresh stops if the two differ by more than 1e-9. ([#33])
- The What changed page offers the history as a Power BI project too (`powerbi/`, a PBIP saved as text, with the CSV
  files it reads, as one zip): the Tableau star schema, a date table and the product-list marts, with measures for
  the dollar-weighted share of a group on a list, the binding overhang, the change in listed duty between two
  refresh dates with the heading behind it, the overlap of two lists and a What-if scenario duty, and a report of
  three pages. `scripts/warehouse.py` now also writes `data/powerbi/*.csv`. It has not been opened in Power BI. ([#26])
- `infra/` holds Terraform that creates the Snowflake database, schemas, warehouse, credit monitor, stage and roles
  the dbt snowflake target uses, and the Databricks job of the three Spark tasks. The dbt snowflake target now builds
  staging and marts models in schemas of those names, loads the stored files into `raw`, and defaults its role,
  warehouse, database and schema to the Terraform names. Neither has been applied to a real account. ([#25])
- The country scenario takes a second product list. The goods on both lists are found code by code and counted once,
  and pay the two duties as the two headings' texts combine them (added, for every pair in the stored schedule: 75
  points on metals that are also auto parts or on section 301 list 3); the page gives each group's dollars on the
  first list only, the second only and both, citing both headings, and the analysis CSV export gains six columns.
  The dbt mart behind it is kept as `data/history/list_pair_overlap.csv`. ([#24])
- The dbt project also compiles for Snowflake (`--target snowflake`, credentials from `SNOWFLAKE_*` environment
  variables), with macros that load `data/` and the history from a Snowflake stage with COPY INTO. It has not been run
  against a Snowflake account. ([#23])

- Ordinary rates per unit now have ad valorem equivalents. The country page shows, beside the averages over ad
  valorem lines, simple and trade-weighted averages that include the AVE of each rate per kilogram, item, dozen or
  liter (amount per unit / unit value x 100, plus the percentage of a compound rate), with the source of each pair;
  the list of subheadings at rates per unit gives each its unit value and AVE, marks those whose unit value is
  shared by several subheadings, and says why the others have none. Taiwan's scenarios use the averages with AVE
  (lost sales $5.33 billion instead of $5.36 billion). The partner files of `data/comtrade/partners/` gain each
  code's net weight, quantity and quantity unit, and the ordinary rates CSV export four columns. ([#22])
- `python -m tariffatlas.spark` runs the covered shares, ordinary rates and unit values jobs in order; each job also
  runs alone with `--base DIR`. `databricks.yml` defines the same three as a Databricks job (not deployed). ([#21])

- The app and the trade refresh run in Docker. `docker compose up -d --build` starts the app on port 5000 and
  Airflow on port 8080; triggering `refresh_trade` there fetches every partner, merges, records the history and
  then runs the Spark job of covered shares and ordinary rates (a new last task, `shares`). Comtrade answers are
  kept in a named volume, so a container that stops mid-run asks again only for what is missing. The pause and
  retry waits can be set with `TRADE_PAUSE`, `TRADE_RETRIES`, `TRADE_RETRY_DELAY` and `TRADE_MAX_RETRY_DELAY`
  (unset: 5 s, 6, 120 s, 1,800 s), also for `python scripts/refresh.py comtrade`. `python -m tariffatlas` takes
  `--host`, and `scripts/smoke_test.py --base URL` checks an app that is already running. ([#14])
- The What changed page offers the dated history as a Tableau extract (`tariff_history.hyper`) and workbook
  (`tariff_history.twb`). The extract is a star schema: WITS averages, bound rates, the binding flag and the
  overhang by reporter, partner, product group and refresh date (35,349 rows), with tables of countries, product
  groups and refreshes (headings in the schedule, added and ended on each). The workbook has three sheets: overhang
  by country and group, applied against bound over time, and headings added or ended per refresh.
  `python scripts/refresh.py history` (or `tableau`) writes the extract after recording the history, with the
  Tableau Hyper API (`pip install -r warehouse/requirements.txt`). The workbook has not been opened in Tableau. ([#13])
- The shipment and file-of-shipments pages export a PowerPoint brief (.pptx) for the importer: a title slide with
  the shipment, origin and schedule dates, the duty stack as an editable bar chart beside its table, the rule and
  Federal Register document behind each line, the orders and deposit rate chosen, the rows not read, and speaker
  notes on what the figures assume. Input that cannot be assessed gives the page with its message instead. ([#12])
- Country scenarios can add a product-list duty as a part: section 232 metals (9903.82.02), passenger vehicles
  (9903.94.01) or their parts (9903.94.05), or section 301 lists 1 to 4A on China (9903.88.01, .02, .03, .15).
  Its rate (the heading's, or one typed in) falls only on the share of each product group whose codes are on
  the list, and the page cites the heading and quotes its note. The group table shows the share on the list,
  the list's points and the duty it collects; the analysis CSV has the same columns. The 10,430 codes are read
  from US notes 16, 20 and 33 in the chapter 99 PDF (`python scripts/refresh.py notes`) and matched to US
  imports by code by a new dbt mart, `scenario_list_coverage`, kept dated in `data/history/`. On Germany's
  metals (56.1% on the list) the 50 points lose $2.73 billion of sales kept apart, against $3.50 billion if
  spread over the whole group. ([#11])
- The US stocks page runs a second placebo design: each placebo day is drawn from the candidate days in the same
  tenth of absolute market return over the window as the tariff day it stands in for (same seed, 2,000 runs). Its
  p-values sit next to the first design's in the tests table, the placebo spread and both CSVs (`matched`,
  `matched_t`, `matched_holm`; a `design` column in the placebo CSV), and the page says which design each column
  uses. Tariff days were not stormy for the market as a whole (3 of 26 in the two stormiest tenths), so the result
  barely moves: the same three averages are below 5% and telecom, not durables, is the one left after Holm (0.048). ([#10])
- Taiwan's scenarios now start from the ordinary US rate of the goods it really sells, not the US MFN average over all
  origins: its diversion page, its row in the every-origin scenario and a new country scenario use, per product group,
  the trade-weighted ordinary rate of the 8-digit subheadings of its 2023 US imports by code (0.29% on machinery and
  electronics, against 0.94% over all origins; 0.98% over all its goods, against 2.59%). Its country page shows the
  simple and trade-weighted averages with their source, the share of trade at rates per unit (not averaged) and
  every such subheading, and exports them as CSV. The every-origin model now gives -8.32% for all US imports (it
  was -8.31%) and Taiwan -1.4% (it was -0.8%). The same Spark command writes `data/comtrade/ordinary_rates.csv` and
  `non_ad_valorem.csv` for all nine partners with trade by code. ([#9])
- The US stocks page now runs the event study on placebo dates: 2,000 sets of 17 and 9 random trading days since
  2016 that share no day with any event window (fixed seed), with the same averages and t tests. It shows where each
  real average falls among the placebo averages, an empirical p-value of the average and of its t next to the t,
  rank and sign tests, and how many placebo runs found "significant" averages (61.1% found at least one); a new
  CSV exports the placebo percentiles. `python scripts/refresh.py events placebo` keeps the raw French returns in
  the ignored `.cache/french` and stores only the distribution (`data/markets/placebo.json`). ([#8])
- The event study was refreshed on the French returns through 2026-10-30, which the library has also revised for
  earlier days: the largest t is now 1.84 (it was 2.01) and no average passes 5% by any test before correction.
- The origin content page now applies USMCA's product-specific rule of origin of the good's code. Give the code and
  the non-originating materials, one per line with their code and value: each material is checked for the change of
  chapter, heading or subheading the rule asks for and against its exceptions ("except from heading 38.23"); failing
  materials worth 10% or less of the transaction value or total cost are ignored (de minimis), unless Annex 4-A
  excludes them (imported cream in butter, for example); and the rule's own value test is added as one way among
  others or as a second requirement, as the rule says. Each row quotes the rule's words, and the CSV export adds a
  row per way. The 1,037 rules of Annex 4-B are read from USTR's Chapter 4 PDF (`python scripts/refresh.py usmca`);
  178 of their 1,417 ways to qualify are quoted but not applied, and the page says so.
- The shipment worksheet now offers the cash deposit rate of each producer and exporter under the antidumping and
  countervailing orders it finds, read from the final results of the latest reviews and the order notices in the
  Federal Register (`python scripts/refresh.py rates`): rates for 802 of the 907 orders it can find. Choose the
  company, the exporter and producer pair (China, Vietnam) or "any other producer or exporter"; each company keeps
  its rate from the newest review that names it, and one with no rate of its own gets the all-others or country-wide
  rate, which the worksheet says. On softwood lumber from Canada the antidumping deposit is 17.00% for Canfor, 4.71%
  for West Fraser and 6.04% for all others. A typed rate still wins. Files of shipments take the columns
  `antidumping_company` and `countervailing_company`. The Excel workbook has a Deposit rates sheet, a dropdown of
  the case's companies and a deposit rate that looks the choice up with INDEX and MATCH.
- Country pages show how far the country could raise its tariffs under its WTO bindings: the bound simple average
  minus the MFN simple average of the same year, for all, manufactured and primary products, with the share of
  lines bound. Mexico has 27.75 points of room across all products (34.99% bound, 7.24% applied, 2022), China 2.52 and
  Canada 1.77. Where more than 1 line in 100 is unbound (India: 25.61%) or the bound average is below the applied
  one (the EU, Japan), no figure is given and the page says why. The map has this as a sixth measure, and a
  "bound rates" CSV export is added. The tariff tables and their export now include the MFN and applied shares of
  duty-free lines by product group. The bound rates come from `python scripts/refresh.py bound`
  (`data/wits/bound.csv`); the dbt project models them in the mart `binding_overhang` and dates their changes in the
  WITS history.
- Taiwan, a top-ten US supplier with no WITS tariff table, is now in the every-origin scenario (US imports of $80.3
  billion by code, 2023, without metals; a fall of $0.7 billion) and has its own diversion page, at the US MFN rate
  of each product group. The diversion pages and the every-origin scenario now take each group's covered share from
  trade by code for the nine partners stored, instead of 75% of goods: on the every-origin page US imports change by
  -$263.2 billion instead of -$317.9 billion, and Canada's loss there is $6.9 billion instead of $40.4 billion. The
  covered shares are written to `data/comtrade/covered_shares.csv` by a PySpark job,
  `python -m tariffatlas.spark.covered_shares`, that gives the same dollars as before. A country with no row says
  that it keeps the coverage assumption. The model check now compares 58 origins: rank correlation +0.147 (p = 0.27),
  33 of 58 directions right.
- US imports by 6-digit code are now stored for Germany, Vietnam, India, Japan, Korea and Taiwan as well as Canada,
  Mexico and China, so the scenarios of the first five use the exemption lists instead of the coverage assumption
  (Vietnam's lost sales: about $19.0 billion, range $13.9 to $23.0 billion, where the assumption gave $22.3 billion,
  range $15.3 to $28.6 billion). They are fetched by a new Airflow DAG, `airflow/dags/refresh_trade.py`, with one
  retrying task per partner because Comtrade's free address throttles; `python scripts/refresh.py comtrade` runs the
  same steps without Airflow, and `python scripts/refresh.py partners` stores Comtrade's code for each partner.
  Partners not got are listed in `data/comtrade/gaps.csv` with the reason.
- The one-shipment and many-shipment pages export an Excel workbook (.xlsx) next to the CSV. Every line is a
  formula over coloured input cells with names (Price_paid, Ad_valorem_rate, MPF_floor, MPF_cap, ...): customs
  value from the sale terms, ordinary duty, each chapter 99 heading as points times value, deposits, the processing
  fee as ROUND(MIN(MAX(value x rate, minimum), maximum), 2), the harbor and APHIS fees, landed cost and drawback,
  so changing the value or a rate moves every line. A Sources sheet lists each rule and document. The batch
  workbook has one row per shipment with a SUM totals row, a sheet of chapter 99 layers and a sheet of the rows that
  could not be read, with their reasons.
- Amounts of exactly half a cent now round up, as Excel's ROUND does. Python's rounding of the binary number
  used to round some down: the harbor fee on $26,564 (0.125% = $33.205) was $33.20 and is now $33.21. Ten of
  the 60 synthetic shipments move by one cent, and the sample now owes $433,722.28 in all.
- The shipment worksheet adds the fees beyond the processing and harbor fees. A formal entry filed on paper pays the
  $4.15 surcharge of fiscal 2027 on top of the capped processing fee. When the entry bears its conveyance's APHIS
  inspection fee, the worksheet charges $3,059.61 a vessel arrival, $14.50 a truck crossing or $7.97 a railroad car
  (fiscal 2027), and a truck with a transponder or a prepaid car stops paying once the year's prepaid fee is reached.
  Food gets an FDA prior notice step, with no fee. The form and the shipments file take `filing`, `conveyance`,
  `prepaid`, `crossing` and `food`, and rows of a file that name the same `arrival` pay its fee once.
- Given an HTS code, the shipment worksheet lists the antidumping and countervailing duty orders on the origin whose
  scope names a matching code (907 orders in force, from ITA's case list and the Federal Register notice
  of each order), with the case number, the order date and a link to the notice, and fills in the case number next
  to the deposit rate. The deposit rate is still typed, since it depends on the producer and exporter; the page says
  so, and that the written scope, not the code, decides. The deposit line of the worksheet names the case, the
  shipments file takes `antidumping_case` and `countervailing_case` columns, and the drawback table names the orders
  found. `python scripts/refresh.py adcvd` downloads the orders again.
- Each refresh is kept as dated history in `data/history/` (CSV written by a dbt project on DuckDB in
  `warehouse/`), so an earlier day's schedule is no longer overwritten. A new page, What changed, takes two dates
  and lists chapter 99 headings added, ended, re-rated, with a new status (linked to the Federal Register document
  the status quotes) or naming other countries, and ordinary lines whose rate text changed, with a CSV export. A
  kept shipment version now carries the date of its data and lists the recorded changes since then that can move
  its duty. `python scripts/refresh.py history` records the history again; it needs
  `pip install -r warehouse/requirements.txt`.
- The exemption lists of US notes 50 and 52 to chapter 99 are read (10,877 entries). A shipment whose HTS code is on
  a list no longer pays the country-wide duty the list names, and the worksheet quotes the note and the entry. Lists
  with a condition (civil aircraft, pharmaceutical use, named articles, USMCA goods of Canada and Mexico) give a note
  naming the exception heading to claim. `python scripts/refresh.py notes` downloads them again.
- The scenarios for Canada, Mexico and China take the share of each product group the duty reaches from US imports by
  6-digit code (UN Comtrade, 2023) matched to those lists, instead of the flat 50% to 100% assumption. A new
  assumption, the share of conditionally excepted trade that meets its condition, runs from none to all.
  `python scripts/refresh.py comtrade` downloads the trade again.
- The shipment form and shipment files take an HTS code (chapters 1 to 97, 2026 HTS Revision 24). The ordinary rate,
  its unit of quantity and the origin's agreement rates are looked up and cited; a 10-digit line takes the rate of
  its 8-digit line, and Cuba, North Korea, Russia and Belarus pay column 2. A typed rate still works and the
  worksheet says which was used. The synthetic sample now gives codes instead of rates.
  `python scripts/refresh.py chapters` downloads the schedule again.

- The README has two new sections: "What I learned", with the figures from this code behind each lesson, and
  "Next steps", the six most useful items from the roadmap.
- A shipments file with a NUL byte in its first line (a binary or UTF-16 file) now gets a message on the page; it
  used to give a server error.
- Empty unnamed columns at the end of each line, as a spreadsheet often saves them, no longer refuse the whole file
  with "The column '' appears twice". A row with a value under a column with no name is listed as not assessed.

## [1.0.0] - 2026-12-03

First release. A local Flask app, started with `python -m tariffatlas`, that puts three public sources on US tariffs
side by side (World Bank WITS averages, the USITC tariff schedule's chapter 99 and the Federal Register notices) with
a source and a retrieval date on every figure, and shows each calculation line by line.

### What it does

- A world map, flat or as a 3D globe, coloured by one of five measures: MFN rate, applied rate, rate on US goods,
  ordinary US rate and extra US country-wide duty. Countries without a figure are hatched and the reason is given.
- Country pages: rates for 16 product groups, the chapter 99 headings that name the country with the Federal Register
  document that supports each status (in force, ended, lapsed), a first-round scenario with uncertainty ranges, and the
  US imports the IMF recorded from the country.
- A shipment worksheet: customs value from the sale terms or a first sale, ordinary duty (percentage, per unit or
  both), chapter 99 duties with the rule that applied, antidumping and countervailing deposits, fees for a formal or
  informal entry at the fiscal 2027 limits, landed cost, drawback following each proclamation's quoted rule, the same
  goods from other origins, and what changed since a kept version.
- Batches of shipments from an uploaded or pasted CSV, with each unreadable row listed with its reason. A synthetic
  sample is included and labelled.
- Regional value content under USMCA, KORUS and CAFTA-DR by each method the agreement allows, with the dollars of room
  or shortfall.
- Diversion by three methods (single elasticity, two-level CES, SMART), and every origin under its own US duty at once.
- The optimal tariff of a large importer, the partner's answer, and the patience free trade needs when the game repeats
  every year.
- Tariff structure (spread, peaks, a restrictiveness index, escalation, effective protection), a ranking of all
  countries and a two-country comparison.
- An event study of 12 US industry portfolios around signed tariff actions, with t, sign and rank tests and Holm and
  Benjamini-Hochberg corrections.
- A US imports page: what the US recorded importing from each partner in two years from 2022 to 2025 (IMF).
- A question box that answers only from the stored sources with a citation on every line (lookups and BM25 search, no
  language model), live news from the Federal Register, USTR and WTO, and a sources page listing every dataset and gap.
- CSV export on every result page. Everything except the News tab works offline.
- `python -m tariffatlas --version` prints the version.

### Measured at this release

From `benchmarks/run.py` and `scripts/results.py` on 2026-12-03 with the stored data:

- The question box answered 37 of 39 answerable questions from an expected source and refused 9 of 11 questions
  outside the sources; no answer line lacked a citation.
- Rates charged on all partners are stored for 186 of 235 countries and territories; every missing figure has a stated
  reason.
- Recorded US imports rose 4.54% from 2024 to 2025 while the every-origin model, run on today's duties, gives -10.03%;
  the rank correlation of predicted and recorded change across 57 origins is -0.018 (p = 0.90).
- The event study on real returns: of 24 averages none is below 5% after either correction.

### Added in the last round before release

- `scripts/screenshots.py` takes the README's screenshots from the running app with headless Chrome; the README
  now also shows the US imports page. The shipment worksheet has an anchor (`#worksheet`).
- `scripts/results.py` prints the README's findings from the stored data, including a check of the every-origin
  model against recorded 2024 to 2025 imports (rank correlation -0.018; 32 of 57 origins in the right direction).
- A "US imports" page shows what the US recorded importing from each partner in two years from 2022 to 2025 (IMF
  trade statistics), with the change and the share of the total, and a CSV export; country pages show the same figures.
