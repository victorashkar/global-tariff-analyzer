# How it works

Written so that a business student can explain every part.

## 1. The words

- **Tariff (duty):** a tax on an import, usually a percentage of its value (ad valorem).
- **MFN rate:** the rate a WTO member charges other members when no trade agreement applies.
- **Applied rate:** the lowest rate really on file for that partner. It is below MFN when an agreement or a
  preference applies. US rates on Canadian goods are an example.
- **Simple average** counts every tariff line once. **Weighted average** counts lines by how much is traded.
  A very high tariff stops trade, so it almost disappears from the weighted average.
- **HTS chapter 99:** the part of the US tariff schedule that holds extra duties on top of the ordinary rate.
- **Section 232** is national security, **301** is unfair practices, **122** is balance of payments (150 days at
  most unless Congress extends it), **338** is discrimination against US commerce, and **IEEPA** is the
  emergency-powers law used in 2025.

## 2. Where each figure comes from

| Figure | Source | Catch |
|---|---|---|
| Rates by product group | World Bank WITS | One or more years old; no chapter 99 duties |
| Extra US duties | USITC HTS, headings 9903 | Ended duties stay printed |
| Is a duty still running? | Federal Register | Each status quotes a document word for word |
| GDP and goods exports | World Bank | Latest year differs by country |
| Industry returns | Ken French library | Only computed results are stored |

A blank cell in WITS means "not reported". It is stored as unknown and never as zero. If a table is missing, the
app shows the reason.

## 3. Reading the US schedule

The schedule is sentences, not a table. For each heading the program reads:

1. **Who:** the country named after "product of". It looks for long names first, so "Equatorial Guinea" is not
   read as "Guinea".
2. **What kind of rate:** "the duty provided ... + 12.5%" adds 12.5 points. A bare "12.5%" is a total: a good with a
   4% ordinary rate pays 8.5 more. "No change" adds nothing. Text it cannot read gets no number.
3. **Status:** headings of ended actions are marked ended. A heading can also switch itself off, for example with
   the note "provision suspended" or a start date in 2027.

## 4. The effect of a tariff, by hand

Take $100 of imports, no old duty, a new 10% duty, full pass-through and an elasticity of 2.

- Price paid rises from 1.00 to 1.10.
- Quantity falls to 1.10^-2 = 0.826 of the old quantity.
- Sales fall to $82.64, so $17.36 is lost.
- Duty collected is 10% of 82.64 = $8.26.
- The lost-trade triangle is 1/2 x 0.10 x 17.36 = $0.87. It is the value of trades that no longer happen.

The tests check this case, one with half pass-through, and that the duty always equals what buyers overpay plus what
sellers give up.

**Three assumptions** drive the result: the elasticity, the pass-through, and the share of goods not exempt. The
first two use published estimates. The third is this project's own guess, so it has a wide range (50% to 100%). The
program draws the three together 4,000 times and shows the 5% to 95% range. It also moves one at a time to show which
matters most.

## 5. US stocks: an event study

Question: did an industry move differently from its usual link to the market when a tariff action was signed?

1. Fit industry return = a + b x market return on 120 trading days that end 10 days before the event.
2. Abnormal return = actual return minus a + b x market, added over the signing day and the next trading day.
3. Average over events and divide by its standard error. That is t.

Windows that overlap count once. A weekend signing moves to Monday. Documents that raised some duties and cut
others on one day are left out, with the reason.

On these dates nothing reliable shows up. With 24 averages, about one would pass t = 2 by luck. That is the
honest result, and the page says so.

The exposure table on each country page is separate. It spreads the scenario's dollars over industries (dearer
imports, rivals' lost sales, lost exports) and makes no claim about share prices.

## 6. The chatbot

There is no language model. Steps:

1. Refuse investment questions.
2. Find a country, a product group, a direction (their duty on us, or ours on them) and words like "proposed".
3. If those are found, look the figure up and print it with its source.
4. Otherwise search the stored passages with BM25. Rare words count more, repeats count less each time, and long
   passages are marked down.
5. If the best passage has under 55% of the question's weighted words, say the sources do not answer it.

It quotes sentences. It can miss a question whose words differ from the documents' words.

## 7. The news tab

Three free feeds are read separately with a short time limit. Each shows live, cached, stale or error. A failing feed
does not hide the others. Services without a free feed are listed as stubs.

## 8. Questions to expect

- *Why keep WITS and chapter 99 apart?* Different years and different scopes. Adding them would double count or mix dates.
- *Why does Brazil show two headings?* Two actions name all its goods. The stored text does not say whether they add up, so
  the program uses the larger and shows both.
- *Why is Taiwan's rate missing?* WITS files Taiwan's trade under "Other Asia, nes" and publishes no tariff average there.
- *What would you improve first?* The exemption lists, because coverage is an assumption without a source.
