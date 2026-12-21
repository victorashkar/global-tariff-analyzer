# Design

## Problem

Since January 2025 the US has added, changed and ended extra import duties (chapter 99 of its tariff schedule) many
times. A buyer, a customs broker or a student who wants to know "what does this shipment from China owe today, and
why?" or "where would US buyers turn if Vietnam's duty went up?" has to read three things that do not agree with each
other: average tariff tables that are a year or more old, a tariff schedule that keeps printing duties that have
ended, and the Federal Register notices that say which ones still run. This project puts them side by side, with a
source and a date on every figure.

## Who uses it, for what

- A trade-compliance analyst or broker: the duty on one shipment or a file of them, step by step, with the rule that
  applied to each line; whether a good qualifies for an agreement's rate by its regional value content; drawback.
- A business or economics student: a country's tariff structure, where trade may move under a duty (three methods,
  with when each is right), the optimal tariff of a large importer, and whether US industry stocks moved on tariff
  news.

It is not a classification tool, a filing tool or a forecast.

## Data

Real public data only, listed with links, licences and dates in [DATA.md](DATA.md): World Bank WITS tariff tables
and the bound rates WITS computes (published as World Bank indicators), the bound duty of every tariff line of twelve WTO Schedules (the WTO's Consolidated Tariff Schedules, read from its public pages) with UN Comtrade's US exports by code to the places they bind,
the USITC tariff schedule (chapters 1 to 97 and headings 9903), the Federal Register API, World Bank indicators, IMF trade by partner (US imports for 2022 to 2025), US Census Bureau imports from Canada and Mexico by code and special program claimed, and from every country by 10-digit number in chapters 44, 87 and 94 (from Canada and Mexico by month in the 13 chapters where a section 232 list names lines of 8 and 10 digits),
the WTO's notices of proposed suspension of concessions against US goods (Article 12.5 of the Agreement on Safeguards, docs.wto.org) with UN Comtrade's US exports by code to the members they tax and Eurostat's Comext imports of each EU member from the US by 8-digit CN line, which the EU's lists are matched to line by line,
and the Kenneth R. French industry returns. A small synthetic sample of shipments is made by a script and labelled synthetic wherever it shows.

## Architecture

1. `tariffatlas/sources/`: one reader per source; fetching and parsing are separate, so parsing is tested on stored
   copies.
2. `store.py` and `programs.py`: stored data, a citation for each figure, and the status of each tariff action backed
   by a quoted document. `tariff_book.py` loads chapters 1 to 97 into an in-memory SQLite database whose tables and
   queries are plain SQL files in `tariffatlas/sql/`. The USMCA Section C lines no longer in the schedule are followed
   to today's lines by the recursive view `origin_item_successor` over the seed `section_c_concordance` (the dbt model
   `stg_section_c_concordance` walks the same steps), so `customs/tariff_shift.py` applies an item's rule to them. The
   three items the rules name and Section C leaves out come from the seed `section_c_supplement` (US lines quoted
   from HTSUS General Note 11) into the same tables, with a table `origin_item_supplement` of where each was read. The
   automotive Appendix to Annex 4-B comes from two seeds quoting its stored text, `automotive_core_parts` (Table A.1)
   and `automotive_thresholds` (Articles 3, 6 and 7), into the tables of `sql/automotive.sql`, which
   `customs/automotive.py` reads by SQL for the four tests of a passenger vehicle or light truck (the dbt model
   `stg_automotive_requirements` sets the same thresholds out one row per vehicle). The product-specific rules of KORUS
   Annex 6-A, KORUS Annex 4-A (Section XI, chapters 50 to 63, put in Annex 6-A's layout by `textile_layout` first)
   and CAFTA-DR Annex 4.1 come from the seed `fta_origin_rules` (read by `sources/fta_rules.py` with the USMCA
   reader, each row naming its passage and, for chapters 50 to 63, the fiber, yarn or fabric stage its way starts
   from) into the same `origin_rule` and `origin_alternative` tables, marked by agreement, with their exclusions from
   de minimis in `sql/fta_de_minimis.sql`; `customs/tariff_shift.py` takes each agreement's terms (annex, de minimis
   article and base, exclusions, textile article and its share of the weight: 7% under KORUS Article 4.2.7, 10%
   under CAFTA-DR Article 3.25.7) from one table. KORUS short supply and sets sit in `customs/korus_textiles.py`,
   which reads two seeds the store loads, `korus_short_supply` (Appendix 4-B-1, one row per entry; as printed, none)
   and `korus_textile_provisions` (the quoted Rules 1 to 3, Annex 4-B, Article 4.2.8 and ITA's date for Annex 4-B's
   end): a material marked short supply passes in place of its change of classification only when the Rule for the
   good's chapter, its stage, the user's tick, a stored entry and the date all agree, so the list as stored, not a
   flag in the code, decides; a set is judged by Article 4.2.8 (or CAFTA-DR's Article 3.25.9, in the same seed under
   its own agreement) from each good's value and origin, and no rule is applied to the set as a whole. Each good's
   origin is traced through `tariff_shift.assess` on its own code, materials and weight where they are given, the
   same function a single good goes through, so a set has no second implementation of the rules to drift from the
   first; a good without materials, or whose rule the program cannot decide, keeps its typed origin and is marked
   typed, so the result always says which goods' origins rest on a word typed by the user. The workbook keeps the one
   reading no formula can make (does a material make the change of its good's way) as an input on the Set materials
   sheet, and does the rest (de minimis by weight or value, the good's origin, the set's share) in formulas.
   A bought-in yarn is traced the same way (`customs/yarn_suppliers.py`): its fibers formed outside the Parties are
   run through `tariff_shift.assess` on the yarn's own code, so the yarn's rule comes from the same SQL over
   `origin_rule` as any good's, and the finding replaces the user's `originating` mark on the material line before
   the good's rule runs; the mark is kept only where no supplier block is given, and the result marks it typed. A
   yarn found originating leaves the tested materials and its value moves from VNM to VOM, as accumulation does under
   USMCA, so the value content and the tariff shift agree. The workbook keeps those yarns as Origin check rows whose
   "counted as originating" is a formula over the Suppliers sheet, so a reviewer can undo the trace by changing a
   fiber's country. The seed `yarn_supplier_traces` records the yarn rules the worked cases used, written from the
   app's own finding, and a dbt test holds each to its row of `fta_origin_rules`.
   A bought-in fabric (`customs/fabric_suppliers.py`) is the same step one level up, written in the same supplier field
   (yarns under it on `-` lines, their fibers on `--` lines) so that one reader and one `apply` decide every bought-in
   material: each yarn is found first (`yarn_suppliers.trace`, or as typed), the yarns found non-originating are run
   through `tariff_shift.assess` on the fabric's own code, and the fabric is counted in the good's rule as found. The
   good's yarns and the fabrics' yarns share the Suppliers sheet, so the Fabric suppliers sheet reads each yarn's
   origin from the same formula a reviewer changes. A good of a set carries its own supplier blocks (`>` lines) and
   `korus_textiles.trace` runs them through the same `apply` before the good's rule, so a set's share rests on goods
   traced down to their cotton.
   A rule changed after USTR printed its annex is not written into `fta_origin_rules`, which stays what the annex
   prints (its dbt test finds every row's words there). The change is a seed of its own, `fta_rule_amendments`, read by
   `customs/rule_amendments.py`, and `tariff_shift.assess` passes the book's rules for the good's code through
   `in_force` with the date of entry: before the amendment's date the printed way, on or after it the amended way
   (same `Alternative`, new words and codes), and each `RuleResult` carries a `Choice` saying which applied, so the
   page, the workbook's Origin check and Sources sheets and the brief's *Rule in force* slide explain the same
   decision. An amendment is matched to its rule by agreement, range and the printed way's words, so a re-issued annex
   is not changed twice. Where the new words describe a good a code cannot (cupro yarn among "any other good of
   subheading 5403.39"), the way gets `described_from`: the code plus a word the material's name must have, tested
   before the exceptions in Python and by `SEARCH` in the workbook's formulas.
3. Domain modules, each one idea: `customs/` (value, rates, stacking, deposits, fees, drawback, origin content),
   `impact.py` (first-round price and quantity), `binding.py` (room under WTO bindings), `diversion.py` and `trade_shift.py` (where trade moves),
   `terms_of_trade.py`, `structure.py`, `ranking.py`, `events.py` (two windows, the t test, a calendar-time portfolio and a t test adjusted for
   shared days, counted again by `sql/shared_event_days.sql`), `placebo.py` (three placebo designs per window, the third
   matched to each industry's volatility by a query in `sql/`, and a fourth for the pre-event window that moves the
   real set of windows together by one offset, back before the actions or on after them where the whole set fits, so
   its draws share days as the real ones do, and a fifth that moves each group of windows that share days on by its
   own offset, keeping draws whose moved groups share no day; `sql/moved_window_days.sql` checks, by group and offset,
   no moved day lands on a real window or past the data's end), both run on the 12 and on the 49 French industries
   (`market_refresh.py`), and `significance.py`, `recorded.py` (IMF imports
   by partner) and `model_check.py` (the diversion model against them), `retrieval.py`, and the
   chatbot in three parts: `question.py` (what a question names), `answers.py` (cited lines from the store) and `chat.py`
   (which rule answers).
4. `warehouse/`: a dbt project on DuckDB, run by `scripts/refresh.py`, that keeps dated snapshots of the
   headings, ordinary rates and WITS averages in `data/history/` as CSV; `history.py` reads them for the app. Its
   mart `scenario_list_coverage` gives the share of each partner's trade by group on each product list (US notes
   16, 20, 31, 33, 37 to 40 and 43; 31 lists, each with its note's narrowing condition and the headings its goods are
   "not subject to"; five given by a condition the user must state, with the share of the listed trade that meets it,
   the rest charged at the heading the note pairs the list with (`int_condition_pairs`, from the seed
   `condition_pairs`, applied unit by unit in `int_condition_units`: an uncertified drone to 9903.08.21 or .22); and
   the UK's car quota of note 33(i), `int_list_quotas`, the share of the cars' dollars within the quota when the mart
   `quota_fill_monthly` fills it month by month from Census's 2026 counts (2025's standing in, and marked so, for the
   months not yet published), 25,000 a quarter and 100,000 a year, at
   9903.94.31's 7.5, the rest at the list's 25),
   which the country scenario applies to a list duty; the mart `list_pair_overlap` splits each pair
   of lists into the trade on A only, B only and both, unit by unit on the same split (`int_list_units`), for a
   scenario with two lists, and settles what a good on both pays from a proclamation's rule where the seed `stacking_rules`
   has one (each quoting its stored Federal Register document), else from the headings' "Except as provided in"
   clauses, the notes' "not subject to" lists and note 43's mutually exclusive headings (`A only`, `B only`,
   `one of the two` (charged as the heading the importer claims: the higher, the lower or a named one), `both add`,
   `cap, then add` for a cap that counts the column 1 rate applied before an addition, or
   `not settled`; the rule of each pair is settled once in `int_list_pair_rules`), and the mart `list_triple_overlap` cuts each set of
   three lists that name a good in common into seven parts the same way (each list only, each pair only, all three), a
   good on all three paying the headings no other of the three leaves out, by the rules of their pairs, for a scenario
   with three lists; `customs/stacking.py` reads the same seed to apply such a cap on a shipment as a line of its own. Both list marts charge each
   partner its own rate on a list where a heading the list's note names sets one (`stg_partner_list_rates`: the 15%
   in all of Japan, the EU, Korea and Taiwan on cars, car parts and wood products, the UK's 10 points on wood
   products), and the diversion pages cut a group into the goods on the chosen lists and the rest, each a market with
   every other origin at its own rate (`trade_shift.group_markets`, `every_origin`). The Tableau star and the
   Power BI model take the lists as a dimension keyed on the list and the heading whose rate a partner pays
   (`rate_key`), so a slicer on the heading picks a list and one overlap measure serves any pair. The mart `usmca_claimed_share` gives, per WITS group, the share of Canada's and
   Mexico's US imports entered free with a USMCA claim (Census, by code, program indicator and rate provision,
   read by `sources/census.py` from the monthly import files, one stored file per month from April 2025), on all
   trade, off the unconditional lists of US note 52 (`stg_note52_lists`, `int_note52_code_shares`) and off each
   product list on the same split. The mart
   `usmca_claimed_share_recent` reads the same scopes, plus the trade off both lists of each pair, over the latest
   12 months and weighted to recent months (the windows in `macros/month_windows.sql`); the Canada and Mexico country
   scenarios use its latest 12 months off note 52's lists (off the chosen list or lists) in place of the assumed share
   that meets the USMCA condition, and show the lost sales under every window; the diversion and every-origin pages
   use the same window off note 52's lists and show their results under every window (`trade_shift.window_runs`,
   `origin_windows`). It reads
   `usmca_claims_monthly`, an incremental model keyed on year, month, partner and code, so a new month's file adds
   that month and leaves the earlier ones alone (delete+insert on DuckDB, merge on Snowflake, chosen by a dispatched
   macro); on Snowflake the monthly files land in a RAW table that Terraform creates, appended by one COPY INTO. In
   the 13 chapters where the car, wood, steel and aluminum derivative and truck lists name lines of 8 and 10 digits
   (`census.CLAIM_CHAPTERS`, the dbt var `usmca_line_chapters`, checked against the stored lists by
   `census.claim_chapters`), the claims are also stored by 10-digit number (`data/census/usmca_monthly_hts10/`, the
   incremental model `usmca_claims_monthly_hts10`, keyed on year, month, partner and number, with its own RAW table
   `CENSUS_MONTHLY_HTS10`); `int_usmca_hts10_list_marks` gives each line every list that names it, taken at each
   build rather than stored in the incremental model so that an amended list marks old months too;
   `int_usmca_hts10_lines` flags each line on or off the car and wood lists (the macro `mark_vehicles_wood`, the rule
   of `int_vehicles_wood_lines`), the steel and aluminum derivatives, the trucks and the truck parts, and note 52's
   lists, `int_usmca_claims_parts` reads a month by line in those chapters when it has the lines and by code
   elsewhere, and `int_usmca_scopes` gives a line 1 or 0 in each scope, every scope but `all` leaving the car and wood
   lines out, so a code split between a list and the goods off it keeps each part's own claims instead of one share
   taken as independent of the list (a dbt test holds the lines to the 6-digit file of their month to the dollar).
   Outside those chapters the files of every chapter (`data/census/usmca_monthly_hts10_all/`, latest 12 months) are
   summed by month and line in a second incremental model, `usmca_claims_monthly_hts10_all` (a post-hook deletes the
   months the files no longer hold), and by the Spark job `usmca_claims_hts10` (`data/census/usmca_claims_hts10_all.csv`,
   RAW table `USMCA_CLAIMS_HTS10_SPARK`); dbt tests hold the lines to the 6-digit claims to the dollar and the Spark sums
   to the model within a cent. `int_usmca_note52_split_lines` picks out the codes note 52 lists only in part, and
   `int_usmca_claims_parts` reads just those by line, so the scope `note52` takes each line's own claims instead of
   the code's claims spread over its dollars (every code by line would multiply 176,000 rows by every scope). The
   mart `vehicles_wood_off_lists` gives each partner's trade per WITS group off the passenger-vehicle list (note 33(b))
   and the wood-product lists (note 37(b), (d), (f)), whose goods the country-wide headings leave to their own section
   232 heading (9903.05.90): each 6-digit code of its trade split by the partner's own 2025 Census lines by 10-digit
   number in chapters 44, 87 and 94 (`stg_census_hts10`, read by `sources/census.py` from the December monthly file;
   `int_vehicles_wood_lines` marks each line), and a dbt test holds those lines to Census's 6-digit totals. The
   country, diversion and every-origin scenarios charge the country-wide duty on the share off both lists only
   (`impact.group_coverage`), without taking a chosen car or wood list's slice out twice; on Snowflake the 10-digit
   file lands in its own RAW table (`CENSUS_HTS10`, created by Terraform), appended by one COPY INTO.   The mart `partner_measures_on_us` matches the product lists of the WTO notices against US goods
   (`sources/wto.py` reads the PDFs; `stg_wto_notice_lines`) to US exports by 6-digit code to each member they tax
   (`stg_us_exports_hs6`) and gives per partner, notice and WITS group the share listed and the points of extra duty;
   `measures.py` adds the points to WITS's rate on US goods for the map and the country page, or says why nothing is
   added; on Snowflake the lines land in a typed RAW table (`WTO_NOTICE_LINES`, created by Terraform). The mart
   `bound_rates_by_group` averages the bound rates of every line of the Schedules read (`stg_wto_bound_lines`) by place
   and WITS group, simple and weighted by US exports by code (`stg_us_exports_bound`), beside WITS's MFN averages, and
   gives the overhang only where the gap is room (not negative, not a group bound mostly per unit); `line_bindings.py`
   reads it for the country page and the map, the Tableau extract has it as a ninth fact and Power BI as a table with a
   trade-weighted overhang measure, and a dbt test holds it to the PySpark job `bound_rates.py`. The macros of
   `macros/portable.sql` write the SQL that differs for DuckDB and for
   Snowflake, the project's second target, which CI compiles but which has never run against Snowflake. More models shape the history as a
   star schema (a fact of rates by country, group and refresh date, a fact of list coverage and a fact of USMCA
   claims by month; dimensions of country, product group, refresh and list), which `scripts/tableau_extract.py` writes into a Tableau extract with the Hyper API, beside a
   hand-written workbook (`data/tableau/`). The same star (with the monthly claims), a date table (`powerbi_dates`, from the first claims month),
   the two list marts and `usmca_claimed_share_recent` are the Power BI project in `powerbi/` (a PBIP saved as TMDL and PBIR text), which reads them as CSV from
   `data/powerbi/` and `data/history/` or from Snowflake's MARTS schema by a parameter; its DAX measures divide
   summed dollars and are held to the app's figures by tests that follow their rules in Python. Never opened in
   Power BI.
