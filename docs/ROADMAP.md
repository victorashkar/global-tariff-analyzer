# Roadmap

Work for later sessions, most useful first. Each item should arrive with its tests.

## Data
- Read the exemption lists in the US notes (notes 50 and 52) and replace the coverage assumption where they can be matched.
- Add HTS chapters 1 to 97 ordinary rates for a product search by code.
- Add WITS bound rates and the share of duty-free lines.
- Keep earlier refreshes as dated snapshots and show what changed between two dates.
- Read the part of long Federal Register documents that is cut at 24,000 characters, starting with the annex text.
- Find and cite partner measures against the US (retaliation) from WTO notifications.
- Settle the stacking question for countries with two country-wide headings from the schedule notes.

## Map
- Arc lines for the largest US trade flows of a chosen country.
- Two-finger zoom and arrow-key movement.
- Compare two countries side by side.
- A time slider for WITS years.

## Analysis
- Product-list duties (metals, vehicles, wood, chips) as scenario parts, with the trade they really cover.
- Supplier switching: a second elasticity between origins.
- Event study on the 49-industry files, and a placebo test on random dates.
- A correction for testing many industries at once, shown next to t.

## Chatbot
- Questions about two countries at once, and follow-up questions.
- Fix the recorded misses (see benchmarks/results.json) on a new question set, so the old one stays a fair record.
- Optional language model for wording only, off by default, and never a source of figures.

## Engineering
- Browser tests that click the map.
- A scheduled job that checks whether the HTS release changed.
- Type hints checked in CI.
