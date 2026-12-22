# Global Tariff Analyzer

[![CI](https://github.com/victorashkar/global-tariff-analyzer/actions/workflows/ci.yml/badge.svg)](https://github.com/victorashkar/global-tariff-analyzer/actions/workflows/ci.yml)

A web app about tariffs, with a world map (2D, or a 3D globe you can turn). Click a country to see the tariffs it
charges, the US tariffs on it, and an estimate of first-round effects. Enter a shipment, or load a file of shipments, to
see the duty owed step by step. Every figure carries its source, its period and the date it was retrieved. Where a figure
could not be fetched, the app says so and gives the reason.

This is a personal learning project. It is analysis with stated assumptions, not a forecast, not legal advice and not
investment advice. It contains no employer's work or data.

![The map coloured by MFN rate, light theme](docs/screenshots/map.png)
![The same map in the dark theme](docs/screenshots/map_dark.png)

The pages come in a light and a dark theme. They follow the computer's setting until the reader picks one with the
button in the header, and the choice is kept for the next visit.

## Problem

Since January 2025 the US has added, changed and ended extra import duties many times. Two kinds of people need to
keep up with them:

- A trade-compliance analyst or customs broker asks: what does this shipment from China owe today, and under which
  rule is each dollar charged?
- A business or economics student asks: if one country's duty rose, where would US buyers turn, and did the duties
  of 2025 change where the US bought?

Answering either means reconciling three public sources that do not agree. Tariff averages (World Bank WITS) are a
year or more old and leave the extra US duties out. The US tariff schedule (HTS chapter 99) still prints duties that
have ended. Only the Federal Register notices say which ones still run. Reading them side by side by hand is slow and
easy to get wrong, and a rate quoted without its source and date cannot be checked against them. This project puts
the three together, attaches a source and a date to every figure, and shows each calculation line by line so it can be
checked. It does not classify goods, file entries or forecast. The design is in [docs/DESIGN.md](docs/DESIGN.md).

## Approach

Each source is downloaded by a script and stored with its link and date ([docs/DATA.md](docs/DATA.md)). Each US tariff
action gets a status (in force, ended, lapsed) that quotes a stored Federal Register document word for word; a test
checks the quote. Documents are stored whole and split into their body and annexes, so a quote can come from an
annex, named as such, and the question box searches the annexes too. On top of that stored data sit the customs rules a broker applies (customs value, ordinary and
chapter 99 duty, deposits, fees, drawback, regional value content) and the trade models an economist uses
(first-round price effects, three diversion methods, the optimal tariff, an event study). Every result page shows how
it was reached, line by line, and exports it as CSV; the shipment pages also export an Excel workbook whose
lines are live formulas and a PowerPoint brief for the importer. The pages:

- **Map:** eight measures: MFN rate, applied rate, rate on US goods, rate on US goods plus the extra duty the partner
  has notified to the WTO against them, ordinary US rate, extra US country-wide duty, the room a country has
  under its WTO bindings (bound minus applied MFN average), and the same room on what it buys from the US
  (trade-weighted, from the bound rate of every tariff line; 38 places so far). Countries without a figure are
  hatched, with the reason on hover. A "Trade flows to the US" button (or the F key) draws a line from each partner
  to the US from the IMF's recorded imports, the same figures as the US imports page: a line's width is the partner's
  imports in the chosen year (Mexico, the largest in 2025, 14 pixels; a partner with half its imports, 7), and its
  colour the change since the year compared with, in five classes from "fell more than 20%" (red) to "rose more
  than 20%" (blue). China's 2025 line is 8.07 pixels (14 x $308.4 billion / $534.9 billion) and red (-29.7%). The
  31 countries with no IMF figure (the US itself, Puerto Rico, Western Sahara and others) have no line and are
  hatched, and the hover says why. On a touch screen two fingers zoom and move the map or turn the globe.
- **Country page:** rates and the share of duty-free tariff lines for 16 product groups, the bound rates with the
  binding overhang (or the reason there is none, such as unbound lines) and, where the country's WTO Schedule has been
  read line by line, bound rates for all 16 groups, simple and weighted by what it buys from the US, with the
  unbound and per-unit lines counted beside them and the share of US goods matched to a printed line directly,
  through the WCO's HS correlation tables or not at all, the chapter 99 headings that name the country with the document that
  supports each status, a scenario form, uncertainty ranges and CSV exports. For the 86 partners with a covered share
  (the 40 the US imported most from in 2025, Mexico to Ecuador, 94.4% of US imports, and 46 smaller ones) the share of each group the duty reaches is its covered share:
  the exemption lists of US notes 50 and 52 matched to their trade by code by a PySpark job, and the page also shows the
  ordinary US rate on that partner's own goods beside the all-origin average. Other countries say that they use an assumed share.
  Taiwan, which has no WITS table, gets its scenario from its trade by code, at the simple and trade-weighted
  ordinary US rate of the goods it really sells, shown twice: over the ad valorem lines only, and with the rates per
  unit turned into ad valorem equivalents from Comtrade's weights and quantities (the scenario uses the second), each
  with its source, and the subheadings at rates per unit listed with their AVE or the reason there is none. For every partner with trade by code the scenario can also add a live product-list duty
  (section 232 metals, passenger vehicles or their parts, softwood timber, upholstered furniture, kitchen cabinets,
  trucks, truck parts, buses, advanced chips or patented medicines; section 301 lists 1 to 4A on China and the eight
  2024 increases of US note 31) as a part of the scenario: its rate
  falls only on the share of each group whose codes are on the list, from a dbt mart, and the page cites the heading
  and its note, and quotes the note's condition where it narrows the list. A second list can be added: the goods on
  both lists, found code by code by a second dbt mart, are counted once and pay the two duties as the headings and
  their notes combine them, citing both (a steel car part pays the car-parts duty only, because note 33(f) says so).
- **One shipment:** the ordinary rate looked up by HTS code from the stored schedule (or typed), customs value from
  the sale terms or a first sale, ordinary duty (percentage, per unit or both),
  chapter 99 duties with the rule that applied (a code on an exemption list of US note 50 or 52 drops the
  country-wide duty, and the worksheet quotes the note and the list entry; a cap such as the EU drones' 15%
  "including any duty rate under Column 1" (9903.08.24) is a line of its own, MIN(the drone duty without the cap,
  15 - column 1), applied before an addition the proclamation puts after it, with the clause quoted), the
  antidumping and countervailing
  orders on the origin whose scope names the code (case number, order date, a link to the notice; the case is
  filled in), each producer's and exporter's cash deposit rate under that case from the latest review results or
  the order, to choose from, including the companies a review did not examine one by one, by name from its appendix
  (numbered, unnumbered, exporter and producer pairs, or a footnote), at the rate it set for them (a company with
  none of its own gets the all-others rate, and the worksheet says so), each with the row or sentence of the notice
  it was read from and the heading it is printed under,
  fees for a formal or informal
  entry (with the surcharge on a formal entry filed on paper), the arrival fees of the vessel (a lower APHIS fee for
  Great Lakes and Cascadia trips), barge or bulk carrier from Canada or Mexico, aircraft, truck, railroad car or
  private boat or plane when the carrier passes them on: APHIS's inspection fee, CBP's user fee up to its yearly
  limit, or both, with an arrival the rules exempt (a ferry, a small passenger aircraft, an empty railroad car and
  the others they list) shown as a line of zero that quotes the rule, the FDA prior notice that food needs, landed cost, drawback on goods exported again, the same goods from other origins, and what changed since a
  version you kept: in your inputs, and in the stored schedule since the date of the data it was worked out on.
  Exports a CSV and an Excel workbook (.xlsx, written with openpyxl) in which each line is a formula over named,
  coloured inputs, with a Fees sheet (each APHIS and CBP fee on carriers and passengers as a named input, with who
  pays it and its rule, and each exemption with the rule's words; each arrival has a 1/0 exemption flag per
  agency), a Sources sheet and a Deposit rates sheet: the company cell is a dropdown of the case's
  producers and exporters, and the deposit rate an INDEX/MATCH lookup on case and company; each row says where the
  notice prints its rate (*Printed under*, *Printed as*). Also exports a
  PowerPoint brief (.pptx, written with python-pptx) for an importer who will not read a worksheet: a title slide
  with the shipment, origin and dates of the schedule; the duty stack as a native bar chart PowerPoint can edit
  (ordinary duty, each chapter 99 heading, AD/CVD deposits, each fee) beside a table of the same amounts; the rule
  and Federal Register document behind each line, with links; the orders found and the deposit rate chosen, quoting
  the line of the notice that prints it; and
  speaker notes that say what the figures assume and which arrival fees the carrier normally pays. Input that cannot be assessed gives the page with its message.
- **Many shipments:** upload or paste a CSV with an HTS code or a rate on each row. Rows that name the same
  `arrival` pay its APHIS and CBP fees once, on the first of them. Rows that cannot be read are listed with their reason. A synthetic sample, which gives real codes, is included.
  Exports a CSV, or an Excel workbook with one row of formulas per shipment, a SUM totals row and the rows not read,
  or a PowerPoint brief of the file: each line summed over the shipments as an editable chart, each source once,
  the orders and deposit of each shipment, and the rows not read with their reasons.
- **Origin content:** whether a good's regional value content meets USMCA, KORUS or CAFTA-DR, by each method the
  agreement allows, with the formula and the dollars of room or shortfall. Under USMCA, give the good's HTS code and
  its non-originating materials with their codes: the page applies the product-specific rule of that code from
  Annex 4-B (stored as data: 1,037 rules), checks each material for the change of chapter, heading or subheading
  and the rule's exceptions, forgives failing materials worth 10% or less (de minimis, with Annex 4-A's
  exclusions), and adds the rule's own value test where it asks for one, as an alternative or as an addition.
  Each result row quotes the rule's words. Where the good's US 8-digit line is one the table of Annex 4-B Section C
  gives a Party-specific tariff item (such as 8427.10.aa for 8427.10.40, 140 items read from the PDF), the item's
  rule applies in place of the subheading's, and an item named in an exception is matched on its own US lines.
  The three items the rules name and the table leaves out (8483.50.aa, 8529.90.cc, 8702.90.bb) take their US lines
  from HTSUS General Note 11, quoted in a dbt seed, and the page says for every item a rule names where its lines
  come from. A textile or apparel good (chapters 50 to 63, heading 96.19) takes de minimis by weight instead of by
  value (Articles 4.12.4, 6.1.2 and 6.1.3): failing materials up to 10% of the weight of the good or of the component
  that decides its classification, of which elastomeric content up to 7%, from a weight per material, each result
  quoting the article. A passenger vehicle or light truck, whose heading Section B leaves to the Appendix to Annex
  4-B, is tested against the Appendix's four tests: regional value content of 75% by net cost, the core parts of
  Table A.1 at 75% each or averaged as one super-core (Article 3.9), 70% originating steel and aluminum among the
  producer's purchases, and labor value content of 40% (45% for a light truck) built from purchases at plants paying
  US$16 an hour or more, R&D and IT wages (at most 10 points) and an assembly credit (5); Table A.1 and the
  thresholds are dbt seeds quoting the stored Appendix, read through SQL.
  The 33 US lines of the table no longer in the schedule are followed to today's lines through the stored USITC
  change records (a dbt seed of 49 steps, each quoting its record), so a good on a renumbered line such as
  2202.99.10 (once 2202.90.10) takes the item's rule, and the page shows the path. A
  material marked CA, MX or US counts as originating when accumulation (Article 4.11.2) is ticked, and a
  non-originating material whose line gives its supplier's figures (`supplier Mexico 1500`) counts only the
  supplier's own non-originating materials in VNM when the supplier produced it in Canada, Mexico or the United States
  (Article 4.11.3; value content only, the material still takes the tariff-shift test). Exports a CSV,
  or an Excel workbook of the origin check in which each material's tariff-shift test, de minimis and regional
  value content by both methods are formulas over named inputs, with an Accumulation switch, a Concordance sheet
  that the rule applied is looked up in, named weight inputs and a formula weight test for textile goods, and a
  Sources sheet quoting the rule, the item's row (or General Note 11's passage) and Articles 4.11, 4.12 and, for a
  textile good, 6.1; for a vehicle, an Automotive sheet whose four tests are formulas over named inputs (the
  thresholds that differ for a light truck switch on `Vehicle_type`). A PowerPoint brief of the check (python-pptx)
  draws the four tests as a native bar chart PowerPoint can edit, with a table of the figures, the result and the
  article behind each.
  Under KORUS and CAFTA-DR the page applies the product-specific rule of the good's code the same way, from KORUS
  Annex 6-A (665 rules, 858 ways to qualify) and CAFTA-DR Annex 4.1 (1,017 rules, 1,190 ways), read from USTR's
  PDFs into a dbt seed whose test finds every rule's words in the stored text. De minimis is each agreement's own:
  10% of the adjusted value (KORUS Article 6.6.1, CAFTA-DR Article 4.6.1), with the exclusions of KORUS Annex 6-B
  and CAFTA-DR Annex 4.6, and without USMCA's waiver of the value test (Article 4.12.3). A CAFTA-DR textile or
  apparel good takes de minimis by weight (Article 3.25.7: 10% of the weight of the component that decides its
  classification; Article 3.25.8: no non-originating elastomeric yarn). A KORUS textile or apparel good (chapters 50
  to 63) takes its rule from Annex 4-A (97 rules, 109 ways, read from Section XI into the same seed, each way marked
  fiber, yarn or fabric forward by the stage its exceptions start at) and de minimis by weight from Article 4.2.7:
  the fibers and yarns that fail may weigh no more than 7% of the component that decides the classification, each
  one's share shown on its own line, and no non-originating elastomeric yarn; the page quotes the article and the
  chapter rule of chapters 61 to 63 that weighs that component only, and a box settles the rule's condition that the
  good was cut and sewn in the territory. Three Korean cotton T-shirts are linked: one of Indian raw cotton that meets
  the yarn-forward rule, one knit from Chinese yarn that fails (95% of the body), and one with Chinese nylon and
  viscose stripes, 4.00% + 2.50% = 6.50%, saved by the 7% rule. A rule's value test is scored by the
  build-up and build-down methods (or net cost, for the few KORUS rules that allow it). Two examples are linked on
  the page: a Korean electric range whose heating elements stay in heading 85.16 but are 4.5% of its value, so de
  minimis saves it, and a Guatemalan cotton T-shirt knit from non-originating jersey fabric, which fails the
  yarn-forward rule of 61.09. Accumulation and cumulation: a material marked as originating in a Party (KORUS
  Article 6.5.1: Korea, the United States; CAFTA-DR Article 4.5.1: the United States and the six Central American
  and Caribbean Parties) counts as originating when the box is ticked, with the article quoted on its row; under
  CAFTA-DR Canadian and Mexican materials count only in a good of chapter 62 (Appendix 4.1-B), and the verdict is
  left "meets, if the conditions hold" because the Appendix's footnote dates are not on record; any other country is
  refused with a message naming the Parties. Linked: cotton trousers of 6203.42 sewn in Guatemala that fail with
  Honduran denim uncounted (91.67% of the shell's weight) and meet with it counted, and a Korean cable of 8544.42
  whose build-down content goes from 40.00% to 65.00% (45% asked) when its Korean connectors are marked. The workbook of such a check has the same formulas (tariff shift, de minimis by
  value or weight, build-up and build-down), a live Accumulation switch with a Party column held to the agreement's
  Parties by a list validation, and a Sources sheet quoting the rule and the articles, and for a textile
  good a De minimis sheet whose per-line weight shares, their sum and the test are formulas; the brief gets a slide
  per rule, each material against each way, and for a textile good a slide of the failing fibers and yarns with
  their weights, shares and the de minimis result. KORUS short supply (Section XI's Rules 1 to 3 of Annex 4-A): a
  material line ending `short supply`, with a box ticked that it matches an entry of Appendix 4-B-1 by description
  and HS code, counts as originating only if the good is of a chapter the Rules cover, the material is a stage they
  name, the stored list of the United States carries its code and the good entered before Annex 4-B ceased to apply
  on January 1, 2017. As stored from USTR, both lists print "No items.", so the page refuses every such claim and
  says why, quoting the list, Annex 4-B paragraph 13 and ITA's Office of Textiles and Apparel: the Chinese-yarn
  T-shirt fails with the tick and without it. Goods put up in a set for retail sale (Article 4.2.8) originate if every
  good does or the non-originating goods are worth no more than 10% of the set's customs value; a Korean scarf and
  gloves set is linked at 9.00% (originates) and 11.00% (does not). The workbook gains a Short supply sheet (its
  tests feed the Origin check's "counted as originating") and a Sets sheet, both live formulas over named inputs, and
  the brief a slide for each with its table and speaker notes. Each good of a set (KORUS Article 4.2.8, and CAFTA-DR
  Article 3.25.9, stored from USTR's Chapter Three) can be given with its own materials on lines starting with `-`;
  the page then traces it through the rule of its own code (tariff shift, de minimis by weight or value, short supply)
  instead of taking the origin typed for it, and marks a good given without materials as typed. The same set with
  the gloves knit from Chinese cotton yarn (90.00% of their weight, over the 7% of Article 4.2.7) is found
  non-originating by its rule and passes at 9.00% and fails at 11.00%; under CAFTA-DR the gloves typed "originating"
  by mistake are found non-originating and the set fails at 14.00%. The Sets sheet gets one row per good whose traced
  origin is a formula over a Set materials sheet, the set slide a *Found by* column naming the goods traced and
  typed, and a kept origin check its *Set origin* and *Set goods* columns in SharePoint. A bought-in yarn can be
  traced to its supplier's fiber: a supplier block gives the yarn's code, where it was spun, and each of its fibers
  with where it was formed; the page applies the yarn's own rule (read from the stored rules by SQL: cotton yarn's
  "52.01 through 52.07 from any other chapter" is fiber forward) to the fibers formed outside the Parties, with de
  minimis by weight of the yarn, and counts the yarn in the good's rule as it finds it, in place of an `originating`
  mark on the material's line, which is kept only where no supplier is given and then marked as taken on the user's
  word. A cotton yarn spun in Korea from US cotton is originating and the T-shirt knit from it meets the rule of
  61.09; from Indian cotton it is not, and the shirt fails (95.00% of the body); stripes of such yarn at 8.00% of the
  body fail KORUS's 7% and pass CAFTA-DR's 10%. The workbook gains a Suppliers sheet of formulas the Origin check
  counts each yarn from, and the brief a *Bought-in yarns* slide. The date of entry picks the rule in force: KORUS's
  rule of 54.08, which USTR's Annex 4-A still prints without cuprammonium rayon yarn, was changed by Proclamation 10053
  (Annex VI of USITC Publication 5060) from August 1, 2024 (USTR's notice, 89 FR 54950). A dyed cupro fabric woven in
  Korea from Japanese cupro yarn entered on 31 July 2024 fails the printed rule (100.00% of its weight over 7%) and
  entered on 1 August 2024 meets the amended one; the page shows which rule applied with each document quoted and its
  page, the workbook names the source and date on the Origin check and Sources sheets, and the brief has a *Rule in
  force* slide.
- **Diversion:** where US buyers might go instead, by three methods, with when each is right, and every origin under
  its own US duty at once (Taiwan included, from its imports by code), each reaching the covered share of its goods
  where its trade by code is stored. Taiwan starts from the ordinary rate of its own goods (below).
- **Scenario:** a panel of rows, each a country, a product group (or all) and a duty in extra points or as a total
  rate (blank: the live duty), up to 30, beside a dashboard: the extra duty collected, the US imports lost and the
  trade diverted to other origins, a bar chart of the change by origin and a sortable table by country and group,
  with sources and dates. The same two-level CES as the every-origin page; one row gives the country's diversion
  page at that rate. The rows live in the address and the page works without JavaScript; with it the dashboard
  redraws as rows change. A three-step guide opens on a first visit and can be closed and reopened. Exports an Excel
  workbook whose impact rows are formulas over the rows. [Worked by hand](docs/HOW_IT_WORKS.md#several-duties-at-once-the-scenario-page).
- **Optimal tariff:** the terms-of-trade gain and the deadweight loss of a tariff for a large importer, the tariff
  that maximises their difference, read from the measured pass-through, what happens when the partner answers, and
  how patient both must be for free trade to hold when they meet every year, under a punishment from 0% to 300% of
  the optimal tariff (a slider redraws both sides' patience and a line chart with its table), with the part of the
  curve above the optimal tariff marked as not credible. A switch draws the same with straight-line demand and supply
  instead of constant elasticities: the slider then ends at the prohibitive tariff, where trade stops, the chart marks
  the optimal and prohibitive tariffs, and an Excel export works the table out with live formulas.
- **Tariff structure:** spread, peaks, a restrictiveness index, escalation, and an effective-protection calculator.
- **Ranking and two countries:** every country under its own duty or a shared one, and any two side by side.
- **US stocks:** an event study of 12 or 49 US industry portfolios (the user picks) around 27 signed tariff
  actions, over the signing day
  and the next and over the 10 trading days before signing (or before a dated announcement), with a t test, a
  calendar-time portfolio and a t test adjusted for events that share days, two corrections for testing many
  averages at once (over all 48 averages of the 12, or all 196 of the 49), and the same study on 2,000 sets of random placebo dates to show what luck looks like, once on any
  ordinary days, once on days matched to the market move of the tariff days and once, for each industry, on days
  after weeks as stormy for that industry as those before the tariff days; for the 10 days before signing also on the
  real calendar of windows moved together by one random offset, so the placebo windows share days as the real
  ones do, back before the actions and, where the whole moved set fits in the data, on after them (none fits yet:
  only 56 trading days of returns follow the last real window), with the share of placebo averages beyond each real
  one on each side.
- **Ask:** a question box that answers only from the stored sources and cites each line. It uses lookups and BM25 search.
  A question may name two countries ("Is China's duty on machinery higher than Vietnam's?"); the answer then sets
  both side by side in two columns, from the figures of the Two countries page, and stacks them on a phone. Three or
  more countries are refused.
  There is no language model. An optional one is planned, would be off by default, and is not built.
- **News:** live headlines from the Federal Register, USTR and WTO, with separate live, cached, stale and error states.
- **US imports:** what the US recorded importing from each partner in two years from 2022 to 2025 (IMF), with the
  change and the share of the total. Recorded trade, not a model; country pages show the same figures.
- **What changed:** two dates in, and out come the chapter 99 headings added, ended, re-rated, with a new status
  (linked to the Federal Register document the status quotes) or naming other countries, and the ordinary lines
  whose rate text changed, from the dated history of each refresh. Exports CSV. The page also offers the whole
  history as a Tableau extract (.hyper) with a workbook of six sheets, and as a Power BI project (text files,
  never opened in Power BI) with the CSV files it reads.
- **Sources and gaps:** every dataset, its retrieval date, and every missing table with its reason.

Stubs, named as such in the app: newswires, company statements on tariffs, and the WTO API that needs a key. None is connected.

![A shipment's duty worksheet: value, each duty with its rule, fees and landed cost](docs/screenshots/shipment.png)
![The same worksheet in the dark theme](docs/screenshots/shipment_dark.png)
![The scenario page: two rows in the panel, the impact tiles, the change by origin and the first-visit guide](docs/screenshots/scenario.png)
![The scenario page in the dark theme](docs/screenshots/scenario_dark.png)

### The pages on any screen, light or dark

The stylesheet (`tariffatlas/web/static/style.css`) is a small design system: colour, spacing, type sizes, corner
radius, shadow and motion are CSS custom properties ("tokens"), each colour written once with its light and its dark
value. Nothing else in the stylesheet or the templates writes a colour, and the map (`map.js`) and the SVG charts
take theirs from the same tokens, so a figure reads the same way on both backgrounds. The list is in
[docs/DESIGN.md](docs/DESIGN.md#design-tokens).

- **Theme.** With no choice stored the page follows the system setting (`prefers-color-scheme`). The header button
  stores "light" or "dark" in the browser (`localStorage`); `theme.js` is loaded before the stylesheet and puts the
  stored choice on the page before it is first drawn, so the other theme never flashes.
- **Contrast.** `tests/test_design_tokens.py` works out the WCAG contrast of every text colour on every background
  in both themes (all at least 4.5:1; the lowest is 5.49:1, the link colour on the error box in the light theme) and
  of every map colour against the map's sea (at least 3:1; the palest light step is 3.12:1). The old palest step was
  1.12:1, so a country in the lowest band barely stood out from the sea.
- **Narrow screens.** Every table scrolls inside its own box, with the header row and the first column kept in view,
  so a 40-row duty stack can be read on a phone without the page sliding sideways. The wide result tables (the
  shipment worksheet, the other origins, the orders and deposit rates, the list overlaps, the batch results) keep at
  least 40rem and scroll rather than squeeze their text. Forms stack to one column under 640 pixels, and under 860
  the links fold into a Menu button.
- **Motion.** Hover and focus colours change over 120 ms, opened details and the menu fade in over 200 ms, and the
  map fades while a new measure loads. Under `prefers-reduced-motion` every duration is 0s. The focus ring is a
  3-pixel outline in an amber that keeps 3:1 against both backgrounds.

### Data

| Data | Source | Stored in |
|---|---|---|
| Applied and MFN rates, shares of duty-free lines, imports by product group | World Bank WITS | `data/wits/tariffs.csv` |
| Bound rates (simple mean), share of lines bound, MFN simple mean of the same year | World Bank indicators computed with WITS from the WTO's IDB and CTS | `data/wits/bound.csv` |
| Ordinary US rates, chapters 1 to 97 (26,246 lines) | USITC Harmonized Tariff Schedule | `data/hts/chapters.jsonl` |
| Extra US duties, headings 9903 | USITC Harmonized Tariff Schedule | `data/hts/chapter99.json` |
| Change records of the schedule (lines deleted, added and redesignated, with date and source; 4 editions, 13,161 entries) and the 33 Section C lines followed through them | USITC Harmonized Tariff Schedule | `data/hts/change_records/`, `warehouse/seeds/section_c_concordance.csv` |
| Exemption lists of US notes 50 and 52 (10,877 entries) | USITC HTS, chapter 99 PDF | `data/hts/notes_50_52.txt` |
| KORUS product-specific rules of origin (Annex 6-A Part II, 665 rules; Annex 4-A Section XI, 97 rules of chapters 50 to 63), Article 4.2.7 (textile de minimis), Article 6.6 and Annex 6-B (de minimis); CAFTA-DR Annex 4.1 Part II (1,017 rules), Article 4.6, Annex 4.6 and Article 3.25.7-8 | USTR, KORUS and CAFTA-DR text PDFs | `data/fta_origin/texts.jsonl`, `warehouse/seeds/fta_origin_rules.csv` |
| KORUS rule changes USTR's annex does not print yet (heading 54.08, from August 1, 2024): Proclamation 10053 and USTR's notice of its date page by page, Annex VI of USITC Publication 5060, the page of HTSUS General Note 33 printing the rule today, KORUS Article 4.2.3 to 4.2.5 | Federal Register API, USITC, USTR | `data/fta_origin/amendments.jsonl`, `warehouse/seeds/fta_rule_amendments.csv`, `warehouse/seeds/fta_rule_amendment_quotes.csv` |
| USMCA product-specific rules of origin (Annex 4-B, 1,037 rules), the exceptions to de minimis (Annex 4-A), the table of Party-specific tariff items (Annex 4-B Section C, 140 items) and Articles 4.11 and 4.12 | USTR, USMCA Chapter 4 PDF | `data/usmca/chapter4_annexes.txt`, `data/usmca/annex_4b_section_c.txt`, `data/usmca/articles_4_11_4_12.txt` |
| The US lines of the three Party-specific items Section C leaves out (three passages of General Note 11) | USITC, HTSUS General Notes PDF | `data/usmca/general_note_11_items.txt`, `warehouse/seeds/section_c_supplement.csv` |
| De minimis by weight for textile and apparel goods (Article 6.1, paragraphs 1 to 3) | USTR, USMCA Chapter 6 PDF | `data/usmca/chapter6_article_6_1.txt` |
| The automotive Appendix to Annex 4-B (Articles 1, 3, 6 and 7, Table A.1 of 17 core parts, Table A.2) and its thresholds | USTR, USMCA Chapter 4 PDF | `data/usmca/appendix_automotive.txt`, `warehouse/seeds/automotive_core_parts.csv`, `warehouse/seeds/automotive_thresholds.csv` |
| US imports by 6-digit code from 233 partners (217 with trade), the 40 largest among them, 2023 (154,337 codes), each partner's chapter 99 total, and Comtrade's code for each of 234 partners | UN Comtrade | `data/comtrade` |
| Each partner's chapter 99 ("commodities not specified") from Comtrade, and its codes against the IMF's total: the part of the gap chapter 99 explains, flagged beyond 5% with the reason | the DAG's `chapter_99` and `report` tasks | `data/comtrade/chapter99.csv`, `data/comtrade/coverage_report.csv` |
| Each partner's US imports over all goods in 2023 at CIF and at FOB (one call for every partner) | UN Comtrade | `data/comtrade/totals.csv` |
| Each country's US imports in 2023 and 2025 as general imports and imports for consumption, each at customs value, charges and CIF, with the general imports of HTS chapters 98 and 99 | US Census Bureau, December IMDB files | `data/census/country_totals.csv` |
| What the IMF says about its US series (valuation, overlap, derivation) and Census's definitions of customs value, CIF, general imports, imports for consumption, country of origin, annual revisions and low-value estimates | IMF IMTS data message and codelists; Census Guide to Foreign Trade Statistics | `data/imf/notes.json` |
| From each partner's IMF figure to its Comtrade codes in seven bridges (dbt mart `comtrade_imf_reconciliation`) | computed | `data/comtrade/comtrade_imf_reconciliation.csv` |
| Antidumping and countervailing orders in force and the HTS numbers of their scopes | ITA AD/CVD case list and ITA notices in the Federal Register | `data/adcvd` |
| Cash deposit rates of each producer and exporter under those orders (6,993 rows, 889 orders; read from rate tables, including tables placed by the order of the notice's head, from sentences that state a rate, and from the final determination an order points to), and the 3,803 companies the lists of 90 notices name as not examined one by one | ITA's review results, order notices and final determinations in the Federal Register | `data/adcvd/rate_notices.jsonl`, `data/adcvd/rate_gaps.csv` (the 18 orders not read, each with its reason) |
| US tariff actions and proposals since January 2025 | Federal Register API | `data/federal_register` |
| GDP, goods exports | World Bank indicators | `data/worldbank` |
| US imports by partner, 2022 to 2025 | IMF International Trade in Goods (IMTS) | `data/imf` |
| US imports from Canada and Mexico by 6-digit code, USMCA program indicator and rate provision, one file per month, April 2025 to October 2026 (293,731 rows) | US Census Bureau, monthly U.S. Imports of Merchandise files | `data/census/usmca_monthly/` |
| Covered share of each partner's US imports by product group | computed from the two rows above by a PySpark job | `data/comtrade/covered_shares.csv` |
| Ordinary US rate on each partner's own goods by product group, simple and trade-weighted, without and with the ad valorem equivalents of rates per unit, and the subheadings at rates per unit | computed from the ordinary rates and the trade by code (with its net weights and quantities) by two more PySpark jobs | `data/comtrade/ordinary_rates.csv`, `non_ad_valorem.csv` |
| Unit value and ad valorem equivalent (AVE) of each subheading at a rate per unit, at FOB with the CIF ones beside them, or the reason there is none | computed by the PySpark job `unit_values.py` | `data/comtrade/unit_values.csv` |
| Each partner's FOB / CIF over all goods and the freight between them | the dbt model `int_valuation_basis`, from Comtrade's totals | `data/comtrade/valuation_basis.csv` |
| Every country's US general imports in 2023 and 2025 by 10-digit HTS number at customs value, import charges (freight and insurance to the US port) and CIF value (688,078 lines) | US Census Bureau, December IMDB files | `data/census/charges_hts10.csv` |
| Each partner's own FOB / CIF for each 6-digit code it sells (154,337 codes: 153,683 from Census's lines, 654 on the partner's ratio, with the reason) | computed by the PySpark job `freight_by_code.py` (and the dbt mart `freight_by_code`) | `data/comtrade/freight_by_code.csv` |
| US imports of 2025 by country and 10-digit HTS number, with both quantities and their units, under the 1,236 subheadings at a rate per unit (21,431 rows, 179 partners) | US Census Bureau, December 2025 U.S. Imports of Merchandise file | `data/census/imports_hts10_units.csv` |
| The same AVE from each 8-digit subheading's own unit value in those Census quantities, rates per barrel, proof liter, pair, square meter, gross, thousand and kilogram of a content included, or the reason there is none | computed by the PySpark job `unit_values_hts8.py` | `data/comtrade/unit_values_hts8.csv` |
| Event-study and placebo-date results | computed from the Kenneth R. French data library | `data/markets` |
| Code lists of 31 product-list headings (US notes 16, 20, 31, 33, 37 to 40 and 43 to chapter 99, 11,366 codes), each note's narrowing sentence, the headings its goods are not subject to, and for five of them the condition a user must state | USITC chapter 99 PDF | `data/hts/lists.csv`, `list_codes.csv` |
| Stacking rules a proclamation sets beyond the schedule's text, each with its quoted Federal Register sentence (8 pairs, one of them a cap applied before an addition) | Federal Register documents stored in `data/federal_register/documents.jsonl` | `warehouse/seeds/stacking_rules.csv` |
| The bound duty of every tariff line of twelve WTO Schedules (the EU's, Japan's, China's, India's, Canada's, Mexico's, Korea's, Brazil's, Switzerland's, Australia's, Viet Nam's and Taiwan's; 101,312 lines), the 38 places they bind, US exports of 2025 by 6-digit code to the eleven places not already stored, and the Schedules that did not come in at the last refresh, with the reason (none) | WTO Consolidated Tariff Schedules (public pages of ttd.wto.org; no account) and UN Comtrade | `data/wto/bound_lines.csv`, `bound_places.csv`, `us_exports_bound_hs6.csv`, `bound_gaps.csv` |
| Equivalents in percent of Switzerland's bound duties per 100 kg: the net weight of US exports to Switzerland by code in 2025 with Comtrade's flag for an estimated weight, and francs per dollar (2025 average) | UN Comtrade (public preview, the same answers as the dollars) and the IMF's Exchange Rates dataset (public SDMX API, no key) | `data/wto/us_exports_bound_weights.csv`, `bound_exchange_rates.csv`, `bound_unit_aves.csv` |
| The HS edition each of the twelve Schedules is printed in, quoted from its CTS page | WTO Consolidated Tariff Schedules | `data/wto/bound_editions.csv` |
| The WCO's correlation tables (Table II) from HS2002 to HS2007, 2007 to 2012, 2012 to 2017 and 2017 to 2022, page by page as text, and the 6-digit codes of each edition from HS2002 to HS2022 | World Customs Organization (wcoomd.org) and UN Comtrade's code lists | `data/hs/wco_table_ii.jsonl`, `hs6_codes.csv` |
| One row per pair of old and new 6-digit codes of those tables (3,244 rows), with its relation (1:1, 1:n, n:1, n:n), the codes as printed and the page | read from the stored tables by `tariffatlas/sources/hs_correlation.py` | `warehouse/seeds/hs_correlations.csv` |
| Bound rates by place and WITS group, simple and trade-weighted, with the lines and dollars of each kind and the US dollars matched directly, through the correlation and not at all | computed by the PySpark job `bound_rates.py` | `data/wto/bound_groups.csv` |
| Dated history of the headings, ordinary rates, WITS averages, duty-free shares and bound rates | written from the files above by dbt | `data/history` |
| The same bound rates with WITS's MFN averages, the gaps and the overhangs, dated | the dbt mart `bound_rates_by_group` | `data/history/bound_rates_by_group.csv` |
| Share of each partner's US imports by group on each product list, dated | the dbt mart `scenario_list_coverage` | `data/history/scenario_list_coverage.csv` |
| Dollars on list A only, on list B only and on both, per pair of live lists, partner and group, dated | the dbt mart `list_pair_overlap` | `data/history/list_pair_overlap.csv` |
| Dollars on each of the seven parts of three lists (each only, each pair only, all three), per set of three live lists that name a good in common, partner and group, dated | the dbt mart `list_triple_overlap` | `data/history/list_triple_overlap.csv` |
| Share of Canada's and Mexico's imports by group entered free under USMCA, on all trade, off the unconditional lists of US note 52 and off each product list, dated | the dbt mart `usmca_claimed_share`, over the incremental model `usmca_claims_monthly` | `data/history/usmca_claimed_share.csv` |
| The same share over every month, the latest 12 months and weighted to recent months (half-life 6 months), also off both lists of each pair, with the lowest and highest month of each window, dated | the dbt mart `usmca_claimed_share_recent` | `data/history/usmca_claimed_share_recent.csv` |
| The dated WITS averages, bound rates and overhang, list coverage and the monthly USMCA claims as a Tableau extract (a star schema), and a workbook | written from the history by dbt and the Tableau Hyper API | `data/tableau/tariff_history.hyper`, `tariff_history.twb` |
| The same star schema, its list dimension, the monthly USMCA claims and a date table as CSV, for the Power BI model in `powerbi/` | written from the history by dbt (`scripts/warehouse.py`) | `data/powerbi` |

Links, licences and retrieval dates are in [docs/DATA.md](docs/DATA.md); `data/manifest.json` records the link, date, record count and gaps of each. `data/programs.json` gives each tariff action a
status; a test checks that its quote is in the stored document word for word. Raw French returns (the 12- and 49-industry daily files and the factors) are not stored: a refresh keeps them in the git-ignored `.cache/french`, where the placebo step reads them.

Download everything again (the WITS part takes a while because requests are spaced out):

```
.venv/bin/python scripts/refresh.py
.venv/bin/python scripts/refresh.py hts fedreg     # only some
.venv/bin/python scripts/refresh.py fedreg_texts   # read again whole any Federal Register text stored cut short, and split each into body and annexes
.venv/bin/python scripts/refresh.py bound          # bound rates and binding coverage (9 World Bank series)
.venv/bin/python scripts/refresh.py bound_lines    # the bound duty of every line of twelve WTO Schedules (about 6,170 pages, several hours the first time), their HS editions and US exports to those places, then the Spark job
.venv/bin/python scripts/refresh.py hs_correlation # the WCO's four correlation tables and the code lists of HS2002 to HS2022, then the seed
.venv/bin/python scripts/refresh.py chapters       # HTS chapters 1 to 97, about 5 MB
.venv/bin/python scripts/refresh.py notes          # US notes 50 and 52, from a 14 MB PDF (needs pypdf)
.venv/bin/python scripts/refresh.py partners       # Comtrade's code for each partner
.venv/bin/python scripts/refresh.py comtrade       # US imports by code from every partner; the keyless API throttles, so it is slow
.venv/bin/python scripts/refresh.py census         # US imports from Canada and Mexico by code, program and rate provision, one file per month (only months not stored yet)
.venv/bin/python scripts/refresh.py census_monthly_hts10  # the same months by 10-digit number in the 13 chapters of the car, wood, steel, aluminum and truck lists (same zips)
.venv/bin/python scripts/refresh.py census_hts10_all  # the latest 12 months by 10-digit number in every chapter, for note 52's covered shares by line (same zips)
.venv/bin/python scripts/refresh.py census_exports_sb8  # US exports of 2025 to each EU member by 8-digit Schedule B line and 6-digit code, and the seed of CN lines (the December export file)
.venv/bin/python scripts/refresh.py census_units   # every country's 2025 imports by 10-digit number with quantities and units (the December file)
.venv/bin/python scripts/refresh.py census_hts10   # every country's 2025 imports by 10-digit number in chapters 44, 87 and 94, and their 6-digit totals (same file)
.venv/bin/python scripts/refresh.py adcvd          # AD/CVD orders: one Federal Register search per open case (about 2 hours)
.venv/bin/python scripts/refresh.py rates          # deposit rates of each producer and exporter under those orders (slow)
.venv/bin/python scripts/refresh.py usmca          # USMCA Annexes 4-A and 4-B, from the Chapter 4 PDF (needs pypdf)
.venv/bin/python scripts/refresh.py usmca_texts    # General Note 11's lines for three USMCA items, and Chapter 6's Article 6.1
.venv/bin/python scripts/refresh.py fta_origin     # KORUS Annex 6-A and 4-A and CAFTA-DR Annex 4.1 rules of origin, and their de minimis articles (needs pypdf)
.venv/bin/python scripts/refresh.py fta_amendments # KORUS rule changes: Proclamation 10053, USTR's notice of its date, Annex VI of USITC Pub. 5060 (needs pypdf)
.venv/bin/python scripts/refresh.py history        # only record the stored data in data/history (dbt) and write the Tableau extract
.venv/bin/python scripts/refresh.py tableau        # the same step
```

If a source fails, the stored copy stays and the script says so.

**Dated history (`warehouse/`, `data/history/`).** After the schedule, the Federal Register or WITS is refreshed,
`refresh.py` runs a dbt project on DuckDB, locally and with no account (`pip install -r warehouse/requirements.txt`
first). Staging models read the stored files where they are: chapter 99 headings, `data/programs.json`, chapters
1 to 97, the WITS averages and duty-free shares, and the bound rates. Three dbt snapshots (check strategy) open a new
period for a heading whenever its rate text, points, countries or status change, and likewise for an ordinary line's
rate text and a WITS average, duty-free share or bound rate; each period is dated from `data/manifest.json`, not by
the clock. The model `changes_between` lists what changed between two dates, and the mart `binding_overhang` gives
each country's bound minus applied average by group, with a flag where lines are unbound. The mart
`scenario_list_coverage` joins each product-list heading to the codes its note names (staging models `stg_lists`,
`stg_list_codes`), to each partner's US imports by code (`stg_code_trade`) and to the 8- and 10-digit lines of the
schedule (`stg_tariff_lines`), with the 16 WITS groups as a dbt seed: the dollars and the share of each group the list
really names, per partner, and the rate that partner pays on the list: where a heading the list's note names sets the
list's duty for one partner (`stg_partner_list_rates`: 9903.94.43, Japan's car parts at 15% in all, against
9903.94.05's 25 on top; 17 such pairs of a list and a partner's heading for Japan, the EU, Korea, Taiwan and the UK),
that heading's, else the list heading's, with a dbt test holding one rate per heading and partner. It is kept as
`data/history/scenario_list_coverage.csv` with the date of its inputs, a new date added beside the old ones. The split of a 6-digit code's trade over its subheadings and statistical lines is one
model, `int_list_units`, which the mart `list_pair_overlap` reads as well: for each pair of live lists (300 pairs of
the 25 in force that a scenario can pair), partner and group, the dollars on list A only, on B only and on both, compared unit by unit, and what a
good on both pays as the headings and their notes settle it (both rates added, unless one heading's "Except as
provided in headings ..." names the other or one list's note says its goods "shall not be subject to" the other's
heading; a proclamation's rule from the seed `stacking_rules` comes first, and a cap such as the EU drones' 15%
"including any duty rate under Column 1" is applied before the addition the rule puts after it, `cap, then add`).
Its 2026-12-11 rows number 22,950, 963
of them with trade on both lists; China has $4.97 billion of metals
on both the metals list and section 301 list 3 (both add), Mexico $564,203,628 of steel springs on both the metals
and car-parts lists (car-parts duty only, note 33(f)). `int_list_units` takes a subheading from every 8- or 10-digit
line of the schedule; until December 2026 it took only 8-digit rows and missed the 8,052 subheadings printed as their
single statistical line, which raised China's dollars on list 3 from $89.59 billion to $105.88 billion when fixed. dbt tests check unique and
not-null keys, codes unique per heading and partners unique per code (a generic `unique_together` test), covered
dollars never above the group's imports (a generic `not_above` test), the accepted statuses, rate kinds and binding flags, that shares lie between 0 and 100 and overhangs
are 0 or more (a generic `within_range` test), that no partly bound group has an overhang (a singular test), and (a
custom test) that every period starts before it ends and the periods of one heading never overlap. The snapshots are written to
`data/history/*.csv`, so git keeps the history as text and the app reads it without dbt or DuckDB. To run it alone
and print the changes between two dates:

```
.venv/bin/python scripts/warehouse.py 2026-12-01 2026-12-09
```

The DuckDB file is scratch, rebuilt from the CSV files on every run. CI runs the dbt build and fails if it does not
reproduce the committed history exactly. The dbt tests of `list_pair_overlap` check that the dollars on both lists
never exceed either list's, that A only + B only + both equals the dollars on either list (summed apart, to the
cent), that every share lies between 0 and 1, and that each list's dollars in a pair equal its row in
`scenario_list_coverage`; `tests/test_list_pair_overlap.py` builds a five-code refresh by hand and checks each of
the three amounts to the dollar ([docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md), section 18).

**Three lists at once (`list_triple_overlap`).** A good can sit on three lists: a Chinese steel leaf spring (7320.10)
is on the metals list, section 301 list 3 and the car parts list. The mart takes each set of three live lists whose
three pairs `list_pair_overlap` takes and whose lists name at least one unit in common (19 sets, 1,616 rows over 200
partners on 2026-12-12; a set with no unit in common has an empty part on all three, and its other parts are already
in the one- and two-list marts), and for each partner and group adds up, on the units of `int_list_units`, the dollars
on each list, on each pair and on all three, then takes the overlaps out (A only = A - AB - AC + ABC), so each dollar
sits in one of seven parts. Each pair keeps its rule, now settled once in `int_list_pair_rules` (the seed
`stacking_rules` first, then the headings' exceptions and the notes) and read by both marts; a good on all three pays
the headings no other of the three leaves out, by the rules of their pairs (`all three add`, `two add`, `one only`,
`one of two, plus the third`, `one of the two`, `cap, then add` or `not settled`), each side at the partner's own
heading's rate (`stg_partner_list_rates`). Its DuckDB-only SQL sits behind the dispatched macros, so it compiles for
Snowflake too (never run there). dbt tests hold the seven parts to the dollars on any of the three (summed apart),
each part between 0 and the group's imports, each list's four parts to `scenario_list_coverage`, and every pair of the
three to `list_pair_overlap` (dollars on both, on each side alone, and the rule). `tests/test_list_triple_overlap.py`
builds a five-code refresh and checks the seven parts to the dollar, and China's Metals duty on the three lists by
hand: $1,675, not the $1,725 of charging each list on its own dollars. China's real Metals: $34,288,276 of leaf
springs on all three, paying car parts and list 3 (50 points, not 100); see
[docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md), section 18. The country page takes a third list after two.

**Four lists or more (`list_set_overlap`).** The leaf spring is on a fourth list too, the truck parts list. Rather
than a mart per number of lists, `list_set_overlap` splits any set of lists into its exclusive parts (the goods on
exactly those lists of the set and no other) by bitmask: in number order the lists get 1, 2, 4, 8, ..., a unit's part
is the sum of the numbers of the lists naming it, and n lists have 2^n - 1 parts. A recursive CTE
(`int_list_set_members`) finds every set of live lists that one unit is named by, and every smaller set of them, whose
pairs `int_list_pair_rules` all settle; `int_list_set_parts` folds the pair rules over each part (a list another list
of the part leaves out is not charged; the rest add, or one of a pair, or a cap first; the largest where a pair is not
settled), and the mart `list_set_rates` gives each part's charged lists at the partner's own rate. On 2026-12-12:
66 sets (43 of two lists, 19 of three, 4 of four, all four China's), 11,059 rows over 205 partners; no set of five
qualifies, as the drone lists among the seven units on five lists are taken only on a stated condition. dbt tests
hold the parts to the dollars on any list of the set, each part to at least 0, and the parts of every pair and triple
to `list_pair_overlap` and `list_triple_overlap` within a cent. `tests/test_list_set_overlap.py` builds a five-code
refresh with four lists and checks ten parts to the dollar and the duty by hand: $3,675 on China's trade, not the
$6,375 of charging each list on its own dollars. China's real Metals on the four lists: $34,288,276 of leaf springs on
all four (part 15, 50 points), 45.46 points over the $16,425,452,080.81 on any of them. The PySpark job
`tariffatlas/spark/list_sets.py` writes the same split from the inputs each build exports to `data/list_sets/`, into
`data/list_sets/parts.csv`: the same 11,059 keys, rules and points as dbt, and dollars equal to the cent (246 of
33,177 figures one cent apart, the same products added in another order). The country page takes "And list 4" and
more after three lists, offering only lists that make a stored set, and shows each part with what a good in it pays.

**The uncertified share at its paired heading, and the UK's car quota (`int_condition_pairs`, `int_list_quotas`).**
A list given by a condition no code can show (the certified drones of note 43(d), certified truck parts, chassis,
cranes) is charged on the share of its trade the user states meets the condition. The rest used to pay nothing on
that list. It now pays the heading the note sends it to: note 43(a) makes the drone headings "mutually exclusive",
so an uncertified UK drone is under 9903.08.21 (+ 100) or 9903.08.22 (+ 25), whichever subdivision of note 43(c)
names its code. The seed `condition_pairs` holds one pair per conditional heading with the stored sentence it rests
on; `int_condition_units` applies it unit by unit (a paired heading with a list charges only the units its list
names; where two do, the higher, or the lower when the importer claims it), and `scenario_list_coverage`,
`list_pair_overlap` and `list_set_overlap` carry the dollars the paired heading names and its points. dbt tests hold
every conditional heading to exactly one pair, each quote to the stored chapter 99 text, and the paired and unpaired
dollars to the listed trade within a cent. The UK's drones at 40% certified: $1,422,100,844.80 of duty on its
$2,222,032,570 of transport equipment, against $88,881,302.80 before ($1,422,020,215.15 claiming the lower heading).
Certified truck parts pair with 9903.74.08, but note 38(j)(ii) keeps 9903.74.08's codes off 9903.74.09's list, so no
uncertified truck part is on it: the UK's at 50% pay $1,350,778,693.71 and the other half nothing. The UK's car quota
(9903.94.31, note 33(i): 7.5 on top within 100,000 vehicles a year, 25 beyond) is read from its note into
`data/hts/quotas.csv`, and `scripts/refresh.py census_quota` stores Census's 2025 UK imports of its 12 subheadings
with their quantities (`data/census/quota_lines_hts10.csv`: 32 lines, 111,723 vehicles). `int_list_quotas` takes the
share of the cars' dollars within the quota from the fill below: 100% on 2026's months, so $493,262,921.05 on transport
equipment instead of $1,643,570,034.25 (2025's months alone gave 81.75% and $703,143,657.52).
`tests/test_condition_pairs.py` works all three from the stored files. On Snowflake the two new files load through the
same stage and COPY INTO as the other stored files (`snowflake_stored_files`), compiled with the rest and never run
against Snowflake.

**The UK's car quota filled by quarter (`quota_fill_monthly`).** Note 33(i) also limits the quota to 25,000 vehicles a
quarter (the first quarter's unused vehicles carried to the third, the second's to the fourth), and it fills in order
of entry, so a quarter with more than 25,000 UK cars pays 25 on the excess even if the year stays under 100,000.
`scripts/refresh.py census_quota_monthly` reads the UK's imports of the quota's lines from each 2025 monthly Census file
and takes each month as its file's year to date less the one before (`data/census/quota_monthly_hts10.csv`: 213 lines,
11,254 to 18,901 cars a month; a dbt test holds them line by line to December's year to date). The dbt mart
`quota_fill_monthly` filled the quota month by month with the limits that run from 2026 (on 2025's months; the next
paragraph puts 2026's own in their place): the first quarter's 46,747
cars take 25,000 (all of January, February's first 13,746) and the other three quarters (24,515, 22,570 and 17,891)
fit, so 89,976 cars are within and 21,747 beyond, where the yearly share put 100,000 within; in dollars
$5,895,694,684.12 of $7,211,473,115, 81.75% instead of 89.51%. A dbt test holds every quarter to 25,000 plus what is
carried into it and every year to 100,000; `tariffatlas/quota_fill.py` does the same fill in Python, and
`tests/test_quota_fill.py` works three made-up quarters of 30,000, 20,000 and 40,000 cars by hand (70,000 within,
20,000 beyond, $548,625,000 of duty where the yearly share gives $338,625,000) and holds the mart to it and to the
stored months. On Snowflake the file lands in `RAW.CENSUS_QUOTA_MONTHLY` (below), emptied and copied in again on each
refresh (`dbt run-operation load_census_quota_monthly`; written and compiled, never run against Snowflake). In Airflow
the task `census_quota_monthly` of `refresh_trade` reads the months and builds the mart with its tests before
`history`. Tableau gets an eighth fact, `quota_fill` (12 months), with a sheet of the cars within by month, and Power BI the table `tableau_quota_fill` with the
measures `Quota cars within`, `Quota cars beyond`, `Quota share within (%)` and `Quota duty (USD)`, followed in Python
to the mart and the country page (never opened in Power BI or Tableau Desktop).

**The UK's car quota on its own year (`census_quota_year`).** The limits are in force in 2026, so 2025's months are
only a stand-in. `scripts/refresh.py census_quota_year` reads the same lines from every 2026 monthly file Census has
published (`data/census/quota_monthly_hts10_2026.csv`: 168 lines, January to October 2026, 79,181 cars and
$5,707,325,286) and, in the same pass, the UK's totals by 6-digit code and month
(`data/census/quota_monthly_hs6_2026.csv`, 120 rows); the dbt test `quota_year_lines_add_up_to_census_hs6` holds the
lines to them month by month to the dollar. `quota_fill_monthly` now fills 2026: each published month from 2026's own
count (basis `actual`), November and December from 2025's (`stand-in`), with `actual_through` (2026-10-31). No quarter
of 2026 passes its room (22,115 of 25,000; 23,411 of 25,000; 23,962 of 27,885; 24,634 of 26,589 with the two
stand-ins), so all 94,122 cars and 100% of the dollars are within, and the UK's transport equipment on the car list
pays $493,262,921.05 (4.36 points), against $703,143,657.52 on 2025's months. The country page shows a table of the
four quarters marked actual, part actual or stand-in, with the room used, the month the limit was reached and the date
the figures run to. `tests/test_quota_fill.py` works by hand a first quarter that crosses 25,000 in March (6,000 of
March's 9,000 cars within at March's $65,000 average, $390,000,000, and $195,000,000 beyond), in Python and in dbt, and
shows a dropped line or one dollar off stops the build. On Snowflake the file lands in `RAW.CENSUS_QUOTA_YEAR`
(Terraform, below; `dbt run-operation load_census_quota_year`), the 6-digit totals with the other stored files; written,
compiled and planned against mocked providers, never run against Snowflake. In Airflow the new task `census_quota_year`
of `refresh_trade` reads the months and builds the fill with the 6-digit test before `history`. The Tableau fact and the
Power BI table carry each month's mark (`basis`, `source_year`), `actual_through` and `annual_limit`; the workbook
colours the months by their mark and adds `Share of the year's limit used (%)` and `Figures run to`, and Power BI adds
`Quota figures run to`, `Quota year used (%)`, `Quota room used (%)` and `Quota cars, actual months`, followed in Python
to the country page's figures within 0.01 points (never opened in Power BI or Tableau Desktop).

**How much of Canada's and Mexico's trade entered free under USMCA (`usmca_claimed_share`).** Their country-wide
duties (9903.05.29 and 9903.05.55) do not apply to goods "entered free of duty under" USMCA (US note 52(g) and (h)),
a condition no HTS code settles. The US Census Bureau records, for each import line, the special program the
importer claimed (S or S+ for USMCA) and the rate provision it entered under (free, free under a special program,
dutiable, ...). Census's API now answers every call without a key with a "missing key" page, so
`tariffatlas/sources/census.py` reads the same figures from its monthly U.S. Imports of Merchandise files (free, no
key; zips of up to 300 MB, kept in the ignored `.cache/census`): the Canadian and Mexican lines of
`IMP_DETL.TXT`, added up by 6-digit code, program and rate provision, one stored file per month from April 2025, the
first whole month under the 2025 duty whose exemption first used this condition, to October 2026, the latest Census
has published (each month its file's year to date less the file before it; the nine of 2025 add up exactly to the
April-to-December figures stored before). `scripts/refresh.py census` reads only the months not stored yet. The
staging model `stg_census_imports` gives each rate provision its kind from a seed of Census's own list
(`rate_provisions`, its definitions quoted in [docs/DATA.md](docs/DATA.md)). The model `usmca_claims_monthly` is
**incremental by month**: one row per year, month, partner and 6-digit code (its unique key, tested), and each run
takes in only the months it does not hold (`census_reload_from` takes a revised month in again; delete+insert on
DuckDB, merge on Snowflake, picked by the dispatched macro `month_strategy`), so a new monthly file adds a month
without rebuilding 2025. The mart `usmca_claimed_share` adds its months up and gives, per partner and WITS group, the
dollars entered free with a USMCA claim, the dollars claimed but dutiable all the same (section 232 goods), the
dollars free under rate provision 18 or 19 whatever the program, the dutiable dollars and the claimed share, on the
whole group, on the trade off the unconditional lists of US note 52 (scope `note52`: the staging model
`stg_note52_lists` reads them from `data/hts/note52_lists.csv`, and `int_note52_code_shares` gives each code the
share of its subheadings they name, the rule of the covered shares) and on the trade off each product list (each code
counted for the part of it the list does not name, on the split of `int_list_units`). dbt tests hold the unique key,
the shares between 0 and 1 and the claimed dollars, and claimed plus dutiable, at or below imports, and check that
the groups keep every dollar of chapters 1 to 97 and the monthly model every stored dollar of each month once. It is
kept as `data/history/usmca_claimed_share.csv` (414 rows), compiles for Snowflake through the same macros, the
Canada and Mexico scenarios read it in place of the `condition_met` range, and the diversion and every-origin pages
read the share off note 52's lists.

**The claimed share over recent months (`usmca_claimed_share_recent`).** Canada's claims fell from 84.4% of its
trade in December 2025 to 69.4% in October 2026, so a share pooling all 19 months overstates how much of today's
trade escapes the duty. This mart reads the share over three windows of months: every month (weight 1, the pooled
share; a dbt test holds it to `usmca_claimed_share` to the cent), the latest 12 months (weight 1; what the country
page uses), and every month weighted 0.5 ^ (months before the latest / 6), a half-life of six months, the rule
written out in the column `weighting`. Each code's months are weighed first, then codes are added up by scope and
group, in `decimal(38, 6)` so the sums are exact in any order and the build fits the 2,500 MB DuckDB of docker
compose. The scopes come from one model, `int_usmca_scopes`, shared with the pooled mart, which adds the trade off both
lists of each of the 78 pairs of live lists (`9903.82.02+9903.94.05`), each unit taken out once on the split of
`int_list_units`. `int_usmca_claims_by_month` adds the monthly figures up for the whole trade and the trade off note
52's lists, giving each window's lowest and highest monthly share; a dbt test holds every window's share between
them and between 0 and 1. The month arithmetic (`make_date` and `date_diff('month', ...)` on DuckDB,
`date_from_parts` and `datediff(month, ...)` on Snowflake) is in the dispatched macros of
`warehouse/macros/month_windows.sql`. Kept as `data/history/usmca_claimed_share_recent.csv` (9,054 rows).
`tests/test_usmca_recent_share.py` works Canada's wood out by hand from the 19 stored Census files: 85.68% over
every month, 78.44% over the latest 12, 79.78% weighted. The country page reads the latest 12 months off note 52's
lists (off the list with one product list, off both with two) and shows Canada's lost sales under all three, each
with the share it used. Every model built locally on DuckDB; the Snowflake SQL was only compiled.

**The rules of origin of KORUS and CAFTA-DR (`fta_origin_rules`).** `scripts/refresh.py fta_origin` reads Part II of
KORUS Annex 6-A and CAFTA-DR Annex 4.1 from USTR's PDFs with the USMCA reader (`tariffatlas/sources/fta_rules.py`
mends the two PDFs' page numbers, footnote marks and split words first), stores the passages it read in
`data/fta_origin/texts.jsonl`, and writes the seed `fta_origin_rules` (one row per way to qualify: 2,157 rows, 1,779
rules, Section XI of KORUS Annex 4-A included, each row naming the passage it is printed in and, for chapters 50 to
63, whether the way is fiber, yarn or fabric forward). The staging model `stg_fta_origin_texts` reads the JSON lines, and the dbt test
`fta_origin_rules_quote_the_annex` fails if a rule's or a way's words are not in the stored text of the passage it
names, if a way read as a test asks for nothing, or if a way outside chapters 50 to 63 has a forward stage. The same
refresh stores KORUS Annex 4-B, Appendix 4-B-1, Article 4.2.8, CAFTA-DR Article 3.25.9 (sets) and the paragraph of ITA's Korea Commercial
Availability page that dates Annex 4-B's end, and writes two more seeds: `korus_short_supply` (Appendix 4-B-1, one
row per entry, or the list's own words when it prints none: two rows, no entry) and `korus_textile_provisions` (ten
provisions quoted: Rules 1 to 3, Annex 4-B paragraphs 1, 5(b) and 13, the Appendix's Note, ITA's sentence, Article
4.2.8, and CAFTA-DR's Article 3.25.9 under its own agreement). The dbt test `korus_textile_provisions_quote_the_text` finds every quote of both in its stored passage, and a
Python test counts the Appendix's entries against the stored text. The yarn rules the origin page's worked supplier
traces use are the seed `yarn_supplier_traces` (six rows, written by `scripts/yarn_traces.py` from the app's own
finding: rule 672 of KORUS and rule 401 of CAFTA-DR); the dbt test `yarn_supplier_traces_hold_to_stored_rules` finds
each in `fta_origin_rules` with the same number, way, range and words, and checks that it holds the yarn's code, that
no narrower stored rule does and that it is a yarn rule (chapters 50 to 55) read into a test. `scripts/refresh.py
fta_amendments` stores the documents that changed KORUS's rule of 54.08 after USTR printed Annex 4-A (Proclamation
10053 and USTR's notice 2024-14094 from the Federal Register API, one record per printed page; the page of USITC
Publication 5060 that prints Annex VI; the page of HTSUS General Note 33 printing the rule today; KORUS Article 4.2.3
to 4.2.5) in `data/fta_origin/amendments.jsonl` (14 pages), read by the staging model `stg_fta_amendment_texts`, and
writes the seeds `fta_rule_amendments` (one amended way, effective 2024-08-01) and `fta_rule_amendment_quotes` (nine
quotes with document number, citation and page). The dbt test `fta_rule_amendments_quote_their_sources` finds every
quote on its stored page, checks the effective date against USTR's words, holds the printed way to its row of
`fta_origin_rules` and fails if USTR's stored annex stops printing the old words. On Snowflake the file loads through the same `snowflake_stage` macro (a JSON
file format); that SQL was only compiled, never run against Snowflake. The app reads the seed CSV, not the warehouse.

`tests/test_census.py` reads the real lines of three codes, stored in
`tests/data/census/`, and checks them by hand to the dollar against the 2025 months added up;
`tests/test_usmca_claimed_share.py` builds two hand-made months with dbt, checks the mart by hand, and builds them
month by month, twice, into a kept DuckDB file to get the same table and mart as one build, to the dollar
([docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md), section 19).

**Passenger vehicles and wood products out of the country-wide scenarios (Census 10-digit lines, dbt).** The
country-wide headings leave goods on the section 232 lists to their own heading (9903.05.90: "passenger vehicles ...
and light trucks; ... wood products"). Until now the country page charged Japan's country-wide duty on all of its
transport equipment, about $40.9 billion of cars included. `scripts/refresh.py census_hts10` reads Census's December
2025 import file (the cached 300 MB zip) and keeps every country's 2025 imports by 10-digit number in chapters 44, 87
and 94, where the car list (note 33(b)) and the three wood lists (note 37(b), (d), (f)) name their codes: 22,538 lines
from 187 countries, plus their 8,972 totals by 6-digit code. The staging model `stg_census_hts10` reads the lines, and
`int_vehicles_wood_lines` marks each one on the car list, on a wood list or on neither. The mart
`vehicles_wood_off_lists` (558 rows, kept as `data/history/vehicles_wood_off_lists.csv`) splits each 6-digit code of
a partner's trade by that partner's own lines and gives each group's dollars on each list and off both. dbt tests
hold the lines to the 6-digit totals and the dollars off the lists between zero and the group's imports. The country,
diversion and every-origin pages charge the country-wide duty on the share off the lists only. When the car or wood
list is also chosen as a product list, its slice is not taken out twice. What the lines show: no 6-digit code is
split by the car list, but upholstered wooden seats (9401.61, 90.25% on the list for Japan) and wooden furniture
(9403.60, 85.3% over all partners) are. `tests/test_vehicles_wood.py` works Japan's transport equipment out by hand
from the stored files: $52,521,848,207 of trade by code, $40,895,950,693 on the car list, $11,625,897,514 off it. Japan's
central lost sales on the country page fall from $26.27 billion to $18.24 billion. On Snowflake the 10-digit file lands
in a RAW table of its own (below), appended by one COPY INTO (`dbt run-operation load_census_hts10`; written and
compiled, never run against Snowflake). In Airflow, the task `census_hts10` of `refresh_trade` fetches the file and
builds the models with their tests before the history is recorded.

**USMCA claims by 10-digit number where a code is split (`usmca_claims_monthly_hts10`).** The claimed share used to
be read by 6-digit code, and the scenarios multiplied it by the share of a group off the car and wood lists as if
the two were independent. They are not: Canada's cars are nearly all claimed, but a claim does not lift their own
section 232 duty, so they enter claimed but dutiable and count as not claimed free. In October 2026 Canada's
passenger cars and light trucks (lines on the list of 9903.94.01) were $2,403,424,997, of which $143,164,821 (5.96%)
entered free with a claim and $2,237,823,102 (93.11%) claimed but dutiable; the rest of chapter 87 was $1,429,710,947,
69.57% claimed free; the chapter as a whole 29.68%. `scripts/refresh.py census_monthly_hts10` keeps the same monthly
files by 10-digit number in chapters 44, 87 and 94 (`data/census/usmca_monthly_hts10/YYYY-MM.csv`, 47,021 rows in 19
files from the cached zips). The incremental model `usmca_claims_monthly_hts10` loads them as `usmca_claims_monthly`
loads the codes (unique key year, month, partner and 10-digit number; delete+insert on DuckDB, merge on Snowflake
through the same dispatched macro), `int_usmca_hts10_lines` marks each line on or off the car and wood lists with the
rule of `int_vehicles_wood_lines` (now the shared macro `mark_vehicles_wood`) and on or off note 52's lists, and
`int_usmca_claims_parts` gives each month's claims by line in those chapters and by code elsewhere. In
`int_usmca_scopes` a line is on a list or off it, and every scope but `all` leaves the car and wood lines out, so
`usmca_claimed_share` and `usmca_claimed_share_recent` read the claims of the lines off a list, not the code's share
times the share off the list. A dbt test holds every month's lines to its 6-digit file to the dollar, by partner,
code, program and rate provision; another holds the incremental model to every stored dollar once.
`tests/test_usmca_claims_hts10.py` builds two hand-made months with a code split by the car list (on the list 25%
claimed free, off it 50%, the code 33.3%), checks the marts give 50% off the list where the code-level reading gave
33.3%, builds the months one by one, twice, to the same tables and mart as one build, and works Canada's October 2026
cars out by hand from the stored file. Canada's transport equipment off note 52's lists, latest 12 months, goes from
47.85% claimed to 71.09%; the central lost sales on Canada's country page from $8.82 billion to $6.56 billion, and
Mexico's from $18.65 billion to $16.43 billion (tables below). Only 8 codes of the latest 12 months are split between
a list and the goods off it; the largest is Mexico's 9401.61 (upholstered wooden seats: 10.4% claimed free on the wood
list, 99.1% off it). On Snowflake the files land in `RAW.CENSUS_MONTHLY_HTS10` (below), appended by one COPY INTO
(`dbt run-operation load_census_months_hts10`; written and compiled, never run against Snowflake). In Airflow the
task `census_claims` of `refresh_trade` fetches the new months by code and by line and builds the two claims marts
with everything upstream and their tests before the history is recorded; the task `census_hts10_all` does the same
for the latest 12 months by line in every chapter, which note 52's covered shares are read from. The Power BI claims measures read
`tableau_usmca_claims`, which now comes from the lines, and a test holds them to the mart within 0.01 points.

**The same claims line by line for the steel and aluminum derivatives and the truck parts.** The lists of US note
16(c) (heading 9903.82.02) and note 38(b), (c) and (i) (trucks, buses and their parts, 9903.74.01, .02 and .08) also
name lines of 8 and 10 digits, in chapters 40, 70, 72, 73, 74, 76, 83, 84, 85 and 90 as well as 87 and 94, and Canada
and Mexico ship most of what the US buys of both. `scripts/refresh.py census_monthly_hts10` now keeps every line of
13 chapters (`census.CLAIM_CHAPTERS`: 40, 44, 70, 72, 73, 74, 76, 83, 84, 85, 87, 90 and 94; 289,099 rows in the same
19 files, read again from the cached zips in 76 seconds). `census.claim_chapters` works the chapters out of the stored
lists, and the refresh step and the Airflow task `census_claims` refuse to run when the lists name a line outside
them (the chapter must be added to `CLAIM_CHAPTERS` and the dbt var `usmca_line_chapters` first; a stored month read
for other chapters is then read again). `int_usmca_hts10_list_marks` gives each line every list that names it, and
`int_usmca_hts10_lines` flags the car, wood, steel and aluminum, truck and truck parts lists per line; the marks are
taken at each build, not stored in the incremental model, so an amended list marks the old months too. Two dbt tests
hold it: each month's lines add up to its 6-digit file to the dollar in all 13 chapters, and no line has more claimed
than imported. Worked by hand from the stored files (`tests/test_usmca_claims_hts10.py`), Mexico's truck parts
(9903.74.08) over the latest 12 months were $64,346,793,314 on the list line by line, 77.35% claimed free, where the
old even split over each code's subheadings gave $59,534,276,099 and 79.20%; inside a code the two sides differ far
more (Mexico's fans, 8414.59: 34.1% claimed free on the list, 64.1% off it). With the truck parts list chosen,
Mexico's claimed share off the list goes from 80.49% to 80.71% and its central lost sales from $39.30 billion to
$39.22 billion; with no list, Mexico's lost sales go from $16.43 billion to $16.41 billion and Canada's from $6.56
billion to $6.58 billion (only miscellaneous goods move, through chapter 90). The Tableau fact `tableau_usmca_claims`
gains the scopes off the steel list and off the truck parts list, which the Power BI claims measures take from the
scope slicer; `tests/test_powerbi.py` follows each window for both partners and both lists to the country page
within 0.01 points (Mexico off the truck parts list, latest 12 months: 80.71). The Snowflake table's comment names
the 13 chapters from a Terraform local that a test holds to `census.CLAIM_CHAPTERS`; written and planned against
mocked providers, never applied. The Power BI measures were not opened in Power BI.

**The claims line by line in every chapter.** Outside the 13 chapters the claims were still read by 6-digit code, so a
code that note 52's lists name only in part kept its unlisted dollars but took its claims as if every line had been
claimed at the code's rate. Census's files of every chapter (`data/census/usmca_monthly_hts10_all/`, the latest 12
months) already carry the program indicator, so the PySpark job `tariffatlas/spark/usmca_claims_hts10.py` sums them by
partner, month and 10-digit line (`data/census/usmca_claims_hts10_all.csv`, 176,391 rows, $743.9 billion claimed free
of $995.5 billion), and the incremental dbt model `usmca_claims_monthly_hts10_all` does the same in SQL (a post-hook
deletes a month the files no longer hold). Two dbt tests hold them: every month's lines add up to the 6-digit claims
code by code to the dollar (`usmca_claims_hts10_all_add_up_to_hs6`), and the Spark file matches the model line by line
within a cent (`usmca_claims_hts10_all_match_the_spark_job`). `int_usmca_note52_split_lines` picks out the codes outside
the 13 chapters that note 52 lists in part (44 of Canada's, 33 of Mexico's, 406 lines), and `int_usmca_claims_parts`
reads those codes line by line, so the scope `note52` takes each line's own claims. Canada's 2827.39 (other chlorides)
off the lists: $13,257,263 of imports, 43.48% claimed when the code's claims were spread over its dollars, 98.94% read
line by line (HOW_IT_WORKS, section 19). The effect on the pages is small: Canada's Chemicals off note 52's lists go
from 92.61% to 92.71% claimed, and the central lost sales from $6,554,189,987 to $6,552,201,482 for Canada and from
$16,405,883,258 to $16,405,758,475 for Mexico (still $6.55 and $16.41 billion). The job is the tenth task of the
Databricks bundle and of the Terraform job (written and checked by tests and `terraform test`, never deployed);
Snowflake gets `RAW.USMCA_CLAIMS_HTS10_SPARK` for the Spark file (the model reads the existing
`RAW.CENSUS_MONTHLY_HTS10_ALL`), loaded by `dbt run-operation load_usmca_claims_hts10_spark` (written and compiled,
never run against Snowflake; the Terraform planned against mocked providers, never applied); and the Airflow task
`census_claims_all` of `refresh_trade`, after `census_hts10_all` and `census_claims`, runs the Spark job and builds the
claims marts with both tests before the history is recorded, in the docker compose Airflow service as on any other
Airflow.

**Partner measures against US goods from WTO notices (`partner_measures_on_us`).** The map's rate on US goods is
WITS's applied rate, a year or more old, so it leaves out the duties partners have prepared since 2025 against the
US ones. Those are notified to the WTO first: a member that treats a US duty as a safeguard may suspend concessions
on about as much US trade (Article 8.2 of the Agreement on Safeguards) and must first notify the Council for Trade
in Goods (Article 12.5). `scripts/refresh.py wto_notifications` reads the WTO's public document search and the PDFs
on docs.wto.org (no sign-in): 23 notices from 1 January 2025, 18 of them against the US (the UK 10, India 4, the EU
3, Japan 1). Each keeps its symbol, date, status with the notice's own sentence (all 18 are proposals: "hereby
reserves its right to apply the proposed suspension"), the sentence giving its form, and its product lines with the
extra rate (`data/wto/`). Only the EU's lists products: G/L/1237/Suppl.1 (108 lines) and Suppl.2 (1,221) at 25%,
and G/L/1574 (4,931 lines, no rate: the EU would choose "from among" them). The same step fetches US exports in 2025
by 6-digit code to the 27 EU members from UN Comtrade (50,236 rows). dbt staging models read the three files and the
mart `partner_measures_on_us` (1,374 rows) matches each listed code to US exports and gives, per partner, notice and
WITS group, the share of US goods listed and the points of duty it would add over all of the group's US goods. dbt
tests hold every listed code to a real HS code of the stored schedule, no code to the rated lists of two notices,
the covered share between 0 and 100%, the listed dollars to at most the exports and the groups to add up to all
products. The map has a measure "rate on US goods plus the extra duty notified to the WTO", and the country page a
section with the notices, their status quotes and the points by group. The EU lists 8-digit CN lines and US exports
are known by 6-digit code, so `scripts/refresh.py eurostat_cn8` also fetches each member's 2025 imports from the US by
CN line from Eurostat's public Comext database (dataset DS-045409, no key; 112,285 lines in
`data/eurostat/imports_from_us_cn8.csv`), and the mart counts only the share of a listed code's euros its printed
lines hold, each row marked `CN lines, partner side`, with the 6-digit upper bound beside it. Germany: WITS's 2.03% plus 1.71
points (Suppl.1 0.12, Suppl.2 1.59), 3.74% if applied, where the 6-digit match gave 1.74 points; G/L/1574 lists
47.11% of US goods to Germany (49.79% at 6 digits) but adds nothing without a rate. Most of Germany's change is one
code: Suppl.2 prints only 9001 10 10 (image conductor cables, EUR 297,170 of Germany's imports from the US) of 9001.10
(EUR 24,392,654), so 1.22% of the code's $27,097,360 is listed, not all of it. Luxembourg gains the most, 7.60 points
(7.79 at 6 digits), mostly from paintings (9701.91, $278 million of $1.03 billion); Romania's points fall most, from
2.05 to 1.65. The UK, India, Japan and every partner with no notice keep the WITS rate, with the reason in their own
words. `tests/test_partner_measures.py` works Germany's minerals out by hand (29.83% listed by Suppl.1, 7.46
points), and `tests/test_wto_notices.py` holds every quote word for word. On Snowflake the lines land in
`RAW.WTO_NOTICE_LINES`, a typed table Terraform creates, emptied and refilled by `dbt run-operation
load_wto_notice_lines` (written and compiled, never run against Snowflake). In Airflow the task `wto_notifications`
of `refresh_trade` fetches the notices and exports and builds the mart with its tests before the history is
recorded. Tableau gets a seventh fact with the notice as a dimension and a sheet; Power BI the mart, the notice
dimension and a measure "Rate on US goods with the notified duty (%)" that a test follows to the app within 0.01
points for every partner and group (never opened in Power BI). The PySpark job `eu_listed_lines` sums the printed
lines' euros by code and by product group beside the 6-digit match (`data/eurostat/listed_codes.csv`,
`listed_groups.csv`), and `tests/test_eu_listed_lines.py` holds the mart to it within a cent and works 9001.10 by
hand. Eurostat's lines land in `RAW.EUROSTAT_CN8` on Snowflake (`dbt run-operation load_eurostat_cn8`; written and
compiled, never run against Snowflake), the job is the eighth task of the Databricks bundle and the Terraform job
(never deployed), and the Airflow task `eurostat_cn8` fetches the lines and builds the mart with its tests before the
history. WITS weights by the partner's own imports of 2023, the notified points by US exports of 2025, so the sum is
a guide.

The same split is also read from the US side. `scripts/refresh.py census_exports_sb8` reads Census's December 2025
export file (EXDB2512.ZIP, free, no key): US exports in 2025 to each EU member, domestic and foreign, by 8-digit
Schedule B number (`data/census/exports_sb8.csv`, 60,974 lines) and by 6-digit code (`exports_hs6.csv`, 50,346
codes). The seed `schedule_b_cn_lines` (557 rows, `tariffatlas/schedule_b.py`) ties each Schedule B line of the 89
codes a notice lists only in part to the CN lines it holds: where the national digits agree, where the same goods
carry other digits, where one US line spans several CN lines, and where Schedule B does not split the code, each with
its reason. A US line is listed when every CN line it holds is printed, not listed when none is, and undecided, counted
whole, when only some are. The mart gains `covered_share_us` (basis `Schedule B lines, US side`), the undecided dollars
and `share_gap`, the points between the two sides; the country page shows both shares and the gap per notice. Germany's
9001.10: the CN side lists 1.22% (EUR 297,170 of EUR 24,392,654), but Schedule B has a single line for optical fibres
and cables, so the US side counts all of its $27,097,360 as undecided: 100%, a gap of 98.78 points. Over the 27
members ($360.18 billion of US exports) the US side lists 0.31% for Suppl.1, 5.76% for Suppl.2 and 37.73% for
G/L/1574, against 0.30%, 5.68% and 35.27% on the partner side and 0.32%, 5.76% and 37.77% at 6 digits; of G/L/1574's
partly listed codes $19.40 billion is undecided, $1.11 billion listed and $0.16 billion not listed. The gap runs from
-0.26 to 85.73 points (Austria's fuels under G/L/1574). A dbt test holds the Schedule B lines to Census's 6-digit
totals to the dollar, `tests/test_mirror_shares.py` works 9001.10 and 7307.22 by hand on both sides, and the Power BI
measure "Share of US goods listed, US side (%)" follows the app within 0.01 points for all 1,374 rows. The two sides
differ for three reasons, set out in `docs/HOW_IT_WORKS.md`: the EU values at its border (CIF) and the US at its port
(FOB), goods cross at different times, and each side splits a code by its own national digits. The lines land in
`RAW.CENSUS_EXPORTS_SB8` and `RAW.CENSUS_EXPORTS_HS6` on Snowflake (`dbt run-operation load_census_exports`; written
and compiled, never run against Snowflake), and the Airflow task `census_exports_sb8` fetches the file and builds the
mart after `eurostat_cn8`. The Tableau fact and the Power BI table carry the new columns (never opened in Tableau or
Power BI).

**Bound rates by the 16 groups, from the bound duty of every tariff line.** The World Bank's bound averages cover
three groups and are simple. `scripts/refresh.py bound_lines` reads the final bound duty of every line of twelve WTO
Schedules (the EU's, which binds its 27 members, Japan's, China's, India's, Canada's, Mexico's, Korea's, Brazil's,
Switzerland's, Australia's, Viet Nam's and that of the Separate Customs Territory of Taiwan, Penghu, Kinmen and
Matsu: 101,312 lines, 38 places on the map) from the WTO's Consolidated Tariff Schedules pages on ttd.wto.org,
which need no account (`tariffatlas/sources/cts.py`; the WTO's bulk download asks for an e-mail address and a
captcha, so it is not used). The pages send their table 25 lines at a time through Livewire, so the reader asks for
each page in turn and caches the answers. Each line is read as ad valorem (a rate), per unit or compound (a ceiling
with no rate) or unbound; a test reads a stored page of Japan's Schedule (16 lines). The step also fetches US exports
of 2025 by 6-digit code to the eleven places not stored yet, and the HS edition each Schedule is printed in (HS2002 for
the EU, Japan and China, HS2007 for India, Mexico, Brazil and Switzerland, HS2012 for Canada, Korea and Australia,
HS2017 for Viet Nam and Taiwan). `scripts/refresh.py
hs_correlation` stores the WCO's four correlation tables from HS2002 to HS2022 (Table II, from wcoomd.org; the WTO's
docs.wto.org was down for maintenance) and the code lists of each edition, and reads the tables into the dbt seed
`hs_correlations` (3,244 pairs of old and new codes, each with its relation and the page it is printed on). Each
Schedule's codes are walked one edition at a time to HS2022: a split gives each new code the old code's bound, a
renumbering keeps it, and a merge of codes bound differently takes the highest bound, keeps the lowest beside it and
is flagged "merged, bounds differ". The PySpark job `bound_rates` averages the ad valorem lines by place and WITS
group, simple and weighted by US exports (each code's dollars shared evenly among its lines), counts the other two
kinds and their dollars, and splits the dollars into matched directly, through the correlation and unmatched; the dbt mart `bound_rates_by_group` computes the same in SQL, adds
WITS's MFN simple average and MFN average on US goods, the gaps and the overhangs, and a dbt test holds it to the
Spark file within 0.01 on all 646 rows; the same walk in the app's SQLite (`tariffatlas/sql/bound_chain_walk.sql`)
agrees with Spark within 0.01 points on every place's weighted bound. An overhang is given for a group with lines bound at a rate where the gap is
not negative and at most 1 line (or, for the trade-weighted one, 1 dollar) in 10 is bound per unit. The country page
shows the table for all 16 groups, the map gains the trade-weighted overhang over all products, the Tableau extract
a ninth fact `bound_groups` with a sheet of the trade-weighted room by country and group, and the Power BI model the
table `bound_rates_by_group` with the measure `Overhang, trade-weighted (points)` (summed rate x dollars over summed
dollars, minus WITS's rate on US goods weighted by imports, blank where the rule says no room) and three measures
of the US goods matched directly, through the HS correlation and still unmatched, on a fifth report page; the
country page, the map's note and the Tableau sheet give the same three shares. `tests/test_bound_rates.py` works a group of four lines (one unbound) to 20% simple, 25% trade-weighted and
overhangs of 8 and 7 points through the Spark job and a scratch dbt build, India's fuels by hand from the stored
lines (31.25% and 37.50%), and three of Mexico's codes through the correlation (a split, a merge of 20% and 35%
taken at 35%, and a renumbering); `tests/test_hs_correlation.py` checks the seed against the stored tables; `tests/test_tableau.py` and `tests/test_powerbi.py` work the workbook's formula and the
DAX measures in Python on every row and on the EU's 27 members together. Neither Tableau Desktop nor Power BI was
used: both files were written by hand and never opened in those programs. The job is the ninth task of the
Databricks bundle and the Terraform job (never deployed); on Snowflake the files, with the editions, the code lists
and the stored tables, load into schema `raw` with the others (written and compiled, never run against Snowflake); in
`refresh_trade` the Schedules are fetched and the mart built with its tests before the history (below).

The four Schedules added last (Switzerland's, Australia's, Viet Nam's and Taiwan's) give the map Australia's 3.78 and
Viet Nam's 2.48 points of trade-weighted room on US goods. Switzerland gets the reason instead of a figure: 6,963 of
its 8,476 lines are bound in francs per 100 kg, and 36% of what it buys from the US (semi-manufactured gold among it)
is on them; its 1,432 lines with a rate are all 0%. Taiwan's bound averages are shown (6.67% simple, 1.95%
trade-weighted) but WITS has no applied rate for it, so no overhang. The UK stays out: both its CTS pages answer
"No results found", and its page says so. `tests/test_bound_rates.py` checks two lines of each new Schedule by hand
against a stored page of its CTS (Swiss unwrought gold "0%" and semi-manufactured gold "320.00 Fr./100 kg brut",
Australia's 8407.90.02 at 15% and 8408.90 unbound, Viet Nam's pistachios at 15% and shelled walnuts at 30%, Taiwan's
two cotton fabrics at 7.5% and 10%) and works Viet Nam's trade-weighted bound from three lines on paper (9.08%, through
the Spark job too); the SQLite walk agrees with the Spark job within 0.01 on all 68 rows of the four places, and the
dbt mart on all 646. No Snowflake object was added: the files load into the same RAW tables as before, so
`infra/snowflake.tf` is unchanged (still never applied).

**Switzerland's duties per 100 kg as percentages.** Switzerland binds 6,889 lines as "N.NN Fr./100 kg brut", francs
per 100 kg of gross weight, which cannot be averaged with percentages. `tariffatlas/bound_unit_aves.py` turns each into
an ad valorem equivalent by the WTO's draft guidelines TN/MA/20 (16 January 2007, paragraph 6): the francs over the
dollars per 100 kg of US exports to Switzerland under the code (Comtrade's 2025 value over its net weight, read from
the same answers as the dollars) times the IMF's 2025 average of 0.8313558 francs per dollar. Where Comtrade estimated
the weight, has none, or the code is under $7,500 (paragraph 12), the unit value is the 4-digit heading's over its
codes with a reported weight (paragraph 13(b)), else the code's own estimated one; those lines are counted apart
(`ave_fallback_share`). Of the 3,302 lines under a code the US sold Switzerland, 637 rest on their own reported
weight, 642 on the heading's, 1,768 on an estimated weight and 255 have no weight and no equivalent. Over all
products 31.01% of US goods to Switzerland now have one (3.84% reported, 27.17% on a fallback), and the bound rate
with them, 0.22% trade-weighted, is 0.36 points under WITS's MFN rate on US goods (0.58%): no room over all, which the
map's note says with the share converted. By group there is room: Fuels 15.61 points, Food Products 3.85,
Transportation 1.05, Vegetable 0.27, Stone and Glass 0.10. The limits, stated on the country page and in
`docs/HOW_IT_WORKS.md`: gross weight against Comtrade's net (AVE too low), FOB values against the guidelines' CIF (too
high), US prices only, guidelines written for non-agricultural goods, and a heading's unit value that can be far from
a line's (Fuels rests on 2710.19 at 15.74% on its heading; on its own estimated weight it would be 5.38%).
`tests/test_bound_unit_aves.py` works three lines by hand (alcohol of 2207.1000 at 68.69%, make-up of 3304.9900 at
1.72%, petroleum oils of 2710.1995 at 15.74%), parses a stored IMF answer, and holds the plain Python, the PySpark job
and the dbt model to one another on every line. The Spark job `tariffatlas/spark/bound_unit_aves.py` is the eleventh
task of the Databricks bundle and of the Terraform job (written and planned, never deployed); its file loads into the
Snowflake table `RAW.BOUND_UNIT_AVES_SPARK`, which `infra/snowflake.tf` creates with its file format and grants
(written and planned with mocked providers, never applied; the load is compiled, never run against Snowflake); the
dbt model `int_bound_unit_aves` is held to the Spark file within a cent by one dbt test and every converted line to its
stored CTS row by another; in `refresh_trade` the task `bound_unit_aves` runs after `bound_merge`. The Tableau fact
`bound_groups` and the Power BI table `bound_rates_by_group` carry the share converted and the room with equivalents
(neither file opened in Tableau or Power BI).

**One Airflow task per Schedule.** Reading the twelve Schedules is about 6,170 calls to ttd.wto.org. In
`refresh_trade` each Schedule is one instance of the mapped task `bound_schedule` (Airflow's `expand()` over
`bound_refresh.SCHEDULES`, labelled by the member's name in the CTS address), in a one-slot pool `cts` that the
Airflow image creates, so ttd.wto.org has one caller at a time, each pausing `CTS_PAUSE` seconds (1) between calls.
A refused or broken call fails the try, and Airflow retries that Schedule alone six times, waiting 2, 4, 8, 16, 30 and
30 minutes as for Comtrade; a Schedule the CTS gives no line for fails at once. Each Schedule is staged in
`.cache/bound_schedules` (the pages in `.cache/cts`, both under `BOUND_CACHE_DIR`), so a retry or a rerun asks only for
the Schedules, and the pages, still missing. `bound_merge` runs whatever became of them and writes
`data/wto/bound_lines.csv` only when every Schedule came in; otherwise `data/wto/bound_gaps.csv` lists each missing
one with its reason, the stored files stay as they were and the task fails, so `bound_lines` (the US exports, in the
`comtrade` pool, the Spark job and the dbt build) and the history do not run on a half-read set.
`tests/test_airflow_dag.py` checks the twelve mapped instances, their pause, pool and retries, and runs the two
steps through Airflow with a fake CTS: Australia refused once (2 tries), Viet Nam every time (7 tries), Taiwan empty
(1 try); the merge fails, the stored files are byte for byte the same, and the rerun asks only for Viet Nam and
Taiwan.

**The same dbt project on Snowflake (written and compiled, never run against Snowflake).** `warehouse/profiles.yml`
has a second output, `snowflake`, whose account, user, password, role, warehouse and database are read from the
environment variables `SNOWFLAKE_ACCOUNT` and so on. The SQL that DuckDB and Snowflake write differently (reading
CSV and JSON files, list functions, regular expressions, dates written in words, timestamp constants, sums in a fixed
order) is in `warehouse/macros/portable.sql`, one macro per construct with a `duckdb__` and a `snowflake__` version
picked by `adapter.dispatch`; the models call only the macros. `restore_history` dispatches the same way: the DuckDB
version reads `data/history/*.csv` in place, the Snowflake version (`warehouse/macros/snowflake_stage.sql`) copies
them from an internal stage with COPY INTO, and `load_stored_files` copies the files the sources read into schema
`raw`; the monthly Census files instead land in the table `RAW.CENSUS_MONTHLY` that `infra/` creates, appended by one
COPY INTO (`load_census_months`) that Snowflake runs only on files it has not loaded before, and Comtrade's totals
land in `RAW.COMTRADE_TOTALS`, which `load_comtrade_totals` empties and copies `comtrade/totals.csv` into again
(`dbt run-operation show_snowflake_load` prints every statement without running it; the totals table, its file
format and grants were written for this change and, like the rest, never run against Snowflake). On Snowflake each layer
has its own schema, `raw`, `staging` (with the snapshots) and `marts` (`macros/schema_name.sql`; the DuckDB build
keeps every model in `main` as before), and the profile's role, warehouse, database and schema default to the names
`infra/` creates (below), so only the account, user and password come from the environment. What was run here: CI and
`tests/test_snowflake_target.py` run `dbt compile --target snowflake` with dummy credentials and
`--no-populate-cache --no-introspect`, so dbt renders every model, snapshot and test in Snowflake's SQL without
connecting; the test checks that no compiled file holds a DuckDB-only function, that the COPY INTO columns match
the headers of the stored CSV files and of the monthly Census files, and that `usmca_claims_monthly` compiles as an
incremental merge on its unique key. That shows the Jinja and the dispatch work, not that Snowflake accepts the SQL:
no Snowflake account was used for this project, and the load, the build and the tests have never run there. The CSV
export of the history (`export_history`) stays a DuckDB step.

**The history in Tableau (`data/tableau/`).** The same step writes the history into a Tableau extract,
`data/tableau/tariff_history.hyper`, with Tableau's Hyper API (`scripts/tableau_extract.py`; the `tableauhyperapi`
package is free, Apache 2.0, and runs the Hyper engine on this computer with no Tableau licence or account). Seven
dbt models in `warehouse/models/marts/tableau/` shape it as a small star schema: a fact table `rates` with the WITS
averages, bound rates, binding flag and overhang of each reporter, partner and product group on each refresh date
(35,349 rows), a second fact `list_coverage` with the dollars on each product list by partner and group (42,254),
a third fact `usmca_claims` with US imports from Canada and Mexico and the dollars entered free under USMCA by month,
product group and scope, whole trade or off note 52's lists (1,178 rows: 19 months), and dimension tables `countries` (220), `product_groups` (23), `refreshes` (3, with the headings
and ordinary lines in the schedule, added and ended on each) and `lists` (48: one row per list and heading whose rate a
partner pays on it, the 31 lists' own and 17 partners' own headings, keyed on `rate_key`; note, legal basis, rate,
status, number of codes, the note's condition and the headings its goods are not subject to). The overhang uses the same dbt macro as the mart
`binding_overhang`, and a dbt test holds the fact's latest date to that mart. A fourth fact, `list_triples`, holds the
mart `list_triple_overlap` of the build (1,616 rows: the seven parts of each set of three lists by partner and group,
and what a good on all three pays), and a fifth, `list_sets`, the mart `list_set_overlap` (11,059 rows: each exclusive
part of each set of lists by partner and group, with the rule it pays), and a sixth, `reconciliation`, the mart
`comtrade_imf_reconciliation` (1,421 rows: each partner's seven bridges from its IMF figure to its Comtrade codes,
with where each starts and ends), and a seventh, `partner_measures`, the mart `partner_measures_on_us` (1,374 rows),
joined to the notice dimension `wto_notices` (18). `data/tableau/tariff_history.twb`,
kept in the repository, joins each fact to its dimensions (seven data sources) and has nine sheets: overhang by
country and group, applied against bound over time, headings added or ended per refresh, the share of each
partner's imports on each product list in force, Canada's and Mexico's USMCA claimed share by month (summed
claimed dollars over summed imports, whole trade), and the share of each partner's imports on all three lists of
each set of three, by set and country (dollars on all three over dollars imported), and the dollars in each exclusive
part of a set of lists, by set and country, and a waterfall from the IMF figure to the Comtrade codes, one partner a
page (Gantt bars that end where each step ends and reach back by the bridge's dollars, the reason in its own
colour), and the share of US goods each WTO notice lists with the points it would add, one notice a page. The What
changed page links to both files.
`tests/test_tableau.py` reads the extract back with the Hyper API and checks its row counts against
`data/history/*.csv`, that every row of every fact joins to its dimensions, that the three-list fact read back is the
mart's newest date row for row with its seven parts adding up to its dollars on any of the three, that the list-set fact is the mart's
newest date with its parts adding up to its dollars on any list of the set, that the reconciliation fact read back is
`data/comtrade/comtrade_imf_reconciliation.csv` row for row with every partner's steps running from its IMF figure
to its codes (Fiji's valuation step from $259,299,981 by $99,478,650 to $358,778,631), that the `lists` dimension read back
holds each of the 31 lists with its code count, condition and stated condition as stored, that the monthly
claims add up to the stored Census months (Canada 84.4% in December 2025 and 69.4% in October 2026) and to the
windows kept in `data/history/usmca_claimed_share_recent.csv`, two overhangs worked by hand (Mexico's
manufactured products 34.97 - 6.12 = 28.85 points; Brazil's all products 31.47 - 13.50 = 17.97) and that the
committed extract is the one the committed history gives; it checks that the workbook names only tables and
columns the extract has. Tableau Desktop was not available here: the workbook was written by hand as XML and has
never been opened in Tableau, and the extract has been read only through the Hyper API.

**The history in Power BI (`powerbi/`).** The same star schema serves Power BI, so the two programs show one set of
figures. `powerbi/TariffHistory.pbip` is a Power BI Project saved as text: the semantic model in TMDL
(`TariffHistory.SemanticModel/definition/`, one file per table) and a report of five pages in the PBIR JSON format
(`TariffHistory.Report/`). The model has the four Tableau tables, the list dimension `tableau_lists`, the monthly USMCA claims of the Tableau star
(`tableau_usmca_claims`: the code-level rows of `usmca_claims_monthly`, and in the 13 chapters of `census.CLAIM_CHAPTERS`
the lines of `usmca_claims_monthly_hts10`, added up by month, partner, scope (`all`, `note52`, off the steel list,
off the truck parts list) and product group, since a code has no product group
key to relate on), a date table (the dbt model `powerbi_dates`, every
day from the first month of claims, April 2025, to the last refresh), the marts `scenario_list_coverage`,
`list_pair_overlap`, `list_triple_overlap`, `list_set_overlap`, `list_set_rates` and `usmca_claimed_share_recent`, a What-if table
for a scenario duty (0 to 100 points), a What-if table for a good's column 1 rate (0 to 30 percent in steps of 0.01,
which a rate in all, such as Japan's 15% on car parts, and a cap need), What-if tables for the share of a stated list's
trade that meets its condition (`Condition share`, 0 to 100) and for the heading claimed of a one-of-the-two pair
(`Claimed heading`: higher, lower or a list heading), which the four list-duty measures read, and a table to pick the earlier of two refresh dates. Nineteen relationships, each
many to one onto a key dbt tests unique: country (by reporter; the partner link is inactive), product group, refresh
and date to the fact, country and group to the three list marts and to `list_set_overlap`, the list dimension (key `rate_key`, the list and the heading whose rate a partner pays) to
`scenario_list_coverage`, country, group and date (on the month's first day) to the claims, and country and group to
`usmca_claimed_share_recent` (dbt `relationships` tests hold each of the new keys). Thirty-five DAX measures, among them: `Covered share
(%)`, dollars on the list over dollars imported (never an average of shares); `Overhang (points)`, bound minus
applied, blank where the mart's binding flag is not "fully bound"; `Listed duty change (points)` and `Heading behind
the change`, between two refresh dates; `Overlap share of imports (%)` for two lists at once, which reads the pair
from the two lists ticked on a list slicer (so any of the 300 pairs works with no measure per list); `Duty on two
lists (points)`, the trade-weighted duty on the trade on either list, with the goods on both charged by the pair's
rule (a proclamation's where the seed `stacking_rules` has one; a test holds it to the app's three slices within
0.01 points for Canada, Mexico, Malta and Japan), each side at its partner's own rate, a rate in all as
max(0, points - column 1), and for a pair `cap, then add` max(0, cap - column 1) on the capped list and that plus the
other list's points on both (a test works Germany's machinery at a column 1 rate of 2.7%: 12.41 points, with the German
car part at the EU's 15% in all; 25.08 when it paid 25 on top); `Duty on three lists (points)`, the same for three
lists picked on the list slicer (the middle heading found as the smallest above the lowest), each of the seven parts at
the rule of the lists it is on and the part on all three at the headings charged (China's Metals on the metals list,
list 3 and car parts: 45.46 points at a column 1 rate of 0, 45.63 if each list were charged on its own); `Duty on
chosen lists (points)`, the same for any number of lists picked on the list slicer: it joins their headings in
number order into the set's name and charges each part its folded rule from `list_set_rates` (the sum of the charged
lists above column 1, less the smaller of a one-of-two pair, or the largest where a pair is not settled); `Listed duty (points)`, which also takes a rate in all
with the column 1 rate chosen (Japan's car parts in Transportation at 2.40: 1.07 points, 2.13 at 25), and is the sum
of `Listed duty, certified (points)` (the share chosen in `Condition share` of a conditional list at its own rate,
and a quota list's dollars within the quota at the quota's rate: the UK's cars in Transportation 4.36 points, 14.53 if
all paid 25) and `Listed duty, uncertified (points)` (the rest of a conditional list's dollars that its paired heading
names, at that heading's points, the lower of two when `Heading claimed` is "lower": the UK's drones in
Transportation at 40% certified, 0.79 and 11.78 points); the two- and any-number-of-lists measures charge the same
paired heading and quota part by part; and the What-if measures; and the USMCA claimed share by window, `Claimed share, latest 12 months (%)`, `Claimed share, all months
(%)` and `Claimed share, weighted (%)` (each month's dollars times 0.5 ^ (months before the latest / 6)), which ignore
any month filter and read the scope chosen on a slicer (off note 52's lists when none is), beside `Claimed share (%)`
for the months in view and `Claimed share, mart (%)`, the mart's own figure. The pages: a map of the overhang, coverage
by group and list with the What-if and list slicers and the overlap of two lists, what changed between two refresh
dates, and Canada's and Mexico's claimed share by month (a line per partner) with the three windows beside it. The
model reads `data/powerbi/*.csv` (written by `scripts/warehouse.py` on every history build: 35,349 fact rows, 220
countries, 23 groups, 3 refreshes, 31 lists, 1,178 rows of monthly claims, 619 days)
and the four marts in `data/history/` from the folder in its `DataFolder` parameter; with `DataSource` set to
`Snowflake` it reads the same tables from the `MARTS` schema with the `READER` role of `infra/`, where the three list
marts hold only their latest date. The What changed page offers the project and its CSV files as one zip.
What was run here: `tests/test_powerbi.py` reads the TMDL with a small parser and checks that every column a measure
names is a column of its table, every table's columns are its CSV file's header in order, and every relationship is
many to one on a dbt-tested unique key that the files bear out; it then works each measure's rule out in Python on
the CSV files and holds it to the app's figures for Canada, Mexico and China by product group within 0.01 points
(720 heading-and-group pairs for the covered share, the listed duty and the What-if duty at 40 points, 1,877 overlap
rows, 9 overhangs; Mexico's metals under 9903.82.02 worked by hand: 57.99%, 29.00 points; China's truck parts and
metals picked on the list slicer in either order; the duty on three lists for 255 sets and groups of Canada,
Mexico, China and Japan, the three picked in any order, with China's Metals on the metals list, list 3 and car parts
worked by hand; the duty on chosen lists in 1,756 comparisons of a set and group of Canada, Mexico, China, Japan and
Germany, sets of two, three and four lists, each with the higher and the lower heading claimed and Germany's certified
drones with car parts at 40% certified, with China's Metals on the four lists worked by hand; the duty on two lists
for the UK's and Germany's certified drones with car parts at 0, 40 and 100%, Japan's and Germany's trucks against
passenger vehicles under each claim, the UK's drones with car parts under the lower claim and the UK's cars (with
their quota) against car parts and against trucks, 64 comparisons; the listed duty and its certified and
uncertified parts for the UK's and Germany's drones alone at 0, 40 and 100% under both claims, 192 comparisons, and
the UK's cars within and beyond the quota by group; the duty on chosen lists now also for the UK; and equal to the
two-list measure for every pair reaching Germany, Japan or China at column 1 rates of 0, 2.5 and 20), checks that the list dimension and its relationship sit on a
dbt-tested unique key, follows each claims measure's rule on `tableau_usmca_claims.csv` to the mart's share for
Canada and Mexico, by group and over all groups, for each window and for the scopes `note52` and `all`, within 0.01
points (Canada off note 52's lists: 71.38% over the latest 12 months, 72.78% over all 19, 70.05% weighted; Mexico
68.46%, 70.26%, 67.98%), and rebuilds the CSV
files with dbt byte for byte, as CI does. Power BI Desktop was not available here (it runs on Windows only): the
TMDL, the M queries and the report JSON were written by hand and have never been opened in Power BI, the DAX has
never been evaluated by Power BI's engine, and the Snowflake connection has never been made.

**US imports by code for every partner, with Airflow (`airflow/`).** The scenarios and diversion pages of a partner
use the exemption lists only when US imports from it by 6-digit code are stored, and until now they were stored for
Canada, Mexico and China only. Asking for all 234 partners means some 3,000 calls to Comtrade's keyless preview, which
has answered earlier refreshes here with HTTP 429 and then 403 for some minutes. Run as one loop, the first long refusal stops
every partner after it. So `airflow/dags/refresh_trade.py` makes each partner its own Airflow task
(`fetch_CAN`, `fetch_FRA`, ...): a refused partner fails alone and is retried six times, waiting 2, 4, 8, 16, 30 and
30 minutes, while the next partner goes ahead. Each Comtrade answer is kept in `.cache/comtrade`, so a retry, or a
second run of the whole DAG, asks only for what is still missing. Each partner is written to
`data/comtrade/partners/<ISO3>.csv`. Then `merge` (which runs even when some partners failed) joins them into
`data/comtrade/us_imports_hs6.csv` and lists every partner that failed every retry in `data/comtrade/gaps.csv` with
the reason of its last try; `manifest` records partners asked, partners got and gaps; `history` runs the dbt step.
Tasks run one at a time, because the throttle counts calls from one machine. The steps are plain Python in
`tariffatlas/trade_refresh.py`, and `scripts/refresh.py comtrade` runs them in order without Airflow, with the
same retries. Comtrade's code for each partner comes from its reference list (`data/comtrade/partner_codes.csv`):
France is 251 and Switzerland 757 (their ISO numbers 250 and 756 gave nothing for US wine imports in 2023, the code tried), India 699, and
Taiwan's trade is recorded under 490, "Other Asia, nes".

To run the DAG locally (Airflow 3.0 needs no account; it keeps its settings, a SQLite database and a generated
password in `AIRFLOW_HOME`):

```
.venv/bin/pip install -r requirements.txt -r warehouse/requirements.txt -r airflow/requirements.txt
source .venv/bin/activate           # standalone starts its parts as `airflow`, so it must be on the PATH
export AIRFLOW_HOME=$PWD/.cache/airflow AIRFLOW__CORE__DAGS_FOLDER=$PWD/airflow/dags AIRFLOW__CORE__LOAD_EXAMPLES=False
airflow standalone                  # http://localhost:8080, user admin, password printed and kept in $AIRFLOW_HOME
```

Then switch on and trigger `refresh_trade` on that page. `airflow dags test refresh_trade` runs it once in the
terminal without the scheduler. `TRADE_PARTNERS=FRA,ITA` fetches only those partners (the merge keeps the stored
files of the others) and `TRADE_DATA_DIR` writes into a copy of `data/`. If port 8080 is taken, set
`AIRFLOW__API__PORT` and `AIRFLOW__CORE__EXECUTION_API_SERVER_URL=http://localhost:<port>/execution/` together,
since the tasks report to that address.

What has been run here: `airflow dags test` with ten partners took 15 minutes and 78 new calls, met no refusal, and
stored 34,502 codes with trade for nine (Canada, Mexico and China from the cache, then Germany, Vietnam, India,
Japan, Korea and Taiwan); the US Virgin Islands have no current Comtrade code and are in `gaps.csv`. The run of the
40 largest partners in Docker is below. A run triggered from
`airflow standalone` ran the same tasks through the scheduler. On macOS its log servers print `SIGSEGV` lines
(gunicorn workers after a fork); the tasks were not affected.

**The 40 largest partners, unattended, in Docker (`Dockerfile`, `airflow/Dockerfile`, `docker-compose.yml`).** At the
pace measured above (78 calls in 15 minutes, about 11.5 seconds a call with the 5-second pause), the 224 partners
not fetched yet are at least 224 x 13 = 2,912 calls, about nine hours before any refusal. So the DAG fetches the
largest partners first: each fetch task's `priority_weight` is its partner's place in the IMF's US imports of 2025
(`data/imf/us_imports.csv`), Mexico highest, and a run that stops has already fetched the partners that matter
most. `TRADE_TOP_N=40` limits a run to the 40 largest, `TRADE_PARTNERS=GBR,FRA` to those named (both: the union;
neither: every partner, as before). The fetch tasks run in an Airflow pool, `comtrade`, of one slot, which the
Airflow image creates before it starts (`airflow pools set comtrade 1 ...`, and `cts` for the WTO Schedules), so no two tasks call the Comtrade
address at once even across runs; `max_active_tasks=1` stays as a second guard. After `shares`, a `report` task
writes `data/comtrade/coverage_report.csv`: each partner's codes added up and divided by the IMF's figure for US
imports from it in 2023, flagged when they differ by more than 5%. Before it, `totals` asks Comtrade once for every
partner's total at CIF and FOB, `census_totals` reads Census's totals by country on every basis, and `reconcile`
builds the dbt mart `comtrade_imf_reconciliation` with its tests, so that the report gives each flagged partner's
reason in dollars (below).

The setup is two images. The app image runs `python -m tariffatlas` as a user that is
not root, with the pinned `requirements.txt` and a read-only copy of `data/`. The Airflow image adds
`airflow/requirements.txt`, `warehouse/requirements.txt`, `spark/requirements.txt` and a Java 17 runtime, and runs
`airflow standalone` with `airflow/dags` mounted, so after the fetch tasks, `merge`, `manifest` and `history`, the
DAG's `shares` task runs the eleven Spark jobs (covered shares, freight by code, ordinary rates, unit values by code and by subheading, list sets, covered shares by 10-digit line, the EU's listed CN lines, bound rates by group, USMCA claims by 10-digit line, equivalents of Switzerland's duties per 100 kg) and `report` checks the
totals. `data/` is mounted from the
repository, so the results land where git sees them. Every Comtrade answer goes to a named volume
(`comtrade-cache`); a container that stops mid-run loses nothing it got, and the next run asks only for the
partners and batches still missing. Census's monthly zips (about 300 MB each) go to their own volume,
`census-cache`, so the Census tasks (`census_claims`, and `census_hts10_all`, which keeps the latest 12 months by
10-digit line in every chapter and builds `note52_covered_shares` with its tests) read each month once; then
`census_claims_all` sums those lines' claims in Spark (the image's Java 17) and in dbt and holds the two together.

```
AIRFLOW_UID=$(id -u) docker compose up -d --build        # the app on :5000, Airflow on :8080
docker compose exec airflow airflow dags trigger refresh_trade
```

`AIRFLOW_UID` is the owner of `data/` on the host, so the tasks can write there. Progress: open
http://127.0.0.1:8080 (user `admin`; the password is in `docker compose logs airflow`, on the line
"Password for user 'admin'", and kept in the `airflow-home` volume), then `refresh_trade` and its Grid view: one
square per partner task, green when done, orange while waiting to retry, red when it gave up. The partners that
never came in, each with the reason of its last try, are in `data/comtrade/gaps.csv` once `merge` has run. If the
container stops, `docker compose up -d` starts it again, and triggering `refresh_trade` again costs no call for the
partners already in the cache. The throttle pause and the retry waits are environment variables with the DAG's
values as defaults: `TRADE_PAUSE` (5 s), `TRADE_RETRIES` (6), `TRADE_RETRY_DELAY` (120 s) and
`TRADE_MAX_RETRY_DELAY` (1,800 s), for example `TRADE_PAUSE=8 docker compose up -d`; `TRADE_PARTNERS=FRA,ITA`
or `TRADE_TOP_N=40` limits the fetch. When the run is over, `docker compose build app && docker compose up -d app` puts the new data
in the app.

What has been run here, on an ARM Mac with Colima: both images build (the app image is 437 MB, the Airflow image
2.44 GB); `scripts/smoke_test.py --base` passes against the app container and its healthcheck, which asks for the
home page, turns healthy. With the existing answers copied into the cache volume and `TRADE_PARTNERS=CAN`, a run
triggered in the Airflow container finished its five tasks in 25 seconds: Canada's 4,581 codes came from the
cache with no new call, the merge wrote 34,502 rows for the nine partners and listed the other 225 in `gaps.csv`,
and `shares` wrote 144 rows for nine partners, the same as the stored file. That run was then undone.

The run of the 40 largest, on the same Mac on 11 December 2026: the 338 answers of earlier runs were copied into a
new `comtrade-cache` volume, then

```
TRADE_TOP_N=40 AIRFLOW_UID=$(id -u) docker compose up -d airflow
docker compose exec airflow airflow dags trigger refresh_trade
```

The run was triggered at 13:03:28 UTC and ended at 14:27:49: **1 hour 24 minutes** of wall-clock time. The 40
fetch tasks ran in import order. Ten partners came from the cache with no call; the throttle let 18 more through
at about a minute and a half each and answered HTTP 403 from the 28th (Austria, 13:30). The twelve partners that met
it (Austria, Bangladesh, Costa Rica, Denmark, Ecuador, Hungary, Cambodia, Peru, Poland, Saudi Arabia, Sweden, South
Africa) each failed four tries with waits of 2, 4, 8 and 16 minutes and all came in at the fifth, from 14:05 to
14:27. Comtrade was asked 405 times: 357 answers, now 695 in the volume, and 48 refusals. All 40 came in; `gaps.csv`
lists the other 194 (193 "not fetched yet", the US Virgin Islands without a code). The merge wrote 100,922 codes
(34,502 before); then `history` took 12 seconds, `shares` 16 seconds for 637 rows of covered shares, 637 of
ordinary rates and 21,692 unit values (14,567 with an AVE), and `report` flagged seven partners whose codes fall
more than 5% short of the IMF total: Singapore (84.3%), the Netherlands (85.1%), Australia (88.1%), Switzerland
(91.3%), the United Kingdom and Ireland (91.8%) and Costa Rica (93.6%). For Singapore the gap is Comtrade's chapter
99, "commodities not specified" ($6.70 billion, where the US reports its chapters 98 and 99, such as US goods
returned), which no code of chapters 1 to 97 asks for ([docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md), part 13).
The Spark output written in Docker is what the jobs write locally and agrees with the SQLite queries for all 40
partners (the tests below). The other 194 partners, each below Ecuador's $9.0 billion of 2025, waited for the runs
below.

The last 65 refused partners and chapter 99, on the same Mac on 12 December 2026. The run over every partner that
started on 11 December at 22:04 UTC got the answers of the last 65 partners Comtrade had refused, between 00:36 and
11:15 UTC on 12 December after stretches of HTTP 403, and kept them in the `comtrade-cache` volume, but they had not
been merged into the stored files. The run that merged them took the 66 partners of `gaps.csv` as its list:

```
TRADE_PARTNERS=ABW,AFG,AZE,...,YEM AIRFLOW_UID=$(id -u) docker compose up -d --build airflow     # the 66 of gaps.csv
docker compose exec airflow airflow dags trigger refresh_trade
```

It was triggered at 13:52:11 UTC and ended at 14:11:13: **19 minutes** of wall-clock time, of which 8 minutes 9
seconds (14:02:22 to 14:10:31) were the stop described next. The 65 fetch tasks read their answers from the volume with no new call, and
`fetch_VIR` failed at once (no Comtrade code); `merge` ran at 13:53:18. `chapter_99` asked for each partner's
chapter 99 total, largest first, from 13:53:31 to 14:02:22 (8 minutes 51 seconds): 57 new calls, the others
answered from the volume, no refusal. `history` was killed twice: dbt's DuckDB ceiling (6 GB by default) was above
the 5.8 GB of the Colima VM, and at 2 GB and 3.5 GB the mart `scenario_list_coverage` ran out of memory, because an
ordered sum kept every code of every partner once per list. The mart now sums the imports once per partner and group
and the listed dollars over the codes a list names only (the result is the same to the cent; the build needs under
2 GB), and `docker-compose.yml` sets `TARIFF_WAREHOUSE_MEMORY=2500MB`. Cleared, `history` (18 seconds), `shares` (22
seconds) and `report` (under a second) ran from 14:10:31 to 14:11:13. Since then `gaps.csv` lists only the US Virgin
Islands, whose one Comtrade code ended in 1980. 233 of 234 partners have a file, 217 with trade (154,337 codes; 16
answered with no US imports, among them Puerto Rico, which is inside the US customs territory), and every one has a
chapter 99 figure in `data/comtrade/chapter99.csv`. In `coverage_report.csv`, 42 partners' codes fall more than 5%
short of the IMF total; chapter 99 closes the gap of 34 of them, among them the seven of the 40 largest (Singapore:
$34.01 billion of codes plus $6.70 billion of chapter 99 is 100.9% of the IMF's $40.34 billion). The 57 partners
still flagged are all above the IMF total with chapter 99, none below, so no partner's download is short; for those,
Comtrade and the IMF count differently (the note of each row says which case it is). Why, partner by partner, is
the dbt mart `comtrade_imf_reconciliation`: seven bridges in whole dollars from the IMF figure to the codes
(partner attribution, revision vintage, valuation basis, HTS chapter 98, the HTS 9999.95 low-value estimate, the
rest of Comtrade's chapter 99, unexplained remainder), held by a dbt test to add up exactly for each of 203 partners.
Every value Comtrade publishes for US imports is CIF (freight and insurance to the US port included) and the IMF's
US figure is the customs value, so for 56 of the 57 the reason is valuation basis (Fiji, 138.2%: $99,478,650 of
freight and insurance on $259,299,981 of goods), and for Serbia partner attribution (Comtrade's Serbia takes in
Kosovo, $102,535,262). Each has an unexplained remainder of $0; only Canada, not flagged, has one ($81,700,422).
Those 57 are the flags at CIF, kept as `flagged_cif` and `reason_cif`. The report now flags on the codes and
chapter 99 at FOB (`flagged`): each code times its own FOB / CIF from Census's import charges
(`data/comtrade/freight_by_code.csv`, below) and chapter 99 times the partner's over all goods, from the dbt model
`int_valuation_basis` (`data/comtrade/valuation_basis.csv`; Fiji 0.7227, the world 0.9721), so customs value is set
against customs value. At FOB five partners are flagged: Serbia (112.94%, Kosovo), and Australia (93.21%), Samoa
(92.13%), the Solomon Islands (94.60%) and Palau (94.82%), whose Comtrade copy of the US customs value is lower than
the IMF's (revision vintage, -$1,074,137,022, -$524,717, -$55,484 and -$21,678); freight had hidden their gaps at
CIF. On one ratio per partner, before freight by code, only the first three were flagged. `reason`, `reason_usd` and `unexplained_usd`
give the reason at FOB, the largest bridge once valuation is taken out. Panama and Fiji are worked by hand in
`docs/HOW_IT_WORKS.md` and in `tests/test_comtrade_reconciliation.py`, Australia and Samoa at FOB in
`tests/test_valuation_basis.py`. The 63 new partners with trade
join the every-origin scenario on their own WITS groups, and Estonia and Cyprus, named by the EU's heading, on their
own covered shares (86 partners, was 84); no partner with trade lacks a WITS table except Taiwan.
**The event study with Airflow (`airflow/dags/refresh_markets.py`).** The markets refresh has a DAG of its own in
the same image: `fetch` (the French factors and the 12- and 49-industry daily files, into the `french-cache`
volume; 3 retries waiting 1, 2 and 4 minutes, in the one-slot pool `french`, which the image creates beside
`comtrade`), `events` (both event studies), then the five placebo designs as six parallel tasks (`placebo_any`,
`placebo_matched`, `placebo_volatility_matched`, and for the pre-event window `placebo_shifted`, the real windows
moved back, `placebo_shifted_forward`, moved on, and `placebo_grouped_forward`, each group of windows that share
days moved on by its own offset), then `check`, which counts the shared days of every stored window
again with `sql/shared_event_days.sql` and numpy and writes `placebo.json` and `placebo_49.json` only if they agree.
The steps are `tariffatlas/market_refresh.py`; `python scripts/refresh.py events placebo` runs them in order without
Airflow. `MARKETS_RUNS` sets the placebo runs per design (2,000 when blank).

```
AIRFLOW_UID=$(id -u) docker compose up -d --build airflow
docker compose exec airflow airflow dags trigger refresh_markets
```

What has been run here, on the same Mac on 13 December 2026 (UTC): the image rebuilt, the container recreated with
the new `french-cache` volume (the image's start command created the pools `comtrade` and `french`), and
`refresh_markets` triggered at 05:58:23. It finished in **66 seconds**: `fetch` downloaded the three files in 4
seconds, `events` took under a second, the three placebo tasks started within 0.06 seconds of each other and took 8,
10 and 59 seconds (any day, matched to the market move, matched to each industry's volatility), and `check` took
0.1 seconds. The four files it wrote into `data/markets/` are byte for byte the ones the same steps of
`market_refresh.py` wrote without Airflow from the local cache of 10 and 12 December (the library's files are still the CRSP 202610 vintage); only the
manifest's dates changed. That docker run had three placebo tasks; the fourth, `placebo_shifted`, was added later
and has been run here by `python scripts/refresh.py placebo` (87 seconds for all four designs and both sets) and by
`tests/test_markets_dag.py` under Airflow 3.0.6 over made-up returns, not yet in the docker image. The same holds
for the fifth task, `placebo_shifted_forward`, added on 19 December 2026: `python scripts/refresh.py placebo` ran all
five tasks for both sets in 90 seconds, and the DAG test runs it under Airflow 3.0.6; it has not been run in the
docker image. The same again for the sixth, `placebo_grouped_forward`, added later on 19 December 2026: `python
scripts/refresh.py placebo` ran all six tasks for both sets in 96 seconds, and `tests/test_markets_dag.py` passed
under Airflow 3.0.6 on Python 3.12 with the six tasks run by `dag.test()`; not run in the docker image.

CI builds both images (no push), checks `docker compose config`, starts the app container and runs the smoke test
against it.

**Covered shares for every partner, with Spark (`tariffatlas/spark/covered_shares.py`).** The trade by code becomes
a covered share per partner and WITS product group: the part of the group's imports that no list of notes 50 and 52
for the partner's country-wide heading takes out (worked by hand in
[docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md), section 15). A PySpark job reads `data/comtrade/partners/*.csv`, splits
each 6-digit code's trade over its 8-digit subheadings, writes out the five prefixes a list entry could have
('' and the first 2, 4, 6 and 8 digits) and joins them to the 10,877 entries on equality, maps chapters to the 16
WITS groups, and writes imports, listed and conditional dollars and the two shares to
`data/comtrade/covered_shares.csv`. The country scenarios, the ranking and the diversion pages read that file for
every partner it has; a partner without a row keeps the coverage assumption and its pages say so. For Canada and
Mexico a second step, `tariffatlas/spark/covered_shares_hts10.py`, measures each code by the dollars of its listed
10-digit lines over the latest 12 months instead of the even split, in every chapter (`--chapters`, 01 to 97 by
default), from Census's monthly files by 10-digit number (`scripts/refresh.py census_hts10_all`,
`data/census/usmca_monthly_hts10_all/`), the seven entries of note 52(b) that name a single line included. It writes
both shares side by side for every code to `data/comtrade/covered_share_codes.csv` (7,893 of 8,559 codes by line) and
rewrites the two partners' rows, each marked by its basis (`10-digit lines` or `even split`). Mexico's unwrought
silver (7106.91) is 100% listed by line, not 50%, and Canada's Stone and Glass covered share falls from 34.54% to
19.04% (HOW_IT_WORKS, section 19). The dbt model `int_note52_code_shares` takes the same line shares, the mart
`note52_covered_shares` sets out the groups on Census's trade with each group's basis and the share of its dollars
read by line, one dbt test holds every chapter's lines to Census's 6-digit monthly files to the dollar and another the
Spark file to the dbt lines within a cent. The country page names the basis of each group. Spark runs in
local mode inside Python (no cluster, no account) and needs Java 17 or 21:

```
.venv/bin/pip install -r spark/requirements.txt
JAVA_HOME=/path/to/jdk-17 .venv/bin/python -m tariffatlas.spark                       # the eleven jobs in order
JAVA_HOME=/path/to/jdk-17 .venv/bin/python -m tariffatlas.spark.unit_values --base data  # one job, on any folder like data/
```

**The ordinary rate of each partner's own goods (`tariffatlas/spark/ordinary_rates.py`).** In the same Spark
session, the job joins each partner's trade by code to the line that prints the ordinary rate of each 8-digit
subheading in chapters 1 to 97, splits each code's trade evenly over its subheadings, and writes per partner and
group the simple and the trade-weighted average of the ad valorem rates (Free and plain percentages) to
`data/comtrade/ordinary_rates.csv`. Specific and compound rates (cents per kilogram) are not turned into
percentages: their trade is counted apart and each such subheading is listed with its rate and trade in
`data/comtrade/non_ad_valorem.csv`. The same figure is a plain SQL file over SQLite,
`tariffatlas/sql/ordinary_rates.sql`, and a test holds the Spark output to it within 0.01 points for every group of
the 40 partners. Another test works three subheadings and two groups by hand
([docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md), section 17). Taiwan's country scenario, diversion page and
every-origin row now start from these averages.

**Ad valorem equivalents of the rates per unit (`tariffatlas/spark/unit_values.py`).** The Comtrade reader now keeps,
with each code's value, its net weight in kilograms and its quantity with Comtrade's unit code (items, liters,
kilograms, dozens), rebuilt for the first nine partners from the cached answers with every value unchanged. A third Spark
job reads each subheading of `non_ad_valorem.csv`, splits its rate into an amount per kg, item, dozen or liter and
the percentage of a compound rate, takes the code's net weight (for kg) or its quantity only when Comtrade's unit is
the rate's own, and writes the unit value (trade / quantity) and the AVE (amount per unit / unit value x 100, plus the
percentage) to `data/comtrade/unit_values.csv`. A line in another unit or form keeps no AVE and gets its reason; a
line whose unit value is that of a 6-digit code spread over several subheadings is flagged. `ordinary_rates.csv`
gains the simple and trade-weighted averages with the AVEs beside the ad-valorem-only ones, and Taiwan's scenarios
use them. `tariffatlas/sql/unit_values.sql` computes every AVE again in SQLite; the two agree within 0.01 points on
all 21,692 lines of the 40 partners. Tests work a rate per kilogram, per item, per dozen, per liter and a compound rate by hand, a unit
mismatch listed with its reason, and one group's averages with AVE
([docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md), section 17, with one real line worked by hand).

**The AVEs at FOB.** Comtrade's unit values are CIF, but US duty is charged on the customs value (19 USC 1401a,
the price without international freight and insurance), so an AVE taken from a CIF unit value is low by the
partner's freight share. `ordinary_rates.py` and `ordinary_rates.sql` now write each partner's FOB / CIF from
`data/comtrade/totals.csv` into `ordinary_rates.csv` (`fob_to_cif`), and `unit_values.py` and `unit_values.sql`
multiply each 6-digit unit value by it before dividing; `unit_values.csv` keeps `unit_value_cif_usd` and `ave_cif`
beside the FOB columns. Fiji's mineral water (2201.10.00, 0.26 cents a liter, $0.9333 a liter at CIF) goes from
0.2786% to 0.3855%, 38.4% higher, its freight share; over all 27,370 AVEs the trade-weighted average goes from 4.82%
to 4.90%. Census's 10-digit values are customs value already, so `unit_values_hts8.py` and its SQL are unchanged;
its `ave_hs6` comparison column is now the FOB AVE. Spark and SQLite agree within 0.01 points on every AVE, at FOB
and at CIF. The country page states the basis and its CSV export gains `ave_valuation_basis` and `fob_to_cif`
([docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md), section 13, "Like for like").

**Freight by code (`tariffatlas/spark/freight_by_code.py`, the dbt mart `freight_by_code`).** One ratio per partner
puts the same freight on every dollar a country sells, but freight is paid by weight and volume: Fiji's bottled
water (2201.90) came in carrying $87,748,964 of charges on $149,821,259 of customs value (58.6%), its raw cane sugar
(1701.14) $196,074 on $9,707,358 (2.0%), against 38.4% for Fiji over all goods. `scripts/refresh.py census_charges`
reads every country's general imports by 10-digit line at customs value, import charges and CIF value from Census's
December 2023 and 2025 files (`data/census/charges_hts10.csv`, 688,078 lines, matching each country's Census total
to the dollar). The dbt models `stg_census_charges`, `int_census_charges_hs6` and `freight_by_code` give each
partner and 6-digit code its own FOB / CIF, customs value over CIF of its lines, and fall back to the partner's ratio
from `int_valuation_basis` only where Census has no line of the code from the partner (654 of 154,337 codes,
$883,800,807 of $3.04 trillion), with the reason; dbt tests hold every country's codes to its Census total within a
dollar, CIF to customs value plus charges on every line, and every ratio between 0 and 1, and a file missing one
line fails the build. A sixth PySpark job, `freight_by_code.py`, writes the same 154,337 rows to
`data/comtrade/freight_by_code.csv` (held to the mart within 1e-12 on every ratio); it runs after covered_shares,
and `ordinary_rates.py`, `unit_values.py` and their SQLite twins read it (SQLite adds Census's lines up by code in
the table `census_charge`). Fiji's mineral water (2201.10.00) is now 0.3038% (its own line: $5,004 of charges on
$55,254, 0.9170), where Fiji's one ratio gave 0.3855% and CIF 0.2786%; its raw cane sugar (1701.14.50, 33.87¢/kg)
48.01% instead of 65.11%. Over all 27,370 AVEs the trade-weighted AVE goes from 4.90% to 4.94%, and Spark and SQLite
agree within 0.01 points on every one. `ordinary_rates.csv`'s `fob_to_cif` is now each group's codes at FOB over
the same at CIF, the country page and the table of lines at rates per unit show each code's ratio, and the coverage
report scales each code by its own (`codes_fob_to_cif`). The Airflow task `census_charges` of `refresh_trade`
fetches the file and builds the mart with its tests before the history; on Snowflake the file lands in
`RAW.CENSUS_CHARGES` (below), appended by one COPY INTO (`dbt run-operation load_census_charges`; written and
compiled, never run against Snowflake), and the Databricks task and its Terraform twin were written and checked by
the tests below and `terraform test`, never run on Databricks ([docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md),
section 13, "Freight by code").

**Ad valorem equivalents by 8-digit subheading (`tariffatlas/spark/unit_values_hts8.py`).** Comtrade's unit value is
one per 6-digit code, so cheap and dear subheadings below it share it. `scripts/refresh.py census_units` reads the
December 2025 Census file at 10 digits with both quantities and their units (kilograms, number, dozens, liters,
proof liters, barrels) and keeps every country's lines under the subheadings at a rate per unit. A fourth Spark job
adds them up to each subheading, counting only the lines with a quantity in the rate's unit (barrels also from liters,
42 US gallons each; never from kilograms, which would need a density, nor proof liters from liters, which would need
an alcohol strength; such a line is listed with that reason), and writes each subheading's unit value and AVE, the
6-digit AVE beside it, to `data/comtrade/unit_values_hts8.csv`. Rates per barrel and per proof liter, and grape
must's 4.4¢/liter + 31.4¢/pf. liter, now get an AVE, and so do rates per pair (footwear, 90¢/pr. + 20%), per square
meter (float glass), per gross or line per gross (pencils, buttons), per thousand (bulbs, pins) and per kilogram of
a content where Census counts content kilograms (molybdenum, tungsten, lead, magnesium), of total sugars or of clean
wool; a content Census gives only as net weight keeps its reason. Rates per metric ton take Census's tons, and
rates per kg "on entire contents of container" (canned beans and vegetables) its net kilograms. A rate on two metal
contents and the watch rates on the case, strap and battery are measured line by line: Census reports each metal's
content kilograms and each part of a watch (movement, case, strap, battery) on a 10-digit line of its own, so each
amount or percentage is charged on its own line. Rates per kg on drained weight or on contents and container keep
the reason that Census's net weight is neither weight.
`ordinary_rates.csv` gains four columns of averages with these AVEs beside the others, and three more: the share of
each group's trade the averages by code and by subheading cover, and `scenario_basis`, the one a scenario from trade
by code starts from (by subheading when it covers at least as much as by code, less one percentage point; 2,319 of
2,802 rows). The country page shows both levels, both coverages and which average it used and why. Of 39,354 listed
lines, 11,784 get an AVE by subheading ($277.2 billion of trade, $198.0 billion of it fuels per barrel; 232 lines per
pair, $2.03 billion, at a trade-weighted AVE of 41.46%; 517 watch lines, $5.19 billion, at 2.65%); 24,227 have no
Census imports from that partner in 2025, and each of the other 3,343 keeps its reason.
`tariffatlas/sql/unit_values_hts8.sql` gives the same AVEs in SQLite; the two agree within 0.01 points on all 11,784.
Tests work a rate per kilogram, per liter, per proof liter, per pair, per square meter, per kilogram of
molybdenum content, per ton, on two metals and on a watch's parts by hand from the stored Census quantities (Mexico,
Brazil, China, Canada), read 34 real Census
lines, and work barrels, liters to barrels, dozen pairs, items to gross, a rate of two amounts, the scenario
tolerance and the density, strength and content reasons on a small schedule ([docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md), section 17).

**The eleven jobs as a Databricks job (`databricks.yml`, `resources/trade_by_code_job.yml`).** Each job takes
`--base`, a folder laid out like `data/`, so the same code reads and writes the same CSVs on another file system.
The Databricks asset bundle defines one job of eleven tasks (covered_shares, freight_by_code, which also reads
`census/charges_hts10.csv` and `comtrade/totals.csv` under the base path, ordinary_rates, unit_values,
unit_values_hts8, which also reads `census/imports_hts10_units.csv` under the base path, list_sets, which waits
only for covered_shares and reads `list_sets/` under the base path, and covered_shares_hts10, which also waits only
for covered_shares, reads `census/usmca_monthly_hts10/` under the base path and rewrites Canada's and Mexico's rows of
`covered_shares.csv` from their 10-digit lines, and eu_listed_lines, which waits for no task and reads only
`eurostat/imports_from_us_cn8.csv` and `wto/notice_lines.csv` under the base path, and bound_rates, which waits for
no task and reads `wto/bound_lines.csv`, `wto/bound_places.csv`, `wto/bound_editions.csv`, the US exports of `wto/`,
and `hs/hs6_codes.csv` under the base path, with the seed `warehouse/seeds/hs_correlations.csv` of the bundle's files,
and usmca_claims_hts10, which waits for no task, reads `census/usmca_monthly_hts10_all/` under the base path and writes
`census/usmca_claims_hts10_all.csv`, and bound_unit_aves, which waits for no task, reads the bound lines,
`wto/us_exports_bound_weights.csv` and `wto/bound_exchange_rates.csv` under the base path and writes
`wto/bound_unit_aves.csv`) on one job cluster (Databricks Runtime 17.3, Spark 4), each task a file of `spark/jobs/` that takes the cluster's
Spark session and passes `--base` pointing at a Unity Catalog volume (`/Volumes/main/tariffatlas/data` by default).
The app has no Databricks code path; locally the jobs still run in Spark's local mode. What was run here: tests
parse the bundle and check the tasks, their order and that each entry point exists and calls its job, and run
`spark/jobs/unit_values.py` and `spark/jobs/unit_values_hts8.py` as plain scripts in local mode on a copy of the
data, which write the committed `unit_values.csv`, `unit_values_hts8.csv` and `ordinary_rates.csv` again byte for
byte; and run `spark/jobs/list_sets.py` the same way, whose parts are held to the dbt mart's on all 11,059 keys
within a cent; and run `spark/jobs/covered_shares.py` and then `spark/jobs/covered_shares_hts10.py` the same way on
Canada's and Mexico's files, which write the committed `covered_share_codes.csv` again byte for byte and their rows of
`covered_shares.csv` within a cent; and run `spark/jobs/eu_listed_lines.py` the same way on Germany's CN lines, which
writes Germany's rows of the committed `listed_codes.csv` and `listed_groups.csv` again line for line; and run
`spark/jobs/usmca_claims_hts10.py` the same way on the stored months of every chapter, which writes the committed
`usmca_claims_hts10_all.csv` again byte for byte. The list_sets, covered_shares_hts10, eu_listed_lines, bound_rates and
usmca_claims_hts10 tasks, their dependencies
and their Terraform twins were written for this
project and checked only by these tests, `terraform validate` and `terraform test` (a plan with mock providers); they
have never run on Databricks. The bundle was written for the Databricks CLI (`databricks bundle validate`,
`databricks bundle deploy`) but has never been validated by that CLI, deployed or run against a Databricks
workspace, since none was used for this project. The job takes the partner list as a job parameter, `partners` (a
comma list of ISO codes, the same as the DAG's `TRADE_PARTNERS`; empty for every file), which each task passes on as
`--partners {{job.parameters.partners}}`, so a run reads only those partner files; the Terraform job in `infra/`
declares the same parameter. Its default is the bundle variable `partners` (empty), so a deploy can set the long list
of a refetch, such as the 66 partners above (`databricks bundle deploy --var partners=ABW,AFG,...`, 263 characters);
the Terraform twin is `databricks_partners`, validated as capital ISO codes joined by commas, and a `terraform test`
run plans the job with the same 66-partner list. A second job parameter, `line_chapters`, names the chapters
`covered_shares_hts10` reads by 10-digit line (`--chapters {{job.parameters.line_chapters}}`, 01 to 97): its bundle
default is the variable `line_chapters`, its Terraform default the local `census_all_chapters` that also names the
Snowflake table's chapters, and `tests/test_databricks_bundle.py` checks the two name the same 97. Neither has been deployed or applied. Locally, `python -m tariffatlas.spark --partners GBR,FRA` does the same, and a test
checks that the files read are the ones named.

In the Docker run the three jobs wrote 637 rows of covered shares, 637 of ordinary rates (with 21,692 subheadings
at rates per unit) and 21,692 unit values (14,567 with an AVE) for the 40 stored partners in 16 seconds. A test
checks that its dollars equal the SQLite query `tariffatlas/sql/exempt_trade.sql` for Canada, Mexico and China to
the dollar, and another works a two-partner table by hand.

**The Snowflake objects and the Databricks job in Terraform (`infra/`; validated, never applied).** The Snowflake
target and the Databricks job are only usable if a team can create the same objects with the least privileges every
time. `infra/` is Terraform with two providers at exact versions (`Snowflake-Labs/snowflake` 1.0.5,
`databricks/databricks` 1.147.1) whose checksums are in `infra/.terraform.lock.hcl`. It creates:

| Object | Name | What for |
|---|---|---|
| Database and three schemas | `TARIFF_HISTORY`: `RAW`, `STAGING`, `MARTS` | the dbt layers: loaded files; staging models and snapshots; marts |
| Warehouse | `TARIFF_WH`, XSMALL, suspends after 60 idle seconds, resumes on the next query | dbt and the dashboards' queries |
| Resource monitor | `TARIFF_WH_MONITOR`, `monthly_credit_quota` credits a month (10 by default) | notifies at 80%, suspends the warehouse at 100%, and stops running queries at 110% |
| Internal stage and file formats | `RAW.TARIFF_FILES`, `RAW.TARIFF_CSV`, `RAW.TARIFF_JSON` | a copy of `data/` and `data/history/`; the formats COPY INTO reads them with |
| Table and file format of the monthly Census files | `RAW.CENSUS_MONTHLY` (year, month, partner, code, program, rate provision, kind and three amounts, typed, none null), `RAW.TARIFF_CENSUS_CSV` (refuses a line of another layout) | the months `usmca_claims_monthly` takes in; only ever added to |
| Table and file format of the monthly Census files by 10-digit number | `RAW.CENSUS_MONTHLY_HTS10` (year, month, partner, 10-digit number, program, rate provision, kind and three amounts, typed, none null), `RAW.TARIFF_CENSUS_MONTHLY_HTS10_CSV` (its own format; refuses a line of another layout) | the months `usmca_claims_monthly_hts10` takes in; only ever added to |
| Table and file format of the same files in every chapter | `RAW.CENSUS_MONTHLY_HTS10_ALL` (the same columns; its comment names the chapters of the local `census_all_chapters`, 01 to 97), `RAW.TARIFF_CENSUS_MONTHLY_HTS10_ALL_CSV` | the latest 12 months `int_note52_line_shares` reads; only ever added to (`load_census_months_hts10_all`) |
| Table and file format of the Census 10-digit lines | `RAW.CENSUS_HTS10` (partner, year, 10-digit number, dollars, typed, none null), `RAW.TARIFF_CENSUS_HTS10_CSV` (its own format; refuses a line of another layout) | the lines of chapters 44, 87 and 94 `stg_census_hts10` reads; only ever added to |
| Table and file format of Census's import charges | `RAW.CENSUS_CHARGES` (partner, year, 10-digit number, customs value, charges and CIF in whole dollars, typed, none null), `RAW.TARIFF_CENSUS_CHARGES_CSV` (its own format; refuses a line of another layout) | the lines `stg_census_charges` reads, from which `freight_by_code` gives each code its own FOB / CIF; only ever added to |
| Table and file format of the UK's cars under the quota by month | `RAW.CENSUS_QUOTA_MONTHLY` (quota heading, partner, year, month, 10-digit number, unit, vehicles and dollars, typed, none null), `RAW.TARIFF_CENSUS_QUOTA_MONTHLY_CSV` (its own format; refuses a line of another layout) | 2025's months, which `quota_fill_monthly` takes for the months of 2026 not yet published; replaced whole on each refresh, since every month of the year is read again |
| Table and file format of the UK's cars under the quota in 2026 | `RAW.CENSUS_QUOTA_YEAR` (the same columns), `RAW.TARIFF_CENSUS_QUOTA_YEAR_CSV` (its own format) | 2026's published months, which `quota_fill_monthly` fills the quota with first; replaced whole on each refresh |
| Table and file format of the Spark code shares | `RAW.COVERED_SHARE_CODES` (partner, year, heading, 6-digit code, basis, Comtrade dollars, subheadings, even split, lines, line dollars, line share, shares used, window; only the line share may be null), `RAW.TARIFF_COVERED_SHARE_CODES_CSV` (its own format; an empty field loads as NULL) | the shares of note 52's lists by code the Spark step `covered_shares_hts10` writes, each code by 10-digit line or even split; replaced whole on each run; a dbt test holds its line shares to `int_note52_code_shares` |
| Table and file format of the Spark claims by line | `RAW.USMCA_CLAIMS_HTS10_SPARK` (year, month, partner, 10-digit number, 6-digit code, imports, claimed, claimed but dutiable, program free and dutiable dollars, typed, none null), `RAW.TARIFF_USMCA_CLAIMS_HTS10_SPARK_CSV` (its own format) | the sums the Spark job `usmca_claims_hts10` writes; replaced whole on each run; a dbt test holds them to `usmca_claims_monthly_hts10_all` within a cent |
| Table and file format of Eurostat's CN lines | `RAW.EUROSTAT_CN8` (member, year, 8-digit CN line, 6-digit code, euros, typed, none null), `RAW.TARIFF_EUROSTAT_CN8_CSV` (its own format) | each EU member's imports from the US by CN line, which `int_eu_listed_codes` splits each listed code by; replaced whole on each refresh |
| Tables and file format of Census's exports to the EU | `RAW.CENSUS_EXPORTS_SB8` (partner, year, 8-digit Schedule B line, 6-digit code, dollars, typed, none null), `RAW.CENSUS_EXPORTS_HS6` (partner, year, 6-digit code, dollars), `RAW.TARIFF_CENSUS_EXPORTS_CSV` (their format) | US exports to each EU member by Schedule B line and by code, which `int_eu_listed_codes_us_side` splits each listed code by from the US side; replaced whole on each refresh |
| Table and file format of Comtrade's totals | `RAW.COMTRADE_TOTALS` (partner, Comtrade code, year, dollars at CIF and at FOB, typed, none null), `RAW.TARIFF_COMTRADE_TOTALS_CSV` (its own format) | the totals `int_valuation_basis` takes each partner's FOB / CIF from; replaced whole on each refresh, since Comtrade answers a year in one call |
| Role `LOADER` | usage on the warehouse, database and `RAW`, create table in `RAW`, read and write on the stage, insert and select on `RAW.CENSUS_MONTHLY`, `RAW.CENSUS_MONTHLY_HTS10`, `RAW.CENSUS_MONTHLY_HTS10_ALL`, `RAW.CENSUS_HTS10` and `RAW.CENSUS_CHARGES`, insert, select and truncate on `RAW.COMTRADE_TOTALS`, `RAW.CENSUS_QUOTA_MONTHLY`, `RAW.CENSUS_QUOTA_YEAR`, `RAW.COVERED_SHARE_CODES`, `RAW.USMCA_CLAIMS_HTS10_SPARK`, `RAW.WTO_NOTICE_LINES`, `RAW.EUROSTAT_CN8`, `RAW.CENSUS_EXPORTS_SB8` and `RAW.CENSUS_EXPORTS_HS6` (the only truncates granted), and their file formats | `load_stored_files`, `load_census_months`, `load_census_months_hts10`, `load_census_months_hts10_all`, `load_census_hts10`, `load_census_charges`, `load_census_quota_monthly`, `load_census_quota_year`, `load_covered_share_codes`, `load_usmca_claims_hts10_spark`, `load_comtrade_totals`, `load_wto_notice_lines`, `load_eurostat_cn8`, `load_census_exports` |
| Role `TRANSFORMER` | the same usage, select on the tables of `RAW` (and by name on `RAW.CENSUS_MONTHLY`, `RAW.CENSUS_MONTHLY_HTS10`, `RAW.CENSUS_MONTHLY_HTS10_ALL`, `RAW.CENSUS_HTS10`, `RAW.CENSUS_CHARGES`, `RAW.CENSUS_QUOTA_MONTHLY`, `RAW.CENSUS_QUOTA_YEAR`, `RAW.COVERED_SHARE_CODES`, `RAW.USMCA_CLAIMS_HTS10_SPARK`, `RAW.WTO_NOTICE_LINES`, `RAW.EUROSTAT_CN8`, `RAW.CENSUS_EXPORTS_SB8`, `RAW.CENSUS_EXPORTS_HS6` and `RAW.COMTRADE_TOTALS`, so the grants do not depend on the order objects are created in), read on the stage, create table and view in `STAGING` and `MARTS` | dbt (the profile's default role); the incremental model needs nothing more, since it merges into its own table in `MARTS` |
| Role `READER` | usage on the warehouse, database and `MARTS`, select on its tables and views (now and future) | Tableau and Power BI |
| Databricks job | `tariffatlas trade by code`: the bundle's eleven tasks on one job cluster of `databricks_num_workers` workers (1) of `databricks_node_type_id` (`m5d.large`), Runtime 17.3, checked out from this repository | the same job as `databricks.yml`, for a team that keeps jobs in Terraform; use one or the other |

No credential is in the configuration: each provider reads its own environment variables (`SNOWFLAKE_*` with
`SNOWFLAKE_ROLE=ACCOUNTADMIN`, since only that role may create a resource monitor; `DATABRICKS_HOST` and
`DATABRICKS_TOKEN`). Every variable has a description and a validation (a whole credit quota from 1 to 1,000, 1 to 8
workers, a Runtime 17 or later, a base path under `/Volumes/`, a partner list of capital ISO codes joined by commas). The outputs are the names dbt's profile needs
(`dbt_snowflake_env`, `dbt_vars`, `roles`, `schemas`) and the `--var` values of the bundle (`bundle_vars`). Users are
granted the roles by hand, and the Unity Catalog volume the job reads and writes (`/Volumes/main/tariffatlas/data`
by default) is not created here.

What it costs at the default sizes, in the units each vendor bills: an XSMALL warehouse uses 1 Snowflake credit per
hour it runs, billed by the second with at least 60 seconds each time it resumes, and the monitor suspends it once
10 credits are used in a month and stops the queries still running at 11, so the warehouse spends at most about 11
credits a month (a monitor acts shortly after a threshold is crossed, not to the second). The stage holds the 33
files the load reads (11 stored files, 3 history files and 19 monthly Census files), 30.9 MB here, billed as storage. The database and roles cost nothing by themselves. The Databricks job costs only while it runs: a driver and one worker of m5d.large,
billed in Databricks units at the Jobs Compute rate plus the cloud provider's price of two instances. The dollar
price of a credit or a Databricks unit depends on the edition, cloud, region and contract, so none is given here; the
job's run time on Databricks has never been measured (locally the four jobs take about 19 seconds for the 99 stored partners, Spark's start included; the DAG's `shares` task took 22 seconds for 233 partner files in Docker on 12 December 2026).

What was run here: `terraform fmt -check`, `terraform init -backend=false` and `terraform validate`, which download
the providers and sign in nowhere, and `terraform test` (`infra/tests/plan.tftest.hcl`), which plans against mocked
providers: the plan at the default sizes, with a bigger cluster and with the 66-partner list as the job parameter's
default, the Census table with its columns, format and the two grants on it, and five values the validations refuse
(9 runs; the last run here was on 12 December 2026, with Terraform 1.17.3 in its Docker image, the lock file left
out because it records the checksums of the platforms CI uses). CI runs all four, in a job that checks out only
`infra/` and the top-level files (a sparse checkout that downloads 188 KiB in a local shallow clone instead of
41.2 MiB; `tests/test_ci.py` checks that no `.tf` file reads a file or calls a module outside `infra/`). Every CI job
checks out once more a minute after a failed checkout, since on 18 December 2026 the terraform job on main failed
before any check ran when the fetch of main dropped on all of actions/checkout's own tries. `tests/test_infra.py` parses the `.tf` files and checks that the schemas are the dbt layers of
`warehouse/dbt_project.yml`, that the role, warehouse and database are the defaults of `warehouse/profiles.yml`,
that `READER` has no privilege but select and usage and none outside `MARTS`, that only `LOADER` writes to `RAW`,
that the Census table's columns are those of the monthly files and `TRANSFORMER` may only select from it, that
the warehouse suspends within 60 seconds, and that the job's task keys, order, files and cluster defaults are those of
`databricks.yml`. The configuration has never been applied: no Snowflake account and no Databricks workspace was
used for this project, so whether either accepts every object and grant is untested.

**Kept versions in a SharePoint document library (`tariffatlas/customs/sharepoint.py`, `sharepoint/`; never run
against a real tenant).** A kept version lives in the shipment page's link, which is fine for one broker; a team keeps
its files in SharePoint and asks each week which of them the latest proclamation has changed.
`scripts/sharepoint_library.py publish "<page link>" --entry-date YYYY-MM-DD` uploads a kept version's Excel workbook
and PowerPoint brief to a document library through Microsoft Graph (one PUT up to 4 MB, an upload session in pieces
of 3,276,800 bytes above it) and sets thirteen of the library's columns on each file: entry date, origin, HTS code, total duty and
fees, schedule date, the kept version's id (12 hex digits of SHA-256 of the sorted inputs and the schedule date), the
kept inputs, which file it is, *Changed since kept*, *What changed*, and *Exporter and producer* (the companies chosen
for the deposits, a Text column so that a view can filter the kept versions by company), *Drawback rule* (the
drawback rule of each chapter 99 heading and the paragraphs of the conditions its proclamation sets, a Note column)
and *Deposit rate* (a Note column, one line per order: the stored rate each deposit was worked out on, "Antidumping
A-588-815: company rate 24.27% for Onoda", or the all-others or country-wide rate when the company had none, or
"no stored rate for ..." when no stored notice gave the order a rate).
A kept link that carries a share exported publishes the workbook and the brief with that drawback claim.
`scripts/sharepoint_library.py publish-origin "<origin page link>" --entry-date YYYY-MM-DD` puts an origin check's
workbook and brief in the same library (*Document* "Origin workbook" or "Origin brief"), and for goods put up in a set
fills two more columns: *Set origin* (a Choice: every good traced, some goods typed, every good typed) and *Set goods*
(a Note, one line per good with its value, origin and how it was found, then the set's verdict); every origin check
also gets *Supplier costs used* (a Choice, Yes or No: whether a supplier's figures moved work done in the region out
of VNM under USMCA Article 4.11.3), so a team can filter the checks that rest on a supplier's statement, and
*Cumulation* (a Note, one line per material counted as originating by accumulation or cumulation, with its Party and
the article that counts it; blank when none was). Like the
other columns it is in `sharepoint/provisioning.xml` and was tested only against the fake transport, never on a
tenant. `scripts/sharepoint_library.py changed`
reads the library back page by page, works every kept version out again on today's stored data and marks it
*Changed* when its total differs or when the stored history records a change since its schedule date that can move
it (the same check as the shipment page's) or when the drawback rule or conditions in data/programs.json are no
longer the ones in its *Drawback rule* column, writing the two columns only where they differ. It also rewrites a
line of *Deposit rate* where the deposit was worked out on the all-others rate and the order now gives the company a
different rate of its own ("worked out on the all-others rate 70.23% for Onoda; the order now gives Onoda its own
rate, 24.27%, in notice 95-20929 ..."), or where it was worked out with no stored rate and the order now has one
("Countervailing C-560-831: worked out with no stored rate for PT Musim Mas ...; the order now gives PT Musim Mas
its own rate, 64.73%, in notice 2017-28480 ..."; a version published before such a line was written is found by the
missing line, since the column writes one for every stored rate it used), and marks the version *Changed*; it writes the column only where the file
does not already say so, and leaves files published before the column alone; it skips origin checks, which owe no
duty. `sharepoint/provisioning.xml`
is a PnP provisioning template of the library, its fifteen columns and two views (all versions; changed only), and
`sharepoint/changed-since-kept.column-format.json` is the column formatting that colours *Changed* red and
*Not changed* green with the reason on hover (the template carries the same JSON as the column's formatter).
The app signs in as an Entra ID app registration with a certificate (client credentials with a signed client
assertion, written with `cryptography`; no MSAL), and only when all of `SHAREPOINT_TENANT_ID`,
`SHAREPOINT_CLIENT_ID`, `SHAREPOINT_CERTIFICATE_PATH` and `SHAREPOINT_LIBRARY_URL` are set; any one missing is
named and nothing is sent, and with none set the versions stay in the link as before. When `SHAREPOINT_LIBRARY_URL`
is set, the shipment page links to the library beside "Keep this version". What was run here:
`tests/test_sharepoint.py` runs the publisher and the reader against a fake Graph transport that records each
request's URL, method, headers and body: the upload session of a 5,000,000-byte file (pieces 0-3276799 and
3276800-4999999, no bearer token on the session's address), the columns of case A of the
[worked example](docs/WORKED_EXAMPLE_SHIPMENT.md) with code 7326.90.86 (total 8,624.18), the *Exporter and producer*
of a lumber version (Absolute Lumber Products Ltd., once for both orders), the *Deposit rate* of a cement version
(written on publish; on review, written on the two files of a version worked out on Onoda's all-others rate and on
no file that already says so or predates the column), versions of biodiesel from Indonesia and polyester staple
fiber from China kept with no countervailing rate (flagged with the rate now read, a cement version beside them left
alone), the *Drawback rule* of a drone version
kept with 60% used to make exports and its workbook's refund of 2,786.58, a version flagged because its *Drawback rule*
predates the conditions of 2026-16979, the *Set origin* and *Set goods* of the CAFTA-DR set traced in
`tests/test_traced_sets.py` (every good traced, the gloves non-originating, 14.00%), the *Changed* flag of a
version kept before a heading change in a history written for the test, that the template's columns are exactly the
fields the code writes, and the client assertion signed by a certificate made in the test and checked with its
public key. This code has never been run against a real SharePoint tenant or Microsoft Graph: no tenant, app
registration or certificate was used for this project, the template has never been applied with PnP PowerShell, and
the column formatting has never been shown in SharePoint, so whether each request, column type and view is accepted
as written is untested.

Two sets of made-up data are labelled synthetic wherever they appear: the sample of shipments
(`scripts/make_synthetic_shipments.py`, stored in `data/synthetic`) and the returns that test the event study
(`scripts/make_synthetic_returns.py`). The fee limits and the manual-entry surcharge are those of fiscal 2027,
typed in from the [Federal Register notice](https://public-inspection.federalregister.gov/2026-15530.pdf); the APHIS
inspection fees of fiscal 2027 are typed in from the tables of
[7 CFR 354.3](https://www.ecfr.gov/current/title-7/section-354.3), and CBP's fees on carriers from table 1 of the
[same notice](https://www.federalregister.gov/documents/2026/07/31/2026-15530) (19 CFR 24.22), now read by the
program from the notice's text stored in `data/fees/cbp_dec_26-14.txt`; the exemptions of each arrival fee are quoted
from the texts of 19 CFR 24.22 and 7 CFR 354.3 stored beside it (eCFR, up to date as of 9 December 2026).

## Architecture

```mermaid
flowchart LR
  subgraph Public sources
    W[WITS tariffs] ; H[USITC HTS ch. 1-97 and 99, notes 50 and 52] ; F[Federal Register] ; B[World Bank] ; I[IMF IMTS] ; K[French returns] ; C[UN Comtrade by code] ; U[USMCA Annexes 4-A and 4-B]
  end
  W & H & F & B & I & K & U --> R["scripts/refresh.py<br>tariffatlas/sources/"]
  C --> AF["airflow/dags/refresh_trade.py<br>trade_refresh.py<br>one retrying task per partner<br>Docker, cache volume"]
  AF --> D
  D --> SP["spark/covered_shares.py<br>spark/covered_shares_hts10.py<br>spark/ordinary_rates.py<br>spark/unit_values.py<br>spark/unit_values_hts8.py<br>PySpark, local mode or a Databricks bundle<br>covered share, ordinary rate and AVE by group"]
  SP --> D
  R --> AF
  K --> AM["airflow/dags/refresh_markets.py<br>market_refresh.py<br>fetch, events, five placebo tasks in parallel, check"]
  AM --> E
  R --> E["events.py<br>event study, 12 and 49 industries"]
  E --> PL["placebo.py<br>placebo dates"]
  R --> WH["scripts/warehouse.py<br>warehouse/<br>dbt snapshots on DuckDB"]
  WH --> D
  WH --> TB["scripts/tableau_extract.py<br>Tableau Hyper API<br>star schema extract"]
  TB --> D
  WH --> PB["powerbi/<br>Power BI project, TMDL and DAX<br>over the same star"]
  R --> D[("data/<br>manifest.json")]
  E --> D
  PL --> D
  P["programs.py<br>status + quoted notice"] --> S
  D --> S["store.py<br>figure + citation"]
  D --> T["tariff_book.py<br>SQLite, tariffatlas/sql"]
  T --> S
  S --> CU["customs/<br>value, duty, fees, drawback, AD/CVD orders<br>rules of origin"]
  S --> M["impact.py, analysis.py<br>diversion.py, trade_shift.py<br>terms_of_trade.py, structure.py, ranking.py"]
  S --> RC["recorded.py<br>IMF imports by partner"]
  M & RC --> MC["model_check.py<br>model vs record"]
  D --> MT["significance.py<br>market_tests.py"]
  S --> Q["corpus.py, retrieval.py<br>question.py, answers.py, chat.py"]
  D --> HI["history.py<br>periods and changes"]
  L[Live feeds] --> N[news.py]
  CU & M & RC & MT & Q & N & HI --> X["web/<br>Flask pages, map, CSV"]
  MC & RC & MT --> RS["scripts/results.py<br>README findings"]
  X --> SH["scripts/smoke_test.py<br>scripts/screenshots.py"]
```

Stored data flows left to right: a download script is the only part that touches the internet (apart from the News
tab), every page reads the same store, and the scripts on the right check the running app and print the figures quoted
under Results.

| File | Job |
|---|---|
| `sources/` | one reader per source; fetching and parsing are separate |
| `programs.py` | which tariff action a heading belongs to, and whether it is running |
| `store.py` | stored data with a citation for each figure |
| `tariff_book.py`, `sql/` | chapters 1 to 97, the exemption lists of notes 50 and 52, US imports by code, the AD/CVD orders with their scope's HTS numbers and the deposit rate of each company and notice (the newest per company by a window query), and the USMCA rules of origin with their ways to qualify, codes and de minimis exceptions, in an in-memory SQLite database; schema and every query are plain `.sql` files |
| `impact.py` | price, quantity, duty and cost formulas; simulation; sensitivity |
| `analysis.py` | a country's scenario and the US industries it touches |
| `spark/covered_shares.py`, `spark/covered_shares_hts10.py`, `spark/freight_by_code.py`, `spark/ordinary_rates.py`, `spark/unit_values.py`, `spark/unit_values_hts8.py`, `spark/list_sets.py`, `spark/eu_listed_lines.py`, `spark/bound_rates.py`, `spark/usmca_claims_hts10.py` | the PySpark jobs that write each partner's covered share (Canada's and Mexico's by 10-digit line in the 13 claim chapters), each code's own FOB / CIF from Census's import charges, the simple and trade-weighted ordinary rate of its own goods by product group, and the ad valorem equivalents of its rates per unit from each 6-digit code's and each 8-digit subheading's unit value, and the exclusive parts of every set of lists by bitmask, and the EU's notified CN lines in each member's imports from the US by code and group, and the bound rates of every line by place and group, simple and trade-weighted, after walking each Schedule's codes to HS2022, and Canada's and Mexico's USMCA claims by month and 10-digit line in every chapter; each takes `--base` |
| `unit_rates.py` | the parts of a rate per unit (amount per kg, item, dozen or liter and a percentage) and which Comtrade unit may measure each |
| `../databricks.yml`, `../resources/`, `../spark/jobs/` | the Databricks asset bundle: the eleven jobs as one job of eleven tasks on a job cluster (never deployed) |
| `../infra/` | Terraform: the Snowflake database, schemas, warehouse, resource monitor, stage and roles, and the Databricks job (validated, never applied) |
| `customs/` | one module each for rates, valuation, fees, stacking, the entry worksheet, reading, batches, origins, drawback, versions, the SharePoint library of kept versions (`sharepoint.py`), regional value content, the USMCA tariff shift with de minimis, Party-specific items and accumulation, production in the region from a supplier's costs (`supplier_costs.py`, Article 4.11.3), its Excel workbook (`origin_workbook.py`), the automotive Appendix's four tests (`automotive.py`) and the origin brief (`origin_deck.py`), which deposit rate a producer and exporter pay, the Excel workbook (`workbook.py`) and the PowerPoint brief (`deck.py`) |
| `diversion.py`, `trade_shift.py` | single elasticity, two-level CES and SMART; the markets they run on |
| `terms_of_trade.py` | a large importer's gain from a tariff and the optimal tariff, the trade war, and the patience free trade needs under any punishment, with constant elasticities or straight lines |
| `scenario.py`, `scenario_workbook.py` | the scenario page's rows (country, product group, duty) read and checked, run by many-origin CES, and its Excel workbook of formulas over the rows |
| `terms_workbook.py` | the punishment table as an Excel workbook: live formulas over named inputs with straight lines, the page's values with constant elasticities |
| `structure.py`, `ranking.py` | what an average hides; all countries under one question |
| `recorded.py` | recorded US imports by partner: change and share between two years |
| `model_check.py` | the every-origin model against recorded imports: rank correlation and direction |
| `history.py` | the dated history in `data/history/`: the state on a date and the changes between two dates, in plain Python |
| `../warehouse/` | the dbt project that writes that history: staging models, two seeds, three snapshots, the `changes_between`, `binding_overhang`, `scenario_list_coverage`, `list_pair_overlap`, `list_triple_overlap`, `usmca_claimed_share`, `usmca_claimed_share_recent` and `vehicles_wood_off_lists` models, the incremental `usmca_claims_monthly` and `usmca_claims_monthly_hts10`, the Tableau models, macros with a DuckDB and a Snowflake version, tests |
| `../scripts/tableau_extract.py` | writes the Tableau models into `data/tableau/tariff_history.hyper` with the Hyper API |
| `../powerbi/` | the Power BI project: the model in TMDL with its DAX measures and M queries (CSV or Snowflake), and a report of five pages (never opened in Power BI) |
| `binding.py` | the binding overhang and its flags, the same rules as the dbt mart |
| `events.py`, `sql/shared_event_days.sql` | event study over two windows (signing day and next; 10 days before signing or a dated announcement), with the t test, a calendar-time portfolio and a t test adjusted for shared days; numpy and the SQL query must count shared days the same |
| `placebo.py` | the same study on random days outside every event window, any such day, days matched to the decile of the market move, and per industry days matched to the decile of its own volatility over the 60 days ending 11 before the window (numpy, checked against `sql/pre_event_volatility.sql` in SQLite to 1e-9), and for the pre-event window the real windows moved together by one random offset, back and on as two designs (shared days of every offset counted by numpy and `sql/shared_event_days.sql`, moved days on a real window or past the data's end by numpy and `sql/moved_window_days.sql`): percentiles, empirical p-values and the share of placebo averages beyond the real one |
| `significance.py`, `market_tests.py` | p-values, rank tests, corrections; the stored study put through them, corrected over all averages of the set of industries chosen |
| `market_refresh.py` | the steps of the markets refresh for the 12 and the 49 industries (fetch, events, one placebo design, the check of shared days that writes the placebo files), run by `scripts/refresh.py` and `airflow/dags/refresh_markets.py` |
| `retrieval.py`, `question.py`, `answers.py`, `chat.py` | BM25 search; reading a question (one or two countries); the cited answer lines; the question box, which picks the first rule that answers |
| `comparison.py` | the figures of two countries side by side, shared by the Two countries page and the question box |
| `news.py` | live feeds and their states |
| `web/` | one blueprint per subject, map (vendored D3) with the trade-flow lines of `web/flowdata.py`, exports |

A plain-language explanation is in [docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md). Three cases are worked by hand: a
[shipment](docs/WORKED_EXAMPLE_SHIPMENT.md), a [diversion](docs/WORKED_EXAMPLE_DIVERSION.md) and a
[good's origin](docs/WORKED_EXAMPLE_ORIGIN.md). Next steps are below and in full in
[docs/ROADMAP.md](docs/ROADMAP.md).

## Results

A $50,000 FOB shipment from China at an ordinary rate of 3%, by sea (the screenshot above), owes $7,985.70: $1,500.00
ordinary duty, $6,250.00 under heading 9903.05.31 (12.5 points), a $173.20 processing fee and a $62.50 harbor fee.
The same goods from Germany would owe $5,235.70. `.venv/bin/python scripts/smoke_test.py` starts the app and checks
this figure, among others.
The Excel export of each worksheet gives the same $7,985.70 and $5,235.70 when its formulas are worked out, and the
batch workbook of the 60 synthetic shipments totals $433,722.28, the figure the page prints
(`tests/test_workbook.py`, which works the formulas out with its own small evaluator; Excel and LibreOffice were not
available, so the files were never opened in either).
The origin workbook of the electric fork-lift truck in [docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md) (US line
8427.10.40, Party-specific item 8427.10.aa) reaches the page's verdict by its formulas: does not meet, at 56.00% by
transaction value and 48.24% by net cost, and meets with its Accumulation switch at 1 (66.00% and 60.00%)
(`tests/test_origin_workbook.py`, through the same evaluator).
The punishment workbook of the optimal-tariff page with straight lines (every elasticity 1, a punishment of 200% of
the optimal tariff) gives d = 0.375 by its formulas, as the page and the hand calculation do, and each of the 211 rows
of the default sides' table matches the page to 4 decimals (`tests/test_terms_workbook.py`, through the same
evaluator).
The boiler part of 8402.90 with a shell machined by a Mexican supplier (Article 4.11.3, in
[docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md)) scores 65.00% by transaction value and 56.25% by net cost (VNM 3,500,
was 6,500 at 35.00% and 18.75%) on the page, by the workbook's formulas and on the brief's slide, and the same shell
from a Chinese supplier changes nothing (`tests/test_supplier_costs.py`).
The PowerPoint brief of each worked example in [docs/WORKED_EXAMPLE_SHIPMENT.md](docs/WORKED_EXAMPLE_SHIPMENT.md)
(cases A, B, C, D, F and G) carries the same amounts to the cent in its chart and its table, and the brief of the 60
synthetic shipments sums to the same $433,722.28 (`tests/test_deck.py`, which opens each file with python-pptx and
also checks that every link on the shipment page is on its sources slides). PowerPoint and LibreOffice were not
available here, so the decks were read back with python-pptx only, never opened in either program.
The invented passenger vehicle of the automotive section of [docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md) meets the
Appendix's four tests at 75% regional value content, a 78% super-core, 72% steel, 75% aluminum and 41% labor value
content; bought with 65% originating steel, or at 38% labor value content, it fails, and as a light truck at 44% it
fails (45% asked). The page, the Automotive sheet of its workbook (through the formula evaluator) and the table of its
PowerPoint brief give the same figures and results (`tests/test_automotive_appendix.py`).

Command: `.venv/bin/python benchmarks/run.py` (run on 2026-12-21, Python 3.9.6, Darwin arm64). Times depend on the computer.

| Measure | Result |
|---|---|
| Chatbot: answerable questions answered from an expected source | 47 of 49 |
| Chatbot: expected source is the first line | 46 of 49 |
| Chatbot: questions outside the sources that were refused | 11 of 13 |
| Chatbot: answer lines without a citation | 0 |
| Chatbot, the 50 questions frozen on 2026-12-21: answered from an expected source / first line / refused | 37 of 39 / 36 of 39 / 9 of 11 |
| Chatbot: time per question, median / 95th percentile | 0.4 ms / 1.5 ms |
| Event study on synthetic data: mean estimate of a planted -1.0 | -0.968 |
| Event study on synthetic data: planted effect found | 95.0% of 200 trials |
| Event study on synthetic data: false alarms (5% expected) | 6.5% |
| Synthetic events, normal spread, t / rank / sign test: effect of 0.8 found | 69.3% / 65.9% / 49.4% |
| ... false alarms (5% expected at most) | 3.9% / 3.3% / 2.6% |
| Synthetic events, heavy spread, t / rank / sign test: effect of 0.8 found | 35.1% / 42.0% / 40.7% |
| ... false alarms, heavy spread | 3.9% / 4.9% / 4.3% |
| Scenario with both sides and 4,000 draws each | 3.7 ms |
| Map measure for all countries | 2.2 ms |
| Load all stored data | 6859 ms |
| Build the search index (4486 passages) | 328 ms |
| Countries and territories with rates charged on all partners | 186 of 235 |
| ... with rates charged on US goods | 185 of 234 |
| ... with ordinary US rates on them | 217 of 234 |
| ... under a live country-wide US heading | 86 |
| Missing figures without a stated reason | 0 |
| HTS chapter 99 headings whose rate text was not read | 65 of 637 |

The first 50 questions were frozen with their score in `benchmarks/frozen/questions_2026-12-21.json` before the box
learned to read two countries, and the frozen row above is that set scored again by today's code; a test fails if it
moves. The current set, `benchmarks/questions.json`, is those 50 plus 12 written for that change: 10 naming two
countries (all answered from an expected source, first line included) and 2 naming three (both refused). It is still
a small set by one person, and some topics (IEEPA, steel, medicines, drones, coal, the section 122 surcharge) had been
tried while the chatbot was being built. The four misses, all among the first 50, are listed in
`benchmarks/results.json`. Two are wrong refusals ("polysilicon", "ship building port fees"), and two are off-topic
questions that were answered anyway (one about Norway's value added tax, one about Spain's prime minister).

### Findings on the real data

Command: `.venv/bin/python scripts/results.py` (stored data, nothing fetched; the same data prints the same figures).
`tests/test_model_check.py` checks the calculation on a small case worked by hand and pins these figures.

**What the US recorded importing (IMF, 2024 against 2025).** All US imports rose 4.54%, from $3,267.4 billion to
$3,415.7 billion. Imports from China fell 29.7%, from $438.9 billion to $308.4 billion, and its share of the total from
13.43% to 9.03%. Taiwan rose 73.2% (share 3.56% to 5.90%) and Vietnam 41.9% (4.18% to 5.67%). Mexico rose 5.7% and
Canada fell 7.2%.

![The US imports page: each partner's share of US imports in 2024 and 2025](docs/screenshots/us_imports.png)
![The US imports page in the dark theme](docs/screenshots/us_imports_dark.png)

**Does the every-origin model point the same way?** The model puts each origin under its own country-wide US duty in
force today and predicts the change in its sales to the US. Lined up against the recorded change for the 58 origins
that sold the US at least $5 billion in 2024:

| Measure | Result |
|---|---|
| Model: all US imports | -5.75% |
| Record: all US imports, 2024 to 2025 | +4.54% |
| Rank correlation (Spearman) of predicted and recorded % change | -0.264 (p = 0.04) |
| Origins that gained or lost share as the model said | 28 of 58 |
| The same, guessing that every origin loses share | 36 of 58 |
| Largest misses, predicted vs recorded | Australia -12.9% vs +74.5%, Taiwan -2.4% vs +73.2%, Switzerland -6.1% vs +66.8%, Thailand -12.7% vs +44.2% |

Since 13 December 2026 the model charges no country-wide duty on cars and the listed wood products, which pay
their own section 232 heading (section 18 of HOW_IT_WORKS). That moved seven origins across the line of all imports:
Slovakia (98% of its transport equipment is cars, now +0.4%) and Sweden turned the wrong way, both having lost share
in 2025, and so did Switzerland and Malaysia, now below all imports at -6.1%, while Colombia, Spain and South Africa
turned the right way: 30 less 4 plus 3 is 29. The rank correlation fell from -0.148 (p = 0.27) to -0.269 (p = 0.04), the
first figure of these comparisons beyond what chance gives at 5%, and it points the wrong way: under today's duties the
origins the model says lose most are those that gained most in 2025. Before that change these figures were -6.71%,
-0.148 and 30 of 58. Since the USMCA claims are read off the car and wood lists by 10-digit line (14 December 2026), Canada and Mexico lose less, all imports fall by -5.76% instead of -5.85%, and South Africa (-5.79%) drops below that line, the wrong way: 28 of 58, with a rank correlation of -0.264 (p = 0.04). With every chapter's covered share read by 10-digit line (17 December 2026) all imports fall by -5.75%, and the rest is unchanged. They use covered shares for 86 partners (rerun on 12 December 2026 after the last 63 partners with trade
were merged: unchanged, since each sold the US less than $5 billion in 2024 and Estonia's and Cyprus's covered shares
move the model's change in all imports from -$210.98 billion to -$210.97 billion, then -6.66%) and, for Canada and Mexico, the share of each group's trade off
note 52's lists claimed under USMCA over the latest 12 months in place of half (over all 19 months, as until 12
December 2026: -6.66%, the same rank correlation and hits; the 12 months move only the total); with half they were -7.31%, -0.143 (p = 0.28) and 30 of 58. The three added last (Angola, Bahrain and Malta) sold the US less
than $5 billion each, so they change only the model's total for all imports (-7.32% with 81). With the 40 largest alone they were -7.54%, +0.219 (p = 0.10)
and 36 of 58; with nine partners, -8.32%, +0.147 (p = 0.27) and 33 of 58; before the covered shares reached this
model and Taiwan joined it, -10.03%, -0.018 (p = 0.90) and 32 of 57. Reading the lists for 41 more partners turned
ten of the 58 the other way. For eight of them the lists take out enough of the trade that the model now has them
falling less than all imports, and all eight did worse: Venezuela, Guyana, Nigeria and Iraq, which sell the US mostly
crude oil (on the lists), and Slovenia, Portugal, Honduras and Guatemala. Argentina and Slovakia turned the right way,
so 36 less 8 plus 2 was 30. None of those earlier correlations was beyond what chance gives, and the model does worse
than the plain guess that every origin lost share (36 of 58). The comparison is not a fair test of the model, and why is itself the finding: the duties that shaped 2025
(the IEEPA duties) have ended. Their headings, still printed in the stored schedule, set rates from 10% to 50% by country;
today's country-wide headings set 10% or 12.5% for every origin in the comparison except Brazil (25%), so they
say little about which countries were hit harder in 2025. The model also starts from WITS trade of 2023, applies the
exemption lists only for the 86 origins with covered shares from their trade by code (an assumed share for the rest), and has no
demand growth. A duty-based model needs the duties of the same period, by
product, before it can be judged on recorded trade.

**What the run of the 40 largest partners changes.** The 31 partners it added now read their covered shares from
their own trade by code instead of assuming 75% of goods (`scripts/results.py`, section 7). Their country scenarios'
central lost sales, each scenario on its own and added up, go from $142.72 billion under the flat assumption to
$104.35 billion. The largest moves are where the lists take out most of the trade: Ireland (the duty reaches 44.7%
of its goods: $43.7 billion of its $61.1 billion of chemicals, mostly medicines, is on the lists) from $11.60 billion to $5.90 billion, the United Kingdom (70.2%)
from $10.05 billion to $7.95 billion, Saudi Arabia (7.4%: all $14.1 billion of
its fuels, crude oil first, is on the lists) from $3.17 billion to $0.30
billion. Where the duty reaches nearly everything the figure rises: Cambodia (99.1%) from $1.86 billion to $2.35
billion, Bangladesh (99.7%) from $1.29 billion to $1.65 billion. The ordinary US rate on each partner's own goods is
below the 2.59% all-origin average for most of them (Ireland 1.01%, the UK 1.11%) and far above it for those that
sell clothing and shoes (Cambodia 7.08%, Bangladesh 10.88%); [docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md), part 13,
explains why.

**What the exemption lists change (Canada).** Canada's live duty is heading 9903.05.29, 10 points on all its goods
except those in notes 52(b) to (g). Before the lists were read, the scenario assumed the duty reached 50% to 100% of
every product group (75% in the middle). Matched to US imports from Canada by 6-digit code (UN Comtrade, 2023), the lists
that a code settles alone (crude oil, natural gas, potash, many ores and foods) take the share down to 58.4% of the
trade in the scenario. The rest depends on note 52(g), heading 9903.05.93: Canadian goods entered free under USMCA
are excepted too, and no code shows how many are, so that share runs from none to all (half in the middle).

| Canada, US imports side, 4,000 draws | Sales Canada loses: central (5% to 95%) |
|---|---|
| Flat coverage assumption, as before | $56.90 billion ($38.62 to $73.72 billion) |
| Exemption lists matched to trade by code | $20.99 billion ($6.99 to $34.50 billion) |

The same run gives Mexico $35.36 billion (it was $64.03 billion) and China $69.05 billion (it was $81.06 billion); for
China, whose duty has no USMCA-style condition, the lists leave 57.0% to 72.3% of the trade covered. Command:
`.venv/bin/python scripts/results.py` (section 4). The range for Canada and Mexico was then mostly the USMCA
question, which the schedule cannot answer. (These figures, and those below, are from after passenger vehicles and wood
products left the country-wide duties: before that, Canada's were $64.27 and $26.37 billion, Mexico's $75.03 and
$43.11 billion.)

**What the USMCA claims change (Canada and Mexico).** From April 2025 to October 2026, 78.9% of Canada's US imports
in the 15 groups of its scenario ($423.3 billion of $536.6 billion) entered free with a USMCA claim, and 76.8% of
Mexico's ($691.1 billion of $900.1 billion) (Census, dbt mart `usmca_claimed_share`). Over Canada's groups the
share runs from 48.3% (transport equipment, much of it vehicles that pay the section 232 duty even when claimed) to
99.3% (animals and animal products); over Mexico's from 47.4% (transport equipment) to 99.2% (vegetables). The share
fell through 2026: 84.4% of Canada's chapters 1 to 97 in December 2025, 69.4% in October 2026. Taking each group's own
share in place of the assumption that half the conditional trade is claimed:

| US imports side, 4,000 draws | Lost sales: central (5% to 95%) |
|---|---|
| Canada, half of the USMCA condition met, as before | $20.99 billion ($6.99 to $34.50 billion) |
| Canada, each group's whole share entered free under USMCA, every month (the page before) | $13.08 billion ($9.49 to $15.96 billion) |
| Canada, each group's share off note 52's lists, latest 12 months (the page until the 10-digit claims) | $8.82 billion ($6.36 to $10.81 billion) |
| Canada, the same off the car and wood lists too, read by 10-digit line in chapters 44, 87 and 94 | $6.56 billion ($4.73 to $8.05 billion) |
| Canada, the same read by 10-digit line in all 13 chapters of the steel, aluminum, truck, car and wood lists | $6.58 billion ($4.74 to $8.07 billion) |
| Canada, the same with the covered share of those 13 chapters measured by 10-digit line too | $6.60 billion ($4.75 to $8.09 billion) |
| Canada, the same with the covered share of all 97 chapters measured by 10-digit line | $6.55 billion ($4.72 to $8.04 billion; $6,554,189,987 central) |
| Canada, the same with the claims of the codes note 52 lists in part read by 10-digit line in every chapter (the page now) | $6.55 billion ($4.72 to $8.04 billion; $6,552,201,482 central) |
| Mexico, half of the USMCA condition met, as before | $35.23 billion ($11.70 to $58.03 billion) |
| Mexico, each group's whole share entered free under USMCA, every month (the page before) | $24.16 billion ($17.54 to $29.45 billion) |
| Mexico, each group's share off note 52's lists, latest 12 months (the page until the 10-digit claims) | $18.65 billion ($13.46 to $22.85 billion) |
| Mexico, the same off the car and wood lists too, read by 10-digit line in chapters 44, 87 and 94 | $16.43 billion ($11.84 to $20.14 billion) |
| Mexico, the same read by 10-digit line in all 13 chapters | $16.41 billion ($11.83 to $20.12 billion) |
| Mexico, the same with the covered share of those 13 chapters measured by 10-digit line too | $16.43 billion ($11.84 to $20.14 billion) |
| Mexico, the same with the covered share of all 97 chapters measured by 10-digit line | $16.41 billion ($11.83 to $20.11 billion; $16,405,883,258 central) |
| Mexico, the same with the claims of the codes note 52 lists in part read by 10-digit line in every chapter (the page now) | $16.41 billion ($11.83 to $20.11 billion; $16,405,758,475 central) |

Off note 52's lists and off the car and wood lists (read by 10-digit line in the 13 chapters of `census.CLAIM_CHAPTERS`), the share and the lost sales under each window of months (central, with the covered share of all 97 chapters measured by 10-digit line; with the 13 claim chapters alone by line, 86.48%, 85.13% and 84.38% for Canada with $6.15, $6.60 and $6.96 billion, and 79.60%, 77.59% and 78.04% for Mexico with $14.93, $16.43 and $15.96 billion; with those split evenly, $6.12, $6.58 and $6.94 billion for Canada and $14.91, $16.41 and $15.94 billion for Mexico; read by line in chapters 44, 87 and 94 alone, 86.50%, 85.15% and 84.40% for Canada with $6.11, $6.56 and $6.93 billion, and 79.58%, 77.57% and 78.02% for Mexico with $14.93, $16.43 and $15.96 billion; before the 10-digit claims, 76.93%, 75.55% and 74.11% for Canada with $8.21, $8.82 and $9.29 billion, and 70.93%, 69.20% and 68.79% for Mexico with $17.66, $18.65 and $18.81 billion):

| Months | Canada: claimed share, lost sales | Mexico: claimed share, lost sales |
|---|---|---|
| Every month, April 2025 to October 2026 | 86.44%, $6.11 billion | 79.47%, $14.92 billion |
| Latest 12 months, November 2025 to October 2026 (used) | 85.09%, $6.55 billion | 77.44%, $16.41 billion |
| Weighted, half-life 6 months | 84.31%, $6.92 billion | 77.89%, $15.95 billion |

The whole-group rows are from before cars and wood products left the country-wide duty; with April to December 2025 alone they were $11.25 and $21.14 billion. The band is about a fifth as wide as before;
what is left is the elasticity and pass-through. Taking a free entry under a special program (rate provision 18 or
19) as a claim instead would give nearly the same overall share (78.14% against 76.89% of Canada's chapters 1 to 97),
but not in every group (vegetables 96.9% against 88.9%), because those codes also hold civil aircraft and free
chapter 99 entries with no claim. Command: `.venv/bin/python scripts/results.py` (section 4).

**The claims on the diversion and every-origin pages.** These pages count as meeting the USMCA condition each
group's share of the trade off note 52's unconditional lists that was claimed (scope `note52`), not half, over the
latest 12 months (November 2025 to October 2026, the mart `usmca_claimed_share_recent`) as the country page does;
until this change they pooled all 19 months.
The share off the lists is the one that matters: goods on 52(b) (crude oil, gas, potash, gold) owe no country-wide
duty claimed or not, so counting them would take goods that never needed a claim for goods that failed one. For
Canada's stone and glass it is 94.92% off the lists against 87.87% of the whole group (unwrought gold, on 52(b), was
70% claimed). Two-level CES:

| Diversion, CES, Canada's and Mexico's own heading | Half met | Claims, all 19 months | Claims, latest 12 months (used) | Claims, weighted |
|---|---|---|---|---|
| Canada's claimed share, groups the page reaches | | 86.44% | 85.09% | 84.31% |
| Canada's sales to the US | -$20.48 billion | -$6.05 billion | -$6.49 billion | -$6.86 billion |
| Other origins' sales, Canada's page | +$7.45 billion | +$2.24 billion | +$2.40 billion | +$2.54 billion |
| Mexico's claimed share, groups the page reaches | | 79.47% | 77.44% | 77.89% |
| Mexico's sales to the US | -$33.65 billion | -$14.11 billion | -$15.48 billion | -$15.07 billion |
| Other origins' sales, Mexico's page | +$11.73 billion | +$4.79 billion | +$5.23 billion | +$5.11 billion |
| Every origin at once: Canada | -$9.13 billion | +$5.00 billion | +$4.64 billion | +$4.21 billion |
| Every origin at once: Mexico | -$16.63 billion | +$2.74 billion | +$1.40 billion | +$1.83 billion |
| Every origin at once: all US imports | -$204.65 billion | -$181.08 billion | -$182.33 billion | -$182.29 billion |

Before the claims of the codes note 52 lists in part were read by 10-digit line outside the 13 claim chapters, the
latest-12-months column was +$2.41 billion for Canada's page, +$4.63 billion every origin at once for Canada and
-$182.34 billion for all US imports, and Canada's weighted lost sales on the country page $6.93 billion. With the covered share of only the 13 claim chapters read by 10-digit line, the latest-12-months column was 85.13%, -$6.53 and +$2.42 billion for Canada's page, 77.59%, -$15.50 and +$5.24 billion for Mexico's, and +$4.59, +$1.38 and -$182.38 billion every origin at once (half met: -$20.75 and -$33.77 billion). With the covered share of the 13 chapters still split evenly over each code's subheadings, the latest-12-months column was -$6.51 and +$2.41 billion for Canada's page, -$15.48 and +$5.23 billion for Mexico's, and +$4.61, +$1.39 and -$182.36 billion every origin at once. Read by line in chapters 44, 87 and 94 alone, before the steel, aluminum and truck chapters were added, the latest-12-months column was 85.15%, -$6.50 and +$2.41 billion for Canada's page, 77.57%, -$15.50 and +$5.24 billion for Mexico's, and +$4.63, +$1.38 and -$182.35 billion every origin at once. Before the claims were read by 10-digit line at all, it was 75.55%, -$8.62 and +$3.13 billion for Canada's page, 69.20%, -$17.53 and +$5.88 billion for Mexico's, and +$2.58, -$0.49 and -$185.29 billion every origin at once: the cars both countries claim but pay their own duty on pulled their transport equipment's share down, and that lower share was then set against the trade off the car list. The shares are those of the country page, so the three pages now agree on the same group. With most of its
conditional trade claimed and its cars out of the country-wide duty, Canada's duty is lighter than most origins', so
in the every-origin scenario it gains from buyers turning away from the others under every window of months. Both pages show all three windows with their shares and changes, and their CSV exports carry each group's
share and change (the every-origin file each origin's) under each. `tests/test_diversion_usmca.py` works Canada's
transport equipment out by hand from the stored monthly files (47.85% claimed over the latest 12 months, a loss of
$3,137,135,624 in the group, with 40.17% of it off the passenger-vehicle list; [docs/WORKED_EXAMPLE_DIVERSION.md](docs/WORKED_EXAMPLE_DIVERSION.md)). Command:
`.venv/bin/python scripts/results.py` (section 8).

**Taiwan's own ordinary rate.** WITS gives no tariff average for Taiwan, so its scenarios used the US MFN average
over all origins: 2.59% weighted, across all goods in 2023. Over the goods Taiwan really sold the US (UN Comtrade,
2023, $87.6 billion by code) the ordinary rate is 0.98% trade-weighted and 3.99% simple: $61.5 billion of it is
machinery and electronics at 0.29% (0.94% over all origins). Footwear goes the other way round: 11.57% simple, 4.59%
weighted, against 11.95% from all origins. 1.12% of its trade by code ($0.98 billion, 587 subheadings) is at rates
per unit; 344 of those subheadings ($0.39 billion) get an ad valorem equivalent from Comtrade's weights and
quantities, which takes the overall averages to 4.16% simple and 1.01% weighted and food products from 5.71% to
7.54% weighted. With them, footwear is 4.94% weighted, so the 10% total duty of heading 9903.05.76 adds 5.06 points
there instead of none, and Taiwan's country scenario puts its lost sales at $5.32 billion ($3.81 to $6.60 billion;
$5.34 billion on the ad valorem lines alone), against $4.92 billion at the all-origin rates. Command:
`.venv/bin/python scripts/results.py` (section 6).

**Product-list duties on part of a group.** With the metals list as a part of Germany's scenario, 56.1% of its
$7.78 billion of metals is on the list (dbt mart, 2023 trade): kept apart, the 50 points lose $2.73 billion of sales
and collect $0.82 billion; spread over the whole group as 28.1 points they would lose $3.50 billion and collect $1.13
billion. With section 301 list 3 (25 points) on China, the 16 groups lose $100.7 billion kept apart and $109.0
billion spread; 60.9% of its transport equipment and 41.5% of its metals are on that list
([docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md), section 18). With the metals list and list 3 on China together,
$94.36 billion of trade is on either list, $4.17 billion of it (17.0% of China's metals) on both at 50 + 25 = 75
points; taking each list on its own would have counted $98.52 billion. The 16 groups then lose $103.9 billion.

**The same list at each partner's own rate, and the diversion pages.** Japan, the EU, Korea and Taiwan pay 15% in all
on car parts (their own headings 9903.94.43, .53, .63, .67), not the 25 on top that Mexico, Canada and China pay. On
Japan's country page its listed transport parts ($4.48 billion at an old rate of 2.40%) pay 12.60 points: $1.11
billion of sales lost and $0.42 billion collected, against $1.86 billion lost at 25. The diversion pages now take the
lists too, each group cut into the goods on the list and the rest, with every other origin at its own rate on the
list: on Japan's diversion page its listed transport parts lose $408.5 million against rivals paying 22.78 points on
average, $1.31 billion had Japan paid 25. With the car parts list on the every-origin page, the listed goods of Japan
lose 10.9%, Germany 11.0%, Taiwan 13.1% and Korea 14.5%, those of Mexico 30.7%, Canada 30.8% and China 30.2%; all US
imports fall by $246.49 billion against $185.29 billion without the list (the latest 12 months of USMCA claims)
([docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md), section 18, worked by hand in `tests/test_partner_list_rates.py`).

**Room to retaliate under WTO bindings.** Of the ten largest US suppliers of 2024, only three have a measurable
overhang across all products: Mexico 27.75 points (bound 34.99%, MFN 7.24%, 2022), China 2.52 (10.01% and 7.49%,
2021) and Canada 1.77 (4.93% and 3.16%, 2021). Mexico is the one that could raise its tariffs a long way without
breaking a WTO commitment. India (74.39% of lines bound), Vietnam (93.82%) and Korea (94.52%) have unbound lines, so
no single figure is given; Germany and Ireland (the EU's schedule) and Japan have bound averages below their applied
ones, which bindings forbid line by line, so the averages are not measured alike (most likely per-unit duties)
and the room is not negative; Taiwan has no
bound rate in the source. Over all 160 reporters with bound rates: 64 fully bound with an overhang, 65 partly bound,
31 not comparable. Command: `.venv/bin/python scripts/results.py` (section 5); `tests/test_warehouse.py` and
`tests/test_binding.py` check Mexico, Brazil and China by hand.

**The same room from every tariff line, weighted by what each country buys from the US.** From the bound duty of
every line of twelve WTO Schedules, all products, after matching their older HS editions to the 2025 trade through
the WCO's correlation tables: Mexico's bindings average 34.51% simple and 35.25% on what it buys from the US
(35.10% on direct matches alone), against WITS's MFN rate on US goods of 5.51%, so 29.74 points of room; Brazil
23.36 points, India 31.28 (but 1,383 of its 5,368 lines are unbound), Korea 14.69, China 2.48, Germany 1.11 and
Canada 0.69. Korea's trade-weighted bound (28.29%) is well above its simple one (16.30%) because $1.86 billion of
US maize meets bindings of 328% and 630%. Japan's bound rates on what it buys from the US (2.32%) are below WITS's
4.53%, so no room is given. The US goods under codes no Schedule line could be found for fell from 5.26% (India) to
34.13% (China) of a place's purchases to at most 0.11% (Japan) for the first eight Schedules; of the four added
later, Taiwan's 1.48% is left (8541.59, other semiconductor devices, which the WCO's table gives only in words).
Australia has 3.78 points of room on US goods and Viet Nam 2.48; Switzerland, bound mostly per 100 kg, and Taiwan,
with no applied rate in WITS, have none to give. India's fuels are worked by hand in
[docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md) (section 16): 31.25% simple, 37.50% trade-weighted, on 4 bound lines
out of 44, and three of Viet Nam's lines to 9.08% trade-weighted. Tests: `tests/test_bound_rates.py`.

**US industry stocks.** The event study on real returns (French data through 2026-10-30) found no reliable pattern.
It now has two windows: the signing day and the next, and the 10 trading days before signing or, for five actions,
before the first dated announcement a stored document gives. Of 48 averages (12 industries, two directions, two
windows), the largest t was 1.84 (manufacturing after actions that eased duties, signing window, 9 events, p 0.104),
and none is below 5% by the t test, the calendar-time test or the t test adjusted for shared days, before or after
correction; one is below 5% by the sign test (retail before eased duties, p 0.039), which no correction keeps. In the
signing window no two actions share a day; before signing, 12 of 18 "raise" actions share days with another (9 pairs,
51 days) and 5 of 9 "ease" actions do (4 pairs, 18 days). The smallest calendar-time p is cars and other durables
after raised duties, signing window (t -1.79 over 34 days, p 0.083).
The same study on 2,000 sets of random days with no listed action, 2,639 candidate days from 2016 on, shows what luck
looks like here: in 61.1% of the placebo runs at least one of the 24 signing-window averages passed 5% by the t test
(1.06 per run on average). Against the placebo averages, three signing-window averages are below 5%, all after
actions that raised duties: cars and other durables (-1.66, p 0.002, Holm 0.096 over the 48), telecom (p 0.004) and
non-durables (p 0.017). Against the placebo t statistics none is: those industries swung harder on tariff days than
on ordinary days, so their averages were large, but the moves did not lean one way reliably. A second placebo draws
each day from candidates whose absolute market return over the window was in the same tenth as the tariff day's. The
tariff days were not stormy for the market as a whole (3 of 26 fell in the two stormiest tenths, where 5.2 would be
expected), so matching changes little: the same three are below 5% (telecom p 0.002, Holm 0.094; durables 0.004;
non-durables 0.016), none against the matched t, and 60.9% of matched runs found at least one average below 5%. A
third placebo draws each industry's days from those in the same tenth of that industry's own volatility (standard
deviation of daily returns over the 60 trading days ending 11 days before the window). Tariff days often followed
stormy weeks for the industry: of 312 industry-event pairs, 70 fell in the industry's two stormiest tenths and 16 in
its two calmest, about 62 each being what ordinary days would give. Against these days cars and other durables have
p 0.023, telecom 0.008 and non-durables 0.014, none surviving Holm, and none is below 5% against the
volatility-matched t; 67.3% of these runs found at least one average below 5%. The three designs run on the
pre-event window too (2,368 candidate days). There health and drugs before eased duties (average 1.88) has placebo
p 0.005, 0.001 and 0.001, and 0.048 after Holm in the two matched designs, the only average of the 48 left after
Holm anywhere. It is not a finding: three of its nine windows sit in the same weeks of April and May 2025, random
placebo windows share far fewer days than the real ones (1.3 against 18 in an average run), so their spread is too
narrow, and the tests that allow for shared days give p 0.128 (calendar time) and 0.303 (adjusted t). A fourth
design keeps the bunching: each run moves all 27 real pre-event windows back by one offset of trading days (1,892
offsets keep every moved window clear of the real ones and inside the data, 393 to 2,284 days back), so every run
shares exactly the real 51 and 18 days, checked by numpy and `sql/shared_event_days.sql` for every offset. With it,
80.2% of runs have at least one pre-event average below 5% by the t test (64.4% with days drawn one by one), and
health and drugs' placebo p is 0.013 (0.312 after Holm or Benjamini-Hochberg over the 24 pre-event averages). Below
5% against the placebo averages before correction: 1 of the 12's 24 pre-event averages in both designs, 4 of the
49's 98 against 7. The shifted design now runs both ways, as two tasks: moved back as above, and moved on into
the months after the actions wherever the whole moved set fits. Rerun on 19 December 2026, the backward side gave
the same figures; the mean share of its placebo averages beyond the real one is 29.5% (12) and 24.3% (49), about
the 25% chance gives, and 1 of 24 and 4 of 98 have under 2.5% beyond them (the averages below 5% above). Moved on,
no offset fits for either set: only 56 trading days of returns follow the last real window, and the closest of the
55 offsets that keep the set in the data (38 days on) still puts 19 of the 27 windows on or next to a real one, so
that side drew 0 runs and the page says so. A fifth design moves the windows on in pieces: the 27 windows form 14
groups that share days (1 to 4 windows each), each group moves on by its own offset (39 to 93 allowed per group), and
a draw is kept only if the moved groups share no day, so every draw keeps the real 51 and 18 shared days. It too
draws nothing yet: the groups cover 196 trading days between them and candidate windows after the first real one can
cover 147 (49 fewer; the whole set needs more than 327 more days of returns); the closest of 10,000 tries still left 8
of the 14 groups sharing a day. `sql/moved_window_days.sql` (by group and offset, 871 pairs) and
`sql/shared_event_days.sql` (within and between groups) check it beside numpy.
Command: `.venv/bin/python scripts/results.py` (section 3).

**The 49 industries.** The same study on the 49-industry file (same actions, days, market and fitting period) tests
196 averages. 9 are below 5% by the t test, about the 9.8 that luck alone gives; 6 of the 98 signing-window averages
pass, and 27.5% of placebo runs had 6 or more (97.2% had at least one, 4.31 per run on average). With Holm's and
Benjamini-Hochberg's corrections over all 196, one average is left: healthcare (health services) after actions that
raised duties, signing window, 17 actions, average 0.982 points, t 5.14, p 0.0000991, Holm and Benjamini-Hochberg
0.019. The 12's "Health and drugs" hid it (-0.016), because drug makers fell (-0.286) as health services rose. It is
not a finding yet: against placebo days its average has p 0.004 but 0.772 after Holm over the 196, and the
calendar-time test gives 0.008 before correction (none survives correction there). The finer split shows where a
duty lands on its own day: when steel duties were restored and raised (10 February 2025) steel works moved 3.958
points over the two days (t 1.81), the 12's manufacturing 0.398, car makers -9.357. But steel works' average over
the 17 actions that raised duties is -0.225 (t -0.32). Command: `.venv/bin/python scripts/results.py` (section 3,
second part).

### What the data cannot show

- Why trade moved. The IMF figures are totals by partner with no product detail, so a jump such as Switzerland's or
  Australia's could come from a single good, and exchange rates, demand, buying ahead of a duty and goods sent through
  a third country move the same figures.
- What the 2025 duties did. The stored schedule and notices give today's duties; the 2025 rates by product and month
  are not stored, so the model cannot be run on the duties that were in force.
- Taiwan's rate on part of the goods sold at rates per unit: 243 of its 587 subheadings at specific or compound rates
  ($0.59 billion, most of its fuels, at cents per barrel) have no ad valorem equivalent, because Comtrade counts them
  in another unit or the rate is on part of the goods; they are listed with the reason, not averaged. The AVEs of the
  others use the unit value of the whole 6-digit code.
- Whether US buyers or foreign sellers paid. Recorded values are before duty and there are no prices.

## How to run

```
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m tariffatlas
```

Then open http://127.0.0.1:5000. No key and no account are needed. Everything except the News tab works offline. If
port 5000 is taken, add `--port 5050`.

Or in Docker: `docker build -t tariff-atlas-app . && docker run --rm -p 5000:5000 tariff-atlas-app`, then the same
address. `docker compose up -d --build` starts it beside Airflow for the trade refresh (see Approach, "The 40 largest
partners, unattended, in Docker").

Tests: `.venv/bin/python -m pytest`. The dbt, Tableau extract and Power BI tests (`tests/test_warehouse.py`, `tests/test_tableau.py`, `tests/test_powerbi.py`) need
`.venv/bin/pip install -r warehouse/requirements.txt`, the Snowflake compile test (`tests/test_snowflake_target.py`)
`-r warehouse/requirements-snowflake.txt` as well, the Airflow tests (`tests/test_airflow_dag.py`, `tests/test_markets_dag.py`)
`-r airflow/requirements.txt` and the Spark and Databricks bundle tests (`tests/test_covered_shares.py`, `tests/test_ordinary_rates.py`,
`tests/test_unit_values.py`, `tests/test_unit_values_hts8.py`, `tests/test_databricks_bundle.py`) `-r spark/requirements.txt` and
Java 17 or 21 (`JAVA_HOME`), and the Terraform test (`tests/test_infra.py`) `-r infra/requirements.txt`; each is
skipped without it, and CI installs them all (there, a Spark test without Java fails instead of skipping). With
Terraform 1.7 or later: `cd infra && terraform init -backend=false && terraform validate && terraform test` (no
account needed).

SharePoint (optional; never run against a real tenant here): register an app in Entra ID with a certificate and the
Graph application permission `Sites.Selected`, then a write grant on the one site, apply `sharepoint/provisioning.xml` with PnP
PowerShell (`Invoke-PnPSiteTemplate -Path sharepoint/provisioning.xml`), set the four `SHAREPOINT_*` variables of
`scripts/sharepoint_library.py`, then run `.venv/bin/python scripts/sharepoint_library.py publish "<shipment page
link>" --entry-date YYYY-MM-DD` (or `publish-origin "<origin page link>" --entry-date YYYY-MM-DD` for an origin
check) and, after each refresh, `.venv/bin/python scripts/sharepoint_library.py changed`.

Version: `.venv/bin/python -m tariffatlas --version` prints it; changes are listed in [CHANGELOG.md](CHANGELOG.md).

Browser tests of the map (Playwright and Chromium, in Docker): `docker compose run --rm browser-tests` builds the
test image from `browser_tests/Dockerfile` (Microsoft's Playwright image, pinned by digest), starts the app container
and waits until it is healthy, then clicks a country and follows its link to the country page, presses the map's
keys (+, -, 0, M for the next measure, G for the globe, F for the flows), checks the widest line against
`/api/flows` (Mexico) by hovering it and China's in the panel, hovers Western Sahara for the reason it has no line,
and pinches with two fingers (twice the zoom, the point between the fingers staying under them). `browser_tests/test_theme.py`
clicks the theme button and checks that the choice survives a reload and is on the page before its first paint,
that with nothing stored the background follows the emulated system setting (and changes with it), that each page
renders in both themes, that at 390 pixels wide the shipment table scrolls inside its box while the page does not
(the first column staying put), that forms stack and the menu opens and closes, and that reduced motion sets every
transition to 0s. `browser_tests/test_punishment.py` moves the punishment slider of the optimal-tariff page with
the arrow, Home and End keys and checks that both sides' patience, the credibility sentence, the chart's marker and
the table's current row follow it, that the line takes the chart token in both themes, and that without JavaScript
the form still shows the chosen punishment; it also switches to straight lines and back in the light and the dark
theme, moves the slider to the hand-worked 200% (d = 0.375) and to its end at the prohibitive tariff, checks that
the switch fades (and does not under reduced motion), and redraws the section without JavaScript. The test container
is only on the compose network `tests`, which is internal: it reaches the app as `http://atlas:5000` and nothing
else, and one test checks that it cannot open a connection to the internet. (Not `http://app:5000`: Chromium sends
any host named `app` to HTTPS, since `.app` is a top-level domain on the HSTS preload list.) CI builds both images
and runs the same command. With Playwright installed locally (`pip install -r browser_tests/requirements.txt &&
playwright install chromium`), `APP_URL=http://127.0.0.1:5000 python -m pytest browser_tests` runs them against a
running app.

Screenshots: `.venv/bin/python scripts/screenshots.py` starts the app, opens the pages in headless Chrome and saves the
images in `docs/screenshots`, each in the light and the dark theme (pass `--chrome PATH` if Chrome is not found).

## Limitations

- WITS averages are from 2023 for most countries and older for some. They leave out chapter 99 duties and later retaliation.
- Averages hide peaks inside a product group.
- The World Bank's bound rates are simple averages for three groups only (all, manufactured, primary products). The
  16 groups and the trade-weighted averages come from the bound duty of every line of twelve WTO Schedules (38
  places); the others are not read yet, and the UK's own Schedule has no rows in the WTO's pages yet. They are read from the WTO's public tariff pages, 25 lines a call, because
  the WTO's bulk download asks for an e-mail address and a captcha. Lines bound per unit have no rate and are left
  out of those averages; each 6-digit code's US dollars are shared evenly among its lines; the Schedules use older
  HS editions than the 2025 trade, so codes are matched through the WCO's correlation tables, and where codes bound
  differently were merged the highest bound is taken (flagged, with the lowest shown), which overstates the ceiling
  of some goods; and the MFN side is WITS's, weighted by the country's own imports, not by US exports. The overhang is given
  only where at least 99 lines in 100 are bound and the bound average is not below the applied one; it is an
  average, so single lines can have much more or no room. It is about the MFN ceiling; whether retaliation aimed at
  one country is allowed is a separate WTO question it does not judge.
- The exemption lists of US notes 50 and 52 are matched to trade for the 86 partners whose US imports by code
  are stored and that a live country-wide heading names, the 40 largest by 2025 US imports among them (Taiwan has no WITS table, so
  its scenarios take their trade and ordinary rates from its trade by code, and it has no exports side). Every
  partner Comtrade answers for is stored; only the US Virgin Islands, without a Comtrade code, are not.
  The trade by code is of 2023 and leaves out what the US reports under its chapters 98 and 99 (US goods returned and
  other special entries): for Singapore that is $6.70 billion of $40.71 billion, and the covered share describes the
  rest. `coverage_report.csv` gives each partner's chapter 99 and how much of its gap that explains.
- Trade is stored by 6 digits and the lists name 8 or 10, so a 6-digit code's trade is split evenly over its 8-digit
  lines; 10-digit entries are applied on the worksheet but left out of the scenario. The ordinary rates from trade by
  code use the same even split, so a code whose subheadings carry different rates gets their plain average.
- The ordinary rates from trade by code are the MFN (column 1 general) rates, which is what Taiwan pays. For partners
  with an agreement (Canada, Mexico, Korea) they are shown for comparison only; their scenarios keep the WITS applied
  rates.
- A list with a condition (civil aircraft, pharmaceutical use, named articles, USMCA) cannot be settled by code. The
  worksheet asks the importer to claim it; the scenario lets the share that qualifies run from none to all, except
  for Canada and Mexico (next point).
- 31 product lists are read (section 232 metals, passenger vehicles and their parts, wood, trucks, truck parts, buses,
  chips, patented medicines and drones; section 301 lists 1, 2, 3 and 4A and the 2024 increases on China), one or two
  at a time as parts of a scenario on the country and diversion pages, one on the every-origin page (a list whose
  heading names no country). Each partner pays its own heading's rate where the list's note names one. The UK's
  cars pay the quota's 7.5% (9903.94.31, note 33(i)) on the share of their dollars within it when Census's 2026
  months fill the quota in order of entry, 25,000 a quarter and 100,000 a year, and 25% on the rest: 100%, since no
  quarter of 2026 has passed its room. Census's 2026 months run to October; November and December are 2025's,
  standing in and marked so. Within a month the order of entry is not known, so a month's cars within are valued at
  its own average; the fill is applied to the year the trade by code is from (2023). Five of them are given by a condition instead of
  codes (truck parts certified for US production, 9903.74.09; intermodal chassis and ship-to-shore cranes, both from
  10 January 2027; the certified drones of the UK, 9903.08.23, and of the EU, Japan, Korea, Switzerland,
  Liechtenstein and Taiwan, 9903.08.24, whose parts must come from those countries or the US): a scenario takes one
  only when the user ticks that the goods meet it and gives the share of the listed trade that does (0 to 100%; the
  rest is charged at the heading the note pairs the list with: an uncertified drone at 9903.08.21's 100% or, where
  the importer claims the lower and 9903.08.22 also names the code, its 25%; an uncertified truck part at nothing,
  since note 38(j)(ii) keeps 9903.74.08's codes off 9903.74.09's list), out of every good the condition could
  reach (for certified truck parts, nearly all trade outside chapters 72, 73 and 76). It is paired only where the
  marts pair it, which they do for the certified drones with the car parts list because a proclamation settles that
  pair. Where two lists pay one of the two, the duty is the heading the user says the importer claims (the higher by
  default, the lower, or a named one). Two
  lists can be taken at once, with their overlap computed code by code, but not three. What a good on both pays
  comes first from a proclamation where the seed `stacking_rules` quotes one (eight pairs; truck parts against car
  parts, Proclamation 10984 clause (12), now one 25-point duty on Mexico's $52.21 billion on both lists instead of
  50 points; passenger vehicles against trucks, clause (9), one 25-point duty on the $225.4 million of 8704.60 on
  both; the EU drones' 15% cap with column 1 applied before the car parts duty, Proclamation 11055 clauses (3) and
  (4)), then from the headings' texts and the notes; that clause names declaring a part under one duty or the
  other, which is read as the rule for a part on both lists. Elsewhere, where the schedule is silent, both duties add.
  The share on a list is an
  upper bound: USTR's product exclusions, non-passenger vehicles under a listed code, parts not for passenger
  vehicles, goods under 15% metal by weight, the US content of USMCA vehicles, chips outside the technical bands of
  note 39, generic medicines and cabinets that are not wooden are not taken off (the page quotes each condition). Partners with their
  own heading for a list (Japan, the EU, Korea, the UK) need its rate typed in.
  Without a list part, the group Metals is left out of a scenario that starts from a country-wide heading, because the
  schedule excepts it.
- Canada and Mexico's own exceptions (9903.05.93 and 9903.05.94) free goods entered free under USMCA. Their scenarios
  take the share of each group that was, April 2025 to October 2026, from Census's monthly files, pooled over the 19
  months although the share fell through 2026, applied to 2023 trade. On the country page the share is of the whole
  group though it is applied to the part no unconditional list takes out; the diversion and every-origin pages use
  the share of that part. Claims Customs later denies are still counted. With two product lists at once the share
  is that of the whole group, not of the trade off both lists. Fuels, all on note 52's lists, have nothing left off
  them to measure, so the diversion pages keep the assumed half there, on a covered share of zero.
- Where two country-wide headings name one country (Brazil), the larger is used; whether they add up is not settled.
- "In force" means a stored document supports it and none ends it. Court rulings appear only if a Federal Register document
  reports them.
- A proclamation's annexes are printed only as page images, at the Federal Register too: the app stores where they
  are and how many pages they run to, but cannot quote or search their words.
- The IMF figures are totals with no product detail, so the US imports page cannot say which goods moved or why.
- First-round effects only: no exchange rates or supply chains. On a country's diversion page all other origins are
  one, with one rate (on a list, their own rates weighted by their dollars on it). The every-origin page separates
  them, with their country-wide duties and one product list if chosen, and pools the countries without a US tariff
  table or trade by code with no extra duty (on the list, the list heading's rate).
- The shipment pages do not classify goods. You give the HTS code (or type the ordinary rate), choose the product lists and
  say who exported and made goods under an order. Orders are found only by the HTS numbers their scope names, which
  guide but do not decide; open cases whose scope could not be read (listed on the worksheet for the origin) are not
  found. Deposit rates are read for 889 of the 907 orders found (the 18 left are in `data/adcvd/rate_gaps.csv` with
  the reason); the companies a review did not examine one by one are offered by name from 90 notices, and 6 notices
  that set a rate for them but name none are not (the worksheet warns when such a later rate may apply); rates per
  kilogram are shown, not counted. APHIS's and CBP's fees on air and cruise passengers are listed on the
  Fees sheet but never charged to an entry, since the ticket carries them. Whether a vessel qualifies for the Great
  Lakes and Cascadia fee or an exemption (a ferry's route, an aircraft's seats and catering), and which arrival of
  the year it is, is yours to say; a vessel that arrives sometimes as a barge and sometimes as a ship shares one
  yearly CBP limit across both, which the worksheet does not add up for you. FDA prior notice is shown as a step;
  whether goods are food is yours to say. Drawback refunds duty only, since whether fees come back depends on the claim. The conditions
  a proclamation sets on drawback are read only where the stored text prints them: paragraph (13) of 2026-06960 is cut
  off after (13)(b), and its annexes are not stored, so (13)(a) is yours to confirm. An informal entry is only checked against the $2,500 limit.
- 229 of the 11,414 ordinary rates in chapters 1 to 97 are sentences the program does not compute (sugar by degree
  of polarization, "on contents and container", "the rate applicable to each garment in the ensemble"); those codes
  ask for the rate to be typed. Agreement rates are listed, not applied, and only free trade agreement partners are
  matched to an origin: the beneficiary lists of GSP, AGOA and the Caribbean Basin programs are not stored.
- Of KORUS's 858 ways to qualify, 112 are not turned into a test, and 129 of CAFTA-DR's 1,190 (goods described
  in words, the 22.07 quota split, processes); the page quotes them. Of KORUS Annex 4-A's 109 ways, 8 are quoted
  only (the 10-digit tariff items of 54.07 and 63.03, and the "from: (a) ... or (b)" rules of 6107.21, 6108.21 and
  6108.31 among them); its visible lining rules and its rules for 42.02, 70.19 and 94.04 are not applied. Section
  XI's Rules 1 to 3 are applied against Appendix 4-B-1 as USTR prints it (no items); a replacement list a Party
  posted elsewhere, the triacetate filament yarn rule change still pending under Article 4.2.3 (the cuprammonium
  rayon yarn change of 54.08, from August 1, 2024, is applied by date of entry; a 5403.39 yarn counts as cupro only
  when its name says cuprammonium) and Annex 4-B's yearly cap of 100 million square meter equivalents are not read. A set's good given without
  its materials keeps the origin typed for it. A bought-in yarn is traced one step only: a fiber formed in a Party
  is taken as originating, without its own rule; the supplier block is for yarns (not fabrics), is not read for the
  goods of a set, and is not applied under USMCA; KORUS's rule for the yarns of 55.08 to 55.11 is kept as text, so
  there the user's mark decides. De minimis by weight counts every failing
  material, where Article 4.2.7 speaks of fibers and yarns. The chapter and section notes of both annexes are quoted with a rule, not
  applied, and the exclusions of Annex 6-B and Annex 4.6 are matched by code. Of USMCA's 1,417 ways to qualify, 178 use words the
  reader does not turn into a test (materials described in words, "more than one of the following", processes);
  the page quotes them and leaves them to the reader, and it quotes, without checking, conditions such as "at least
  70 percent by weight". A good or material given with 6 digits only is matched on a Party-specific item's whole
  subheading, which is stricter than the item. For the three items Section C leaves out, only the US lines are known
  (General Note 11 is the US text); General Note 11 gives 8702.90.bb both lines of 8702.90, buses of 16 or more
  persons included, where Section C gives its pair 8702.10.bb only the line for 15 or fewer. Annex 4-A's exclusions
  are matched by code, not by their descriptions ("containing over 10 percent by dry weight of milk solids"). The
  automotive Appendix (regional value content of vehicles and parts, steel and aluminum, labour value) and the
  chapter notes of chapters 61 to 63 (sewing thread, pocket bags) are not applied. The materials' codes, origins and
  weights are taken as given.
- The optimal-tariff page is a one-product textbook model with constant elasticities, one partner and partial
  equilibrium. The partner answers with its own optimal tariff, or in the punishment section with any share of it up
  to 300% (or, with straight lines, up to the prohibitive tariff); in the yearly game the threat of a punishment for
  ever is assumed, the cheater keeps its optimal tariff while punished, and only punishments up to the optimal tariff
  are treated as credible. With constant elasticities trade never stops, so there is no prohibitive tariff and a
  punishment is capped at 1000%. Straight lines need a supply elasticity of at least 1 on both sides (or sellers would
  be paid below zero before trade stops); the punishment section says so and draws nothing when one is lower. Other
  partners and exchange rates are left out.
- Signing dates, and for five actions the date of an announcement a stored document gives, are used as event dates.
  Leaks and announcements that no stored document dates are caught only if they fall in the 10 trading days before
  signing, and other news fell on the same days. The first three pre-event placebo designs share fewer days than the
  real windows, so their p-values for that window are too small; the shifted design keeps the shared days, but has
  only 1,892 different moved sets, all before the real actions, and neighbouring ones overlap almost entirely. Its
  forward side, which would compare the real weeks with ordinary weeks after the actions, draws nothing until the
  returns run more than 383 trading days past the last action with no new one. Moving the 14 groups of windows on
  apart needs far less room, but still 49 trading days more than the returns to 30 October 2026 leave, so it draws
  nothing yet either.
- The mapping from product groups to industries, and the direction of each event, were set by hand.
- The dated history starts with the stored data: headings and WITS averages on 2026-12-01, ordinary lines on
  2026-12-09. Until a later refresh is recorded, the What changed page has nothing to list. Its dates are the days the
  data was downloaded, not the days a duty legally started, and a status changed by hand in `data/programs.json`
  takes the date of the next refresh.
- The Power BI project has never been opened in Power BI Desktop or read from Snowflake; its measures are checked
  only by Python that follows their rules. The list marts have been recorded on one date, so the change measures
  of the What changed page are blank until a later list or Comtrade refresh is recorded; and since the marts are
  dated by their inputs, a heading re-rated without a new list or Comtrade download replaces that date's rows
  instead of adding a new date.
- Borders are Natural Earth's de facto borders and imply no position on any territory.
- A trade-flow line joins a partner's largest piece of land to the middle of the 48 contiguous states along the
  shortest path on the globe; it is not a shipping route, and it says nothing about where the goods were made beyond
  the country the US recorded. The IMF gives totals only, so a line cannot say which goods moved. Lines are linear in
  dollars, so most of the 204 are hairlines next to Mexico's, Canada's and China's; their hover still gives the
  figure. Over land only lines of 2 pixels or more answer the hover, so that a country under many thin lines can
  still be pointed at (its own tip names its line).

## What I learned

- **A printed rate is not a live rate.** Of the 637 chapter 99 headings in the stored schedule, 166 sit in the IEEPA
  range (9903.01 and 9903.02), whose duties have ended. Taking the schedule at its word would have charged them. The
  fix was `data/programs.json`: 14 tariff actions, each with a status (12 in force, 1 ended, 1 lapsed) that has to
  quote a stored Federal Register document word for word, and a test that fails if the quote is not there.
- **"Newest" needs a definition.** A company's deposit rate is the one from the most recent review that names it,
  but a court can order an old review recalculated and the amended results appear years later. Ranking notices by
  the end of the period they cover, not the day they were printed, keeps such an amendment from replacing a newer
  review's rate; a test with a made-up order checks it.
- **A company not examined is not "all others".** Most exporters under an order are never examined one by one, but a
  review that covered them gives them its own rate and names them only in an appendix. Reading that appendix and
  joining each name to the notice's rate in SQL moved Canfor's countervailing deposit from 12.12% (its 2023 rate) to
  14.08% (the 2024 review's rate for companies not examined, item 36 of its appendix), and offers 2,252 such names,
  1,930 of them at a rate different from the order's all-others rate.
- **A rate is not always in a table.** 50 orders had no rate because their notices printed none in a table of their
  own. Reading the sentence that states it ("The cash deposit rate for Onoda will be 24.27"), the country line over
  rows of one table for five countries, and the final determination an order points to read 30 of them, and every
  rate now quotes its line, which a test checks for all 7,018 rows.
- **Say when a figure is missing, and why.** The rate parser in `sources/hts.py` marks text it does not understand as
  `unread` instead of guessing a number (65 of 637 headings today). The store does the same for countries: 0 missing
  figures are left without a stated reason. Keeping fetching apart from parsing let every parser be tested offline on
  stored copies.
- **A model that is right on paper can still be wrong about the year.** The every-origin diversion model passes its
  hand-worked tests, yet its ranking of 58 origins has a rank correlation of -0.264 (p = 0.04) with what the IMF
  recorded for 2024 to 2025, and it gets 28 of 58 directions right, fewer than "every origin loses share" (36). The reason was the
  input, not the formula: today's duties are not the duties that shaped 2025. I now check which period a model's
  inputs describe before reading its output.
- **Twenty-four tests will find something, and calm days are the wrong yardstick.** On random placebo days, 61.1%
  of runs found at least one average below 5%. Placebo days also showed that comparing averages alone calls tariff
  days unusual because they were volatile, not because industries moved one way; the placebo t, which allows for
  each event's spread, does not. I expected the volatility to be the whole market's, but placebo days matched to the
  market move gave nearly the same p-values: the storm was in the industries, not the market. Matching each
  industry to its own volatility in the weeks before took away the last signing-window average left after Holm's
  correction. The synthetic runs in `benchmarks/run.py` showed
  why the choice of test matters too: with heavy-tailed returns the rank test found a planted effect 42.0% of the time
  and the t test 35.1%.
- **A finer split buys detail and pays for it in tests.** The 49 industries showed steel works rising 3.96 points
  on the day steel duties went up while the 12's manufacturing barely moved, and health services rising after
  duty increases while the 12's "Health and drugs" stayed flat. But 196 averages give about ten lucky passes, so
  Holm's line moved from 48 times the p-value to 196 times; only one average cleared it, and not against placebo
  days. I now decide the family of tests before looking at the results.
- **Events that share days are fewer events than they look.** Before signing, 12 of 18 duty-raising actions share
  days with another. Health stocks before eased duties looked like the one find left after Holm against matched
  placebo days, but three of its nine windows cover the same weeks; the calendar-time test, which counts each day
  once, and a t test with the shared days' covariance put its p at 0.128 and 0.303. A placebo is only as fair as its
  draws are like the real ones, and random days do not bunch the way tariff news did. Moving the real calendar of
  windows back as one block keeps the bunching, and luck then passes 5% more often (80.2% of runs, not 64.4%).
- **A small search engine can be honest.** BM25 over 3,504 stored passages with a citation on every line answered 37
  of 39 questions from an expected source. Of the four misses, two are wrong refusals ("polysilicon",
  "ship building port fees") and two are off-topic questions answered because they share words with a source. I kept the question set fixed after the first run, so the record stays fair. When the box learned to read two countries, I
  froze those 50 questions with their score in a dated file first and put the new questions in a new set, so the
  old figures can still be compared with later ones.
- **An exception can be a list or a condition, and only the list can be read.** Reading notes 50 and 52 cut
  Canada's central lost sales from $64.27 billion to $26.37 billion, but its largest exception (goods entered under
  USMCA) names no code, so the range is still $8.84 to $43.04 billion. Keeping the two kinds apart in one SQL column
  (`condition_text`) let the worksheet drop a duty only when the code alone decides, and ask the importer otherwise.
- **A legal text is data only where its grammar is regular.** Annex 4-B reads like a table, but 178 of its 1,417
  ways to qualify describe materials in words or set conditions by weight or process. Reading the regular ones into
  SQLite and quoting the rest, marked as not applied, kept the page from guessing; the excerpt test made each
  pattern of the grammar answer to a rule read by hand. Two traps were the PDF's: a footnote number glued to a
  code ("8407.3415") and a transitional rule printed before the one that replaced it in 2023.
- **A second engine is a check on the first.** The covered shares were first computed in SQLite, one partner at a
  time. Writing the same rule as a Spark job, with the list prefixes spelled out so the join is on equality, and
  requiring the two to agree to the dollar made each one's reading of the rule testable against the other; they agree
  within half a cent for the nine partners stored then.
- **A snapshot is only as good as its date.** dbt's snapshot stamps each period with the time dbt ran, and a
  heading that leaves the schedule is closed with that clock time too. Run a refresh's history a day late and it
  would say the schedule changed on the day of the run, not the day it was downloaded. Taking every date from the manifest instead (by overriding
  `snapshot_get_time`), rebuilding the scratch database from the CSV files each time, and replacing a day's record
  when it is run again on that day made the history reproduce byte for byte, which CI now checks.
- **Two averages of the same schedule need not be comparable.** My first rule for the binding overhang was
  "bound average minus applied average, never below zero". The data said otherwise: on fully bound schedules the
  bound average was below the applied one for 31 of the 160 reporters, the EU's and Japan's included, and
  Switzerland's bound average is 0.0%. Applied rates above bindings would break WTO rules, so the gap was telling me
  that the averages are not measured alike (most likely per-unit duties), not how much room there is. Flagging those rows instead of clipping them to
  zero, and refusing a single figure where lines are unbound, kept the measure to what it can say.
- **A list's own word for "open" is not a fact about the goods.** ITA's case list calls 1,214 cases open, but 307 of
  them have no notice whose scope names a code, and in a hand-checked sample most of those had no order at all, only an
  investigation. Reading the scopes also showed why the codes cannot settle coverage: 4011.20.1015 from China meets
  four orders, two on truck tires and two on steel wheels, because a wheel imported with its tire is a wheel. My first
  scope reader stopped at short lines such as "TR--Identifies tires" and found codes for 743 orders; reading to the
  next real section, and into the appendices a scope points to, brought it to 907.
- **A unit of quantity is a claim about the goods.** The obvious way to turn 5.25 cents per barrel into a percentage
  is to convert Comtrade's kilograms of crude into barrels, but that needs the oil's density, which differs by
  grade; the same goes for a rate per item on a code Comtrade counts in kilograms. Refusing every conversion that
  needs a guessed factor left $139.4 billion of fuel trade without an AVE (with nine partners), but each of the 4,446 AVEs of that time rests only on
  the rate, the trade and a quantity in the rate's own unit.
- **Customs arithmetic is order and rules, not hard maths.** The $7,985.70 owed on the sample China shipment is four
  lines, but each needs the right base (customs value, not landed cost), the right heading and its stacking rule, and
  the fee's floor and cap for the fiscal year. Writing each worksheet line with its rule made the errors easy to see.

## Next steps

Most useful first; the full list is in [docs/ROADMAP.md](docs/ROADMAP.md).

1. Read the product lists of the 38 proclamations whose annexes are printed only as page images, so that a list
   can be quoted from its annex and not only from the US notes of chapter 99.
2. Store the 2025 duties by product and month and run the every-origin model on them, so it can be judged fairly
   against the recorded 2024 to 2025 imports instead of today's duties.
3. Read the 16 orders whose deposit rates are still not read and could be (2 more are suspended by an agreement):
   15 need notices older than the Federal Register's online text, 1 a final determination the case search misses.
4. Teach the rate parser the 65 headings it reads as `unread`.
5. Flag the coverage report on a like-for-like basis (Comtrade's codes at FOB against the IMF's customs value),
   since freight decides most of today's flags.
6. Fix the question box's four recorded misses, now that the first question set is frozen with its score.

## Licences

Code by Victor Ashkar. Vendored D3, topojson-client and world-atlas keep their ISC licences in
`tariffatlas/web/static/vendor`. Data terms are listed per dataset in `data/manifest.json`.