5. `airflow/dags/refresh_trade.py`: an Airflow DAG that fetches US imports by code with one retrying task per
   partner, because the free Comtrade address throttles, and a task `census_hts10` that fetches the Census 10-digit
   lines and builds the models that read them before the history is recorded, and a task `census_claims` that fetches
   the new months of USMCA claims by code and by 10-digit number and builds the two claims marts with their tests, and
   a task `census_claims_all` after it and `census_hts10_all` that runs the Spark job `usmca_claims_hts10` and builds the
   claims with the model of every chapter's lines and the tests holding it to the 6-digit claims and to Spark, and a
   task `bound_schedule` mapped over the WTO Schedules of `bound_refresh.SCHEDULES` (one paced, retried instance per
   Schedule, in a one-slot pool `cts`, each staged in `.cache/bound_schedules`), whose `bound_merge` writes
   `data/wto/bound_lines.csv` only when every Schedule came in and otherwise lists the missing ones in
   `bound_gaps.csv`, before `bound_lines` weights them by US exports and builds the mart; the steps are plain Python in `trade_refresh.py`, which
   `scripts/refresh.py` also runs without Airflow. The tasks are weighted by each partner's 2025 US imports (IMF),
   largest first, share a one-slot pool `comtrade`, and are chosen with `TRADE_PARTNERS` and `TRADE_TOP_N`; a
   `report` task checks each partner's codes against its IMF total (`coverage_report.csv`), after a `reconcile` task
   has built the dbt mart `comtrade_imf_reconciliation` (seven bridges in whole dollars from each partner's IMF figure
   to its Comtrade codes, from Comtrade's totals at CIF and FOB, Census's totals by country and its chapter 98 and 99
   lines, and the seed `partner_areas`), whose largest bridge is the reason the report gives a flagged partner, and
   the model `int_valuation_basis` (each partner's FOB / CIF from Comtrade's totals). The report scales each code
   by its own ratio from `freight_by_code` (Census's charges by 10-digit line; the partner's ratio only where Census
   has no line, and for chapter 99), so the flag compares customs value with customs value (`flagged`), and keeps the flag at CIF
   beside it (`flagged_cif`); the reason at FOB is the largest bridge once valuation is taken out.
   `airflow/dags/refresh_markets.py` runs the markets refresh as a DAG of its own: `fetch` (the French factors and
   the 12- and 49-industry files, retried, in a one-slot pool `french`), `events`, the five placebo designs as
   six parallel tasks (the shifted design once per side, `placebo_shifted` and `placebo_shifted_forward`, and the
   groups moved on apart, `placebo_grouped_forward`; each
   starts its own generator from the seed, so they give the same figures apart), and `check`,
   which counts shared days again in SQL and numpy and only then writes the placebo files. The steps are plain
   Python in `market_refresh.py`, which `scripts/refresh.py events placebo` also runs without Airflow.
