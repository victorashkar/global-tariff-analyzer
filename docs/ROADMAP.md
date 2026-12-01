# Roadmap

What a trade-compliance analyst or customs broker would still need, most useful first. Each item should arrive with
its tests and its part of HOW_IT_WORKS.md.

## 1. What will this shipment cost? (nothing here yet)
- Customs value from the sale terms: additions and deductions, and the FOB basis against the CIF basis.
- Ordinary duty as it is written in column 1: ad valorem, specific and compound rates.
- Chapter 99 duties on top, with the rule that keeps section 232 goods out of the country-wide section 301 duties.
- Merchandise processing fee with its floor and cap, and harbor maintenance fee.
- A worksheet that shows every step, a form, a CSV of many shipments with an error for each bad row, and exports.
- The same product priced from several origins.

## 2. Where does lost trade go? (one model only)
- A two-level CES model and the SMART formulas next to the single-elasticity one, with when each is right.

## 3. What does a tariff average hide?
- Spread across product groups, the welfare-weighted average, tariff escalation and effective protection.

## 4. Is the event-study result luck?
- p-values, a correction for testing many industries, and rank tests that do not assume normal returns.

## 5. Comparing
- Two countries side by side, and all countries ranked by exposure.

## 6. Data
- Read the exemption lists in the US notes (notes 50 and 52) and replace the coverage assumption where they match.
- HTS chapters 1 to 97, so that the ordinary rate is looked up by code and not typed in.
- WITS bound rates and the share of duty-free lines.
- Dated snapshots of each refresh, and what changed between two dates.
- The annexes of long Federal Register documents, now cut at 24,000 characters.
- Partner measures against the US from WTO notifications.

## 7. Later
- Product-list duties as scenario parts, with the trade they really cover.
- Question box: two countries at once; a new question set before any recorded miss is fixed.
- Map: arrow keys, two-finger zoom, trade-flow lines.
- Browser tests that click the map.