6. `tariffatlas/spark/covered_shares.py`: a PySpark job in local mode that turns every partner's trade by code
   into a covered share per WITS product group (`data/comtrade/covered_shares.csv`), joining the lists of notes 50
   and 52 by code prefix; tests hold it to the SQLite query `exempt_trade.sql` to the dollar. A later step,
   `tariffatlas/spark/covered_shares_hts10.py`, rewrites Canada's and Mexico's rows with each code of every chapter
   measured by the dollars of its 10-digit lines (Census's monthly files of all 97 chapters, latest 12 months, the
   chapters a parameter `--chapters`; note 52's single-line entries included) instead of the even split, each row
   marked by its basis, so that the covered share and the USMCA claims on it are measured alike; the dbt model
   `int_note52_code_shares` takes the same line shares, and a dbt test holds the two together. In the same Spark
   session, `tariffatlas/spark/ordinary_rates.py` writes the simple and trade-weighted ordinary US rate of each
   partner's own goods per group (`data/comtrade/ordinary_rates.csv`, rates per unit counted apart and listed in
   `non_ad_valorem.csv`); tests hold it to `ordinary_rates.sql` within 0.01 points. A third job,
   `tariffatlas/spark/unit_values.py`, turns the rates per kg, item, dozen or liter into ad valorem equivalents from
   the net weight and quantity Comtrade gives with each code (only in the rate's own unit; any other line keeps its
   reason in `unit_values.csv`), each unit value scaled from CIF to FOB by the partner's ratio of Comtrade's totals
   (US duty is charged on customs value; `ordinary_rates.csv` shows the ratio as `fob_to_cif`), and adds averages
   with them to `ordinary_rates.csv`; `unit_values.sql` gives the same AVEs. A fourth, `tariffatlas/spark/unit_values_hts8.py`, does the same from each 8-digit subheading's own unit
   value, Census's 2025 imports by 10-digit number with their quantities and units added up to the subheading
   (`data/census/imports_hts10_units.csv`), which also converts rates per barrel, proof liter, pair, square meter,
   gross, thousand and kilogram of a content, adds four more columns of averages and three that say how much trade
   each level covers and which one the scenarios start from; `unit_values_hts8.sql` gives the same AVEs (Census's
   values are customs value already, so these are not scaled). Each job reads and writes under `--base`
   (`data/` locally); `databricks.yml` and `resources/` run the five (with `list_sets.py`, the exclusive parts of each set of lists) as one Databricks job of five tasks on a job
   cluster over a Unity Catalog volume (written, never deployed). The app reads the CSVs.
   `infra/` is Terraform for both: the Snowflake database with one schema per dbt layer (RAW, STAGING, MARTS), an
   XSMALL warehouse that suspends after 60 seconds under a monthly credit monitor, the stage and file formats, the
   typed RAW tables of the Census files (monthly by code and by 10-digit number, and the 2025 lines) and of Comtrade's totals (`COMTRADE_TOTALS`, emptied and refilled by LOADER), three
   roles with the least privileges (LOADER, TRANSFORMER for dbt, READER for dashboards, select on MARTS only), and
   the same Databricks job checked out from git. Validated and planned against mocked providers in CI, never applied.
7. `web/`: a Flask app, one blueprint per subject, server-rendered pages and CSV exports; the shipment pages also
   export an Excel workbook (`customs/workbook.py`) and a PowerPoint brief (`customs/deck.py`) from the same
   computed entry; the origin page exports its workbook (`customs/origin_workbook.py`, with an Automotive sheet for a
   vehicle) and a brief of its own (`customs/origin_deck.py`) from the same result. The map is vendored D3, so
   nothing is loaded from the internet except the News tab. Its trade-flow lines come from `/api/flows`
   (`web/flowdata.py`), which calls `recorded.shift`, the function behind the US imports page, and computes each
   line's width and change class on the server, so the figures a reader hovers are those a Python test checks by
   hand. The browser draws them as great circles on the canvas and keeps them as `Path2D` objects for the hover.
   Pinch zoom keeps the two pointers of a touch screen in a map and zooms by the change in their distance, holding
   the point between them still. `browser_tests/` drives the page in Chromium with Playwright from its own image,
   pinned by digest, on an internal compose network with the app container. A kept version lives in the page's link; for a team,
   `customs/sharepoint.py` (run by `scripts/sharepoint_library.py`) publishes its workbook and brief to a SharePoint
   document library through Microsoft Graph with eleven columns (entry date, origin, HTS code, total, schedule date,
   version id, the kept inputs, the file, the two the review sets, and the exporter and producer chosen), and reads the library back to mark the
   versions whose total today's stored data changes or whose schedule date precedes a recorded change that can move
   them (`versions.schedule_changes`, shared with the shipment page). Graph is reached through one `send(method,
   url, headers, body)` function, so tests replace it with a recorder; the library's columns and views are a PnP
   provisioning template in `sharepoint/` with a column-formatting JSON, and a test holds them to the fields the code
   writes. It signs in as an app with a certificate, only when its four `SHAREPOINT_*` settings are all set; with none
   the app is as before. Never run against a real tenant.
8. Docker: `Dockerfile` (the app, non-root, a read-only copy of `data/`) and `airflow/Dockerfile` (Airflow
   standalone, dbt, PySpark and Java 17), started together by `docker-compose.yml`, whose named volumes hold the
   per-call Comtrade cache, so that the hours-long trade run can stop and resume, and the French returns with the
   placebo parts passed between the markets DAG's tasks. The DAG reads its pause and retry
   waits from `TRADE_*` environment variables, with its own values as defaults.

## Interface

A local web app started with `python -m tariffatlas`. The map (2D or a 3D globe) colours countries by a chosen
measure, or draws a line from each partner to the US as wide as its recorded imports and coloured by their change;
clicking a country opens its panel and a link to its page. Mouse, keyboard (arrows, +, -, 0, M, G, F) and two
fingers on a touch screen all move it. Every result page has a form to change inputs, a table that shows how the
result was reached with the rule or source of each line, and a CSV export. Empty or unreadable input returns the page
with a message naming the field, never a server error.

### Design tokens

`tariffatlas/web/static/style.css` begins with one `:root` block of CSS custom properties, the only place a colour is
written (a test greps the rest of the file, the templates and the scripts for hex, `rgb()` and named colours). Each
colour is `light-dark(light, dark)`; `color-scheme: light dark` lets the browser pick the half from the system
setting, and `data-theme="light"` or `"dark"` on `<html>` narrows it to one. `theme.js`, loaded without `defer`
before the stylesheet (the Content-Security-Policy allows no inline script), sets that attribute from
`localStorage["theme"]` before the first paint, and the header button writes it.

| Group | Tokens | Light | Dark |
|---|---|---|---|
| Surfaces | `--bg`, `--surface`, `--surface-sunken` | #f7f9fb, #ffffff, #eef1f5 | #0f151c, #17202a, #1d2833 |
| Text | `--ink`, `--muted`, `--accent`, `--on-accent` | #17212b, #4f5b68, #1f5fa8, #ffffff | #e6ebf0, #a3afbc, #7cb4f0, #0f151c |
| Rules | `--line`, `--line-strong` | #dfe4ea, #8a96a3 | #2c3947, #5f6e7e |
| Focus | `--focus` | #b45309 | #f5b041 |
| Boxes | `--warn-bg`/`-edge`, `--error-bg`/`-edge`, `--missing-bg`/`-edge` | pale amber, rose and grey | deep amber, rose and slate |
| Map | `--map-sea`, `--map-sea-glow`, `--map-graticule`, `--map-border`, `--map-land`, `--map-dot-edge`, `--map-chosen`, `--map-us`, `--map-hatch-bg`, `--map-hatch-line` | pale sea, white borders | near-black sea, sea-coloured borders |
| Map ramp | `--ramp-1` to `--ramp-6` | #5d8fc4 to #123363 (mid blue to navy) | #3f6fa8 to #d8e8f8 (mid blue to near white) |
| Flow lines | `--flow-1` to `--flow-5`, `--flow-none` | red, orange, grey, blue, deep blue, dark grey | coral, peach, grey, sky, blue, light grey |
| Charts | `--chart-1`, `--chart-2` | #1f5fa8, #b45309 | #7cb4f0, #f0a060 |
| Shadow | `--shadow-colour`, `--shadow-1`, `--shadow-2` | ink at 12% | black at 50% |

Theme-free tokens: spacing `--space-1` to `--space-6` (0.25, 0.5, 0.75, 1, 1.5 and 2 rem), a type scale on a
16-pixel body with a ratio of 1.2 (`--text-xs` 0.75rem to `--text-xxl` 1.728rem), `--radius-s` 4px and `--radius-m`
8px, and motion `--duration-fast` 120ms, `--duration` 200ms and one easing curve; `prefers-reduced-motion` sets both
durations, and every transition and animation, to 0s.

Rules the palette keeps, checked by `tests/test_design_tokens.py` in both themes: every text token (`--ink`,
`--muted`, `--accent`) reaches 4.5:1 on every background token (WCAG 1.4.3), and `--on-accent` on `--accent`; every
ramp step, flow colour and the chosen-country outline 3:1 against `--map-sea`, and the focus ring and chart colours
3:1 against the page and the panels (WCAG 1.4.11). A ramp cannot run from pale to dark on either background and keep
3:1 at both ends, so each theme runs its ramp away from its own sea: darker for more on the pale sea, lighter for more
on the dark one. The flow-line API (`/api/flows`) still names each class's light colour for other readers; the map
draws the class's token.

The map is a canvas and cannot read CSS directly, so `map.js` resolves each token through a hidden element's computed
colour, and reads them again on the `themechange` event `theme.js` sends when the button is pressed or the system
setting changes (with nothing stored). The SVG charts of `tariffatlas/charts.py` keep their `fill` attributes for the
SVG on its own and add a class per mark (`f-ink`, `s-grid`, `f-series-1`...), which the stylesheet paints from the
tokens.

Layout: every table sits in a `.table-scroll` box that scrolls by itself (sideways on a narrow screen, down past 80%
of the window's height) with a sticky header row and first column; the wide result tables (`.wide-table`) keep at
least 40rem. Forms stack to one column under 640px, and the navigation folds into a Menu button under 860px when
JavaScript runs (without it the links stay in the header). Browsers without `light-dark()` (before Chrome 123,
Firefox 120 and Safari 17.5) would draw the pages without colours; the app is not built for them.

## What sets it apart

Not a tariff lookup and not a dashboard over one dataset: the point is that each live US duty is tied to the document
that keeps it running, and each computed figure can be traced back by hand (see the worked examples).
