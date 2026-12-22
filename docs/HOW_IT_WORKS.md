# How it works

Written so that a business student can explain every part.

## 1. The words

- **Tariff (duty):** a tax on an import, usually a percentage of its value (ad valorem).
- **MFN rate:** the rate a WTO member charges other members when no trade agreement applies.
- **Applied rate:** the lowest rate really on file for that partner. It is below MFN when an agreement or a
  preference applies. US rates on Canadian goods are an example.
- **Bound rate:** the highest rate a WTO member has promised ever to charge on a good, written in its schedule of
  commitments. Charging more breaks the promise, and partners can take it to the WTO. See section 16.
- **Simple average** counts every tariff line once. **Weighted average** counts lines by how much is traded.
  A very high tariff stops trade, so it almost disappears from the weighted average.
- **HTS code:** the number of a good in the US tariff schedule (the Harmonized Tariff Schedule). Chapters 1 to 97
  list every kind of good; the ordinary rate is printed there. The first 6 digits are the same in every country.
- **HTS chapter 99:** the part of the US tariff schedule that holds extra duties on top of the ordinary rate.
- **Section 232** is national security, **301** is unfair practices, **122** is balance of payments (150 days at
  most unless Congress extends it), **338** is discrimination against US commerce, and **IEEPA** is the
  emergency-powers law used in 2025.

## 2. Where each figure comes from

| Figure | Source | Catch |
|---|---|---|
| Rates by product group | World Bank WITS | One or more years old; no chapter 99 duties |
| Share of duty-free lines by product group | World Bank WITS, same tables | Counts lines, not trade |
| Bound rates and the share of lines bound | World Bank indicators computed with WITS from the WTO's databases | Three groups only; simple averages only |
| Bound rates by the 16 product groups, simple and trade-weighted | The bound rate of every tariff line of twelve WTO Schedules (WTO Consolidated Tariff Schedules), weighted by US exports by code (section 16) | 38 places so far (not the UK, whose Schedule has no rows in the CTS yet); lines bound per unit are counted, not averaged |
| Ordinary US rate of a good | USITC HTS, chapters 1 to 97 | 229 of 11,414 rates are written as sentences the program does not compute |
| Extra US duties | USITC HTS, headings 9903 | Ended duties stay printed |
| Goods kept out of the country-wide duties | USITC HTS, chapter 99 PDF, US notes 50 and 52 | Some lists hold only under a condition no code shows |
| US imports by 6-digit code | UN Comtrade, 2023, from nine partners so far (section 13) | 6 digits, while the lists name 8 |
| Covered share by partner and product group | Computed from the two rows above by a Spark job (section 15) | Only for partners whose trade by code is stored |
| Ordinary US rate on a partner's own goods, by product group | Computed from the ordinary rates and the trade by code by the same Spark job (section 17) | Rates per unit are not averaged, only counted |
| Is a duty still running? | Federal Register | Each status quotes a document word for word |
| GDP and goods exports | World Bank | Latest year differs by country |
| Industry returns | Ken French library | Only computed results are stored |
| US imports by partner, 2022 to 2025 | IMF trade statistics (IMTS) | Totals only, no product detail |
| Share of Canada's and Mexico's imports entered free under USMCA, by product group | US Census Bureau monthly import files, April to December 2025 (section 19) | Measured under the 2025 duty, applied to today's |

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

**Three assumptions** drive the result: the elasticity, the pass-through, and the share of goods the duty really
reaches (coverage). The first two use published estimates. Coverage comes from the schedule's exemption lists (part 8)
wherever US imports from the country are stored by code: today for Canada, Mexico, China, Germany, Vietnam, India,
Japan, Korea and Taiwan, through the covered shares of section 15. There, one more
assumption is left: how much of the trade on a list *with a condition* (civil aircraft, medicines, goods that qualify
under USMCA) meets it. The notes say what qualifies, not how much does, so it runs from none to all with half in the
middle. For other countries, and for product groups with no trade by code, coverage is still this project's own guess,
with a wide range (50% to 100%). The program draws the assumptions together 4,000 times and shows the 5% to 95% range.
It also moves one at a time to show which matters most.

**Covered share, by hand.** Take China's vegetables and three codes with trade typed for the example (the test does
the same): oranges (0805.10), $600, whose one 8-digit line is on the list of note 52(b); other vegetables (0709.99),
$300, of whose 6 lines 2 are listed; other citrus (0805.90), $100, on the list of note 52(c) but only for etrogs. Trade
is known by 6 digits and the lists name 8, so a 6-digit code's trade is split evenly over its 8-digit lines: listed
trade is 600 + 300 x 2/6 = $700. The etrogs entry is a condition, $100. The duty reaches at most 1 - 700/1,000 = 30%
of the group, and 20% if every etrog condition were met. With half met: 25%.

For Canada the lists that a code settles alone (crude oil, natural gas, potash, many ores and foods) leave 58.4% of its
trade under the duty (59.0% while the codes outside 13 chapters were split evenly over their subheadings). Everything else could be freed by USMCA, so that range runs down to zero, and the central sales
Canada loses fall from $56.90 billion with the old guess to $20.99 billion (`scripts/results.py`, section 4; with
its cars still charged the country-wide duty they were $64.27 and $26.37 billion).

Section 232 goods are a separate rule: they are kept out of the country-wide duties by headings that name other
headings, not codes, so the group Metals is left out of a scenario that starts from such a heading, unless the
metals list is added as a part of the scenario (section 18).

## 5. Where the lost trade goes

The model above looks at one seller. The diversion pages add the other sellers, in two ways.

- **Two-level CES:** buyers first decide how much of the product to buy, then from which country. The two elasticities
  say how easily they leave the product (1.53) and the country (2.53). A big seller's duty makes the whole product
  dearer, so it loses a bit less, and the others gain.
- **SMART:** the World Bank's shortcut. It adds lost demand in a straight line and a move between sellers that keeps the
  total fixed. It is good for small changes and breaks for large ones, where the line goes below zero.

For a small seller, CES and the single elasticity agree. A test checks that.

The other sellers can get a duty of their own, as when a duty is put on every country. Buyers then move only by the gap
between the two duties, so the others gain less, or lose too. With the same duty on everybody nobody gains: the whole
product is simply dearer.

**Every origin at once.** CES works with any number of sellers: each one's sales change by its own cost factor against the
cost of the whole product. One page applies every country's live US duty to its own goods at the same time. For the
origins with covered shares (section 15) the duty reaches each group's covered share, with half the trade on
lists that have a condition counted as meeting it, except for Canada and Mexico, whose trade under the USMCA
condition meets it in the share Census recorded as claimed (section 19); for the others it reaches the assumed share (75% unless you
change it). China, Japan and Mexico lose the most dollars; countries without a country-wide duty gain a little,
because their goods become cheaper than their rivals'. Taiwan, which has no WITS table, takes part through its
imports by code (section 15), at the ordinary rate of its own goods (section 17). Splitting a seller in two with the same duty changes nothing, and a test checks that. [Worked by hand](WORKED_EXAMPLE_DIVERSION.md).

### Several duties at once: the scenario page

The every-origin page charges each country its live duty; a country's page charges one rate on one country. A buyer
weighing several duties at once (steel from three origins, say) needs something in between. The scenario page has a
panel of rows. Each row names a country, a product group (or "All groups") and a duty, either as **extra points** on
top of the group's ordinary rate or as a **total rate** that includes the ordinary rate (20% in all on a group at
10.56% adds 9.44 points). A blank duty means the country's live US duty. A row for one group wins over the same
country's "All groups" row. Everything else is the same CES model as above: the countries named are sellers of their
own, and the rest of the world's sales in the group are pooled as one more seller with no extra duty, at the rate that
keeps the world's average.

The dashboard shows three numbers. **Duty collected** is the extra duty times the goods still bought after buyers move.
**US imports lost** is the net fall over all sellers. **Trade diverted** is what the sellers who gain pick up. The
gap between the second and third is trade that leaves the product altogether. A bar chart gives the change for each
seller and a table gives it for each seller and group, sortable by any column, with the sources and their dates
below.

**Worked by hand: 20 points on China's clothing and 10 on Vietnam's** (Textiles and Clothing, the committed data):

| | Imports before | Ordinary rate | Duty reaches | Extra rate d | Share of spending | Cost factor k |
|---|---|---|---|---|---|---|
| China | $28,744,402,860 | 10.56% | 99.9970514% | 0.1999941 | 0.255234 | 1.180892 |
| Vietnam | $15,456,529,410 | 13.01% | 99.9997627% | 0.0999998 | 0.140287 | 1.088488 |
| Everyone else | $70,366,986,610 | 6.96% | none | 0 | 0.604479 | 1 |

US imports of the group are $114,567,918,880 at 8.68% (WITS), so the others' rate is the one that keeps that average:
(0.0868 x 114.57 bn - 0.1056 x 28.74 bn - 0.1301 x 15.46 bn) / 70.37 bn = 6.96%. Each share of spending is a seller's
imports with duty, M x (1 + t), over the total; the cost factor is k = (1 + t + d) / (1 + t). The price of the whole
group rises by P = (0.255234 x 1.180892^-1.53 + 0.140287 x 1.088488^-1.53 + 0.604479)^(-1 / 1.53) = 1.051828, 5.2%.
Each seller's sales change by M x (k^-2.53 x P^(2.53 - 1.53) - 1):

- China: 28.74 bn x (0.656611 x 1.051828 - 1) = **-$8,892,314,982**
- Vietnam: 15.46 bn x (0.806931 x 1.051828 - 1) = **-$2,337,756,688**
- everyone else: 70.37 bn x (1.051828 - 1) = **+$3,646,954,472**

So US imports fall by $7,583,117,198, $3,646,954,472 of China's and Vietnam's loss moves to other sellers, and the
duty collected is 0.1999941 x (28.74 bn - 8.89 bn) + 0.0999998 x (15.46 bn - 2.34 bn) = **$5,282,174,663**.
`tests/test_scenario.py` works this out by hand and checks that the page, the JSON the page's script reads and the
Excel workbook's formulas give the same figures. One row on its own gives exactly the country's diversion page at the
same rate, because splitting the other sellers into one pool or many changes nothing; a test checks that for China,
Canada, Taiwan and Vietnam.

**What the page leaves out.** Every seller starts at its ordinary rate, as on the diversion pages: the duties on
product lists (section 232 steel, aluminum and cars, section 301) are not in the starting point. A total rate below
the ordinary rate adds nothing; it does not lower the duty.

**Using it.** The scenario is kept in the address, so a link shares it, and the page works without JavaScript: the
form has a blank row and an "Add a row" button, each row a "Remove" link, and each table heading a sort link. With
JavaScript the dashboard is redrawn as the rows change, from `/api/scenario` (the same figures as JSON), with bars
that grow over 200 ms (none under reduced motion). A first visit shows a three-step guide (pick a country and group,
set a duty, read the impact) that outlines each part of the page in turn; closing it is remembered in the browser
(`localStorage`), and a button brings it back. A scenario takes at most 30 rows; an unknown country, a duty below 0,
above 300 or not a number, or a row repeated gets a message saying which row, not an error page. The Excel export
has the rows as inputs (yellow cells) and one formula row per seller and group on its Impact sheet, so changing a duty
in Excel works the impact out again.

## 6. Can a tariff pay for itself? The optimal tariff

The model of part 4 takes the share of the duty that reaches buyers (pass-through) as given. If foreign sellers cut their
price when buyers turn away, they pay the rest: the importing country gets duty from foreigners, a **terms-of-trade gain**.
Against it stands the **deadweight loss** of trades that no longer happen. The gain wins for small tariffs, the loss for
large ones. The best tariff for the importer alone is **1 / the foreign supply elasticity**.

By hand, with both elasticities 1 and a 21% tariff on $1 of imports: sellers' price falls to 1/1.1 = 0.909, buyers' price
rises to 1.1, and 0.909 of the goods are still bought. Sellers give up (1 - 0.909) x 0.909 = $0.0826. Buyers lose
ln 1.1 = $0.0953, of which 0.1 x 0.909 = $0.0909 is paying more on goods still bought; the rest, $0.0044, is deadweight.
The country gains 0.0826 - 0.0044 = $0.0782. The optimal tariff here is 1 / 1 = 100%.

The page reads the supply elasticity from pass-through: pass-through = supply / (demand + supply). The US evidence (95% or
more) gives an elasticity near 48 and an optimal tariff near 2%. At full pass-through any tariff makes the country worse
off. The foreign country always loses more than the importer gains.

**If the partner answers.** The partner can do the same with the goods it buys from you. Its best tariff depends only on
how your sellers react, not on your tariff, so each country gains by setting its own, whatever the other does. When both
do, each pays for the other's gain, and with equal markets both end worse off than with no tariffs: a prisoner's dilemma.
With the project's assumptions the partner's best tariff (32%) is far above the US one (2%), because foreign buyers'
pass-through is lower (75%), so in that table the US ends worse off.

**If they meet again every year.** A one-off prisoner's dilemma ends in the trade war; a repeated one need not. Each
country can keep free trade by threat: "if you set your tariff, I set mine for ever". Cheating then gains T once and the
war W every year after (W below zero when the war hurts). A dollar next year is worth d today (d = 1 / (1 + r) at a
yearly rate r), so cheating is worth T + W x (d + d² + ...) = T + W x d / (1 - d). Free trade holds when that is not
above zero: d at least T / (T - W). With equal sides (both elasticities 2 and 4, a 25% optimal tariff) T is the
national gain 0.0341 and W is 0.0341 - 0.0621 = -0.0280 per dollar of imports, so d must be at least 0.0341 / 0.0621
= 0.549: free trade holds for anyone who discounts the future at less than 1 / 0.549 - 1 = 82% a year. With the
project's assumptions it cannot be held: the US threat of 2% costs the partner less than its own 32% tariff gains
it, so the war is no punishment. This is the reasoning behind trade agreements that allow retaliation (Bagwell and
Staiger).

**The trigger strategy, and a harsher or milder threat.** The rule each country follows is a *trigger strategy*: "I
keep free trade for as long as you do; the first time you set a tariff, I set mine, and keep it for ever." The tariff
I answer with is the punishment. It need not be my optimal tariff: real retaliation, such as the 2018 to 2019 rounds,
came in round rates on lists of goods. Call F what my punishment costs your exporters each year. If you cheat you gain
T once (your optimal tariff on my goods) and T - F every year after (you keep your tariff, and I keep mine), so you
keep free trade when d is at least T / F. A harsher punishment makes F larger and the patience needed smaller; with
no punishment F is 0 and nothing holds free trade.

By hand, with straight-line demand and supply (both slopes giving elasticity 1 at the starting point, $1 of trade each
way): a duty t lowers the sellers' price by t / 2 and raises the buyers' by t / 2, and trade stops at t = 200%. The
best duty for the importer is 2/3 (67%): it gains T = 1/6, and the exporter loses 5/18. So free trade needs d of at
least (1/6) / (5/18) = 0.6. Punish with twice that duty, 4/3, and the exporter loses 4/9, so d needs to be only
(1/6) / (4/9) = 0.375. At 200%, where trade stops, the exporter loses all of 1/2, and d = 1/3; a harsher punishment
than that changes nothing, because there is no trade left to hurt.

But would I carry out a punishment harsher than my optimal tariff? Every point above it costs me too: at 4/3 my own
gain from the duty is 0 instead of 1/6, and at 200% it is -1/2. So, once you have cheated, punishing that hard is not
my best answer, and a threat I would not carry out is not believable (game theorists say it is not *subgame perfect*).
At my optimal tariff the threat is believable, because it is what I would do anyway; below it, I would gladly go at
least that far. The page draws the patience both countries need against the size of the punishment, as a share of
each one's optimal tariff, with the part above 100% shaded as not credible.

**Two shapes of curve.** A switch above the slider picks how buyers and sellers react. With *constant elasticity*
(the default) every 1% rise in price cuts the quantity by the same share however high the price goes, so trade never
quite stops: there is no prohibitive tariff, the slider runs to 300% of the optimal tariff and a punishment is capped
at 1000%. With *straight lines* demand and supply are the textbook's straight lines through the same starting point
with the same elasticities there: each extra cent of duty takes away the same amount of trade, until none is left at
the prohibitive tariff. The slider then ends where the harsher of the two punishments reaches it, and the chart marks
the optimal tariff (100%) and the prohibitive one with dashed lines. With every elasticity 1, as above, the optimal
duty is 2/3 and the prohibitive one 2, so the slider ends at 2 / (2/3) = 300%. Choose straight lines, set the
elasticities to 1 (the partner's 1 comes from a pass-through of 50%: 0.5 x 1 / 0.5) and move the slider to 200%: the
page shows d = 0.375 for both, as worked out by hand. From 300% on the patience stays at 1/3, and the page says why: a
harsher punishment cannot stop trade that has already stopped, so it costs the cheater nothing more, costs the
punisher nothing more to carry out, and the patience it asks for stays where it is. The punishment does not grow for
ever, as it seems to with constant elasticities; it ends at autarky, no trade between the two.

The straight-line formulas are short enough for a spreadsheet, so the page's Excel export of this table works each row
out with live formulas over named inputs (both sides' demand and supply elasticities, imports, exports and the
punishment): for a duty t the sellers' price falls by eta t / (eta + eps), the quantity left is 1 - eps times that
fall, and the exporters lose fall x (1 + quantity) / 2; d is the cheater's gain T over that loss. Change an elasticity
and the table is worked out again. With constant elasticities the formulas need powers, so that workbook holds the
page's figures as values.

It stays a model of one partner and one product in partial equilibrium; with more partners each country's best tariff
would depend on the others', which needs a general-equilibrium model.

## 7. What an average hides

Two countries can both average 5%: one charges 5% on everything, the other 0% on most goods and 50% on a few. The loss
from a tariff grows with its square, so the second costs more. The **restrictiveness index** is the single rate with the
same cost: take each group's rate squared, average by imports, take the square root. It can never be below the average.

**Escalation** is a tariff that rises with processing. It protects the finishing step more than it seems. With cloth at
20%, yarn at 5% and yarn making up 60% of the cloth's value, the weaver's own 40% is protected by
(20 - 0.6 x 5) / 0.4 = 42.5%. That is the **effective rate of protection**.

## 8. What one shipment owes

1. **Customs value.** Start from the price. Add what the buyer gave besides the price, such as moulds, royalties or
   packing. In the US, take out freight and insurance (FOB basis). Most other countries leave them in (CIF basis).
   The sale terms only say what the price already includes, so the same goods get the same value under all of them.
   When a middleman bought the goods from the factory and resold them, the US accepts the factory's price (the
   **first sale**) if that sale was at arm's length and the goods were already meant for the US. The middleman's
   margin then pays no duty. The worksheet says how much that saves; the European Union no longer allows it.
2. **Ordinary duty.** A percentage, an amount per unit, or both. An amount per unit weighs more on cheap goods.
   Give the HTS code and the rate is looked up (see below), or type the rate; a typed rate wins, and the worksheet
   says which one it used.
3. **Chapter 99.** An additive heading adds its points. A total heading only tops the ordinary duty up. Goods on most
   section 232 lists skip the country-wide section 301 duties. Goods whose code is on an exemption list of US note 50
   or 52 skip the country-wide duty the list names (see below).
4. **Antidumping and countervailing deposits.** When the US finds goods sold below their home price (dumping) or
   helped by a foreign subsidy, it issues an order with a rate for each producer. The importer pays that rate as a cash
   deposit at entry; the final duty is set years later when the order is reviewed. Given an HTS code, the worksheet
   lists the orders on that origin whose scope names a matching code (see below), fills in the case number, and
   offers the rates of that case's producers and exporters from the latest review results; the user chooses who
   exported and made the goods, or types the rate. They belong to one origin, so the comparison of origins leaves
   them out for the others.
5. **Fees.** 0.3464% of value with a floor and a cap, and 0.125% for ocean cargo. Goods worth $2,500 or less may go on
   an informal entry, which pays a flat processing fee instead ($2.77 when filed electronically in fiscal 2027). For a
   small formal entry the worksheet says how much the informal one would save. A formal entry filed on paper adds a
   surcharge, and other agencies charge too; who charges what is set out below.
6. **Drawback.** Drawback is a refund of import duty. If the goods leave the US again unused, or are used to make
   goods that are exported, the importer can claim back 99% of the duty paid on the share exported (19 U.S.C. 1313).
   The idea is that duty is meant to fall on goods used in the US, not on goods only passing through or built into
   exports. Each section 232 proclamation says whether its own duty can be refunded: some allow all drawback, some
   only when the goods were used to make exports, some none. The worksheet quotes that sentence for each line.
   Antidumping and countervailing duties are never refunded.

   **Why a condition changes it.** Two proclamations go further: they allow drawback of their duty only on goods that
   meet conditions they list. On drones (document 2026-16979, paragraph (8)) the goods must not be of a type under any
   antidumping or countervailing order, from any country; they must be a product of a partner the paragraph names
   (the UK, the EU, Switzerland, Liechtenstein, Japan, Korea, Mexico, Canada); and at least 85% of their content must
   come from those partners. On metals (2026-06960, paragraph (13)) the goods must be in an HTS provision of Annex I-B
   or Annex III, must not be of a type under an order, must be a product of a Trade Agreement Partner (the UK, the EU,
   Japan, Korea, Mexico, Canada), and their aluminum, steel or copper must have been smelted, cast, melted or poured
   in such a country. (The app read only the first two until it stored the documents whole; see "Annexes" in section
   10.) A refund that ignored these would be overstated: it would promise money back that CBP will
   refuse. So each condition is quoted word for word from the stored document with its paragraph, and the duty under
   that heading comes back only when every condition is met. The app decides what it can see: whether an order's
   scope names the goods' HTS code (from any country, since "without regard to whether the article is from the
   country or countries listed in the order"), and whether the origin is a named partner. What it cannot see, such as
   the 85% content or the annexes, the user ticks on the form. A condition nobody has checked counts as not met.

   Worked by hand: drones of the UK (8806.22.00.00, free of ordinary duty), value $23,456, under 9903.08.23 at 10%
   ($2,345.60) and the UK's country-wide 9903.05.81 at 10% ($2,345.60); owed $4,772.45 with the $81.25 processing fee.
   60% are used to make exports. Each allowed line gives back 99% x 60% x 2,345.60 = $1,393.29. No stored order names
   8806.22 and the UK is a partner, so (8)(a) and (8)(b) are met. With 85% partner content ticked, (8)(c) is met too
   and both lines come back: $2,786.58, leaving $1,985.87. Without it, heading 9903.08.23's duty is refused and only
   the country-wide line comes back: $1,393.29, leaving $3,379.16. Aluminum profiles of Germany (7604.29.10.90) under
   9903.82.02 are refused even with (13)(a) ticked, because the orders on Chinese aluminum extrusions name 7604.29.
   Steel articles of China under 9903.82.02 are refused whatever is ticked: China is not a Trade Agreement Partner.

Every step is a line of the worksheet with its reason. A file of shipments gives the same lines for each row, and a bad
row is reported without stopping the others. [Worked by hand](WORKED_EXAMPLE_SHIPMENT.md). The sample file is synthetic.

**Keep this version** puts the current worksheet into the page's link. After a change, the page lists the inputs that
differ and every line that moved, so a broker can show a client what a different rate or product list does. Nothing is
stored on the server.

**Kept versions in a team's SharePoint library.** A link on one broker's laptop helps one broker; a team keeps its
files on a shared drive, and the question it asks every week is which of those files the latest proclamation has
changed. So a kept version can also be published to a SharePoint document library
(`scripts/sharepoint_library.py publish`). The library holds two files per kept version, its Excel workbook and its
PowerPoint brief, and on each file thirteen columns a broker can sort and filter: the entry date, the origin, the HTS
code, the total of duty and fees, the **schedule date** (the date of the stored tariff schedule the figures were
worked out on), the kept version's id, the kept inputs themselves, which of the two files it is, two columns
the program fills in later, **Changed since kept** and **What changed**, and the **exporter and producer** chosen
for the deposits (each once, antidumping first), so that a team can find every kept version of one supplier, and the
**drawback rule** on each chapter 99 heading with the conditions its proclamation sets (for drones, "9903.08.23:
manufacturing only (2026-16979 (8)) if (8)(a), (8)(b), (8)(c)"), and the **deposit rate** each AD/CVD deposit was
worked out on ("Antidumping A-588-815: company rate 24.27% for Onoda", or "all-others rate 70.23%" when the company
had no rate of its own stored). The inputs are there so that the program
can read the library back (`scripts/sharepoint_library.py changed`), work every kept version out again on today's
stored schedule, and mark it *Changed* when the total is different, or when the stored history records, since its
schedule date, a change to its own HTS line, to a chapter 99 heading on its worksheet or to any heading that names
its origin (the same test as the shipment page's "Changes in the stored schedule"), or when the drawback rule or
conditions stated today differ from the ones the file was made under, since a refund the client was promised may no
longer hold. The column turns red with a
warning sign, and hovering over it shows what changed. In the tests, the inputs of case A of the
[worked example](WORKED_EXAMPLE_SHIPMENT.md) filed with a total of $7,650.14 (case D's) are worked out today at
$8,624.18 and marked "Total 7650.14 when kept, 8624.18 on today's stored data (+974.04)"; the same inputs kept
before heading 9903.05.30 on China ends in a history written by hand for the test are marked "9903.05.30 new status". The two files are
not rewritten: they are what the client was shown on that date, and the flag says they are out of date.

The **Deposit rate** column answers a question the total alone does not: *why* did the deposit move? A version kept
when its company had no rate stored was worked out on the all-others rate. If the order now gives that company a rate
of its own, and it differs, the review rewrites that line of the column: "worked out on the all-others rate 70.23%
for Onoda; the order now gives Onoda its own rate, 24.27%, in notice 95-20929", with the sentence of the notice. On
$100,000 of cement that is $45,960.00 less deposit. A line is written only where the file does not already say so,
so a second review writes nothing; a file published before the column existed is left alone, since nothing says
which rate it used. The program
signs in as an app with a certificate, not as a person, and only when four settings are present; without them, the
versions stay in the page's link as before. It has never been run against a real SharePoint site.

The comparison of origins also shows the **break-even price**: what a seller elsewhere could charge for the same landed
cost. The program tries prices and halves the gap each time, because the fee's floor and cap rule out one formula.

### The worksheet in Excel

Brokers and finance teams check and change duty in a spreadsheet, and a CSV of numbers no longer shows how each was
reached. So both shipment pages also export an Excel workbook (.xlsx) in which every line is a formula, not a typed
number. Open it in Excel or LibreOffice:

1. **Inputs** are the cells filled light yellow with blue type, each with a name you can use in a formula: the sale
   (`Price_paid`, `Terms`, `Freight`, `Insurance`, the additions, `First_sale`), the rates (`Ad_valorem_rate`,
   `Specific_rate`, `Quantity`, each chapter 99 heading's points and whether it is counted, the case, company and
   typed rate of each deposit) and
   the fee rules (`MPF_rate`, `MPF_floor`, `MPF_cap`, the informal fees, `Manual_surcharge`, `HMF_rate`, the
   conveyance and which arrival fees the carrier passes on). Change one and every line below moves.
2. **The lines** follow the steps above: the customs value is the price less the freight and insurance a CFR or CIF
   price holds, plus the additions, rounded to whole dollars; the ordinary duty is rate x value + amount per unit x
   quantity; an additive heading is points x value / 100; a total heading is
   `MAX(0, points x value / 100 - ordinary duty)`, so a higher ordinary rate shrinks it; the processing fee is
   `ROUND(MIN(MAX(value x 0.3464%, minimum), maximum), 2)`, which is the floor and the cap written as a formula;
   each deposit rate is the typed rate if there is one, else the chosen company's, looked up on the Deposit rates
   sheet, and each deposit is value x rate; CBP's arrival fee is
   `ROUND(MIN(fee, MAX(yearly limit - (arrival number - 1) x fee, 0)), 2)` for a vessel, a barge or bulk carrier
   (with its own lower fee and limit), a private vessel or aircraft (whose limit is its one yearly fee), or a truck
   or railroad car prepaid for the year, and the fee alone otherwise. Each arrival fee line is 0 when its exemption
   flag (`AQI_exempt`, `CBP_exempt`) is 1; the rule's words sit beside the flag. Duty and fees owed, landed cost and the drawback on the share
   exported come last.
   At the bottom are the app's own figures when the file was made, to check against.
3. **Deposit rates** lists the rates of the shipment's cases, one row per company and one for All others, with the
   notice that set each. The company cell on the Worksheet is a dropdown of that case's rows, and the deposit rate is
   `INDEX('Deposit rates'!G:G, MATCH(case & "|" & company, 'Deposit rates'!A:A, 0))`: choose another company and the
   deposit line moves.
4. **Fees** lists every APHIS and CBP fee on a carrier or a passenger for fiscal 2027, each a named input
   (`AQI_vessel_fee`, `AQI_aircraft_fee`, `CBP_vessel_fee`, `CBP_vessel_limit`, `CBP_barge_fee`, `CBP_barge_limit`,
   `CBP_private_fee`, `CBP_truck_limit` and so on) with what it is charged per, who pays it and the paragraph and
   table of the rule, then every exemption the app offers with the words of the rule that waives the fee. The
   Worksheet picks the row of the conveyance chosen, so typing next year's amount here moves the fee lines.
5. **Sources** lists the rule or document behind each line: 19 CFR 152.103 for value, the HTS line, each heading
   with the Federal Register document and the sentence that keeps it in force, the fee notice for fiscal 2027,
   7 CFR 354.3 for APHIS, 19 CFR 24.22 and CBP Dec. 26-14 for CBP's fees on carriers and 19 U.S.C. 1313 for drawback.

Try it: in the $50,000 China example (owed $7,985.70), type 5,000 as the price and the processing fee jumps to the
$34.58 minimum, because 0.3464% of 5,000 is only $17.32; type 1,000,000 and it stops at the $670.86 maximum.

Two things stay inputs because a formula cannot decide them: which chapter 99 headings apply to the goods (the app
decides from the origin, the code and the exemption lists; a 0 in "counted" shows one that an exception, a list or
the largest-heading rule took off), and whether each line's drawback rule allows a refund, unused or manufacturing.
Each drawback condition a proclamation sets is a named 1/0 input too (`Drawback_2026_16979_8c` for the 85% content of
drones, and so on), filled in from the page; the heading's drawback line multiplies its allowance by them, and the
Sources sheet quotes each condition's sentence with its document and paragraph. Type 0 or 1 and the refund moves.
If you change the HTS code or the origin, assess the shipment again on the page instead.

The batch workbook has one row per shipment with the same formulas, a totals row of `SUM`s that gives the same
amount as the page, a Chapter 99 sheet with one row per heading on each shipment, and a sheet of the rows that could
not be read with the reason. Amounts are rounded to the cent with half a cent going up, in the app as in Excel, so
the two agree to the cent. The tests work the formulas out with a small evaluator written for the purpose, since
Excel is not available where they run; the workbook was not opened in Excel itself.

### The brief in PowerPoint

A broker who explains a landed cost to an importer usually does it in a meeting, with slides, and the importer will
not open a worksheet. Retyping the figures into slides takes time, invites typing errors and drops the sources. So
both shipment pages also export a short PowerPoint deck (.pptx). It is built from the same computed shipment as the
page and the workbook, so it cannot show a different figure. For one shipment it has:

1. **A title slide**: the origin, the HTS code if one was given, the price and its terms, the quantity, the
   transport and entry type; the entered value, the duty and fees owed and the landed cost; and the editions and
   retrieval dates of the schedule the figures use (the HTS revision for ordinary rates, the chapter 99 headings,
   and the fee year).
2. **The duty stack**: a bar chart with one bar per line (ordinary duty, each chapter 99 heading, each antidumping
   or countervailing deposit, each fee) and, beside it, a table of the same amounts with the entered value, the
   total owed, the cost of the goods before the border and the landed cost. The chart is a real PowerPoint chart with
   its numbers stored in it, not a picture: the broker can recolour it, relabel it or type a different figure.
   For case A of the [worked example](WORKED_EXAMPLE_SHIPMENT.md) the bars are 2,538.00, 5,865.00, 162.53 and
   58.65, which add up to the 8,624.18 owed.
3. **The rule and document behind each line**, with links: 19 CFR 152.103 for the value, the HTS line, each chapter
   99 heading with the Federal Register document and the sentence that keeps it in force, the notices the deposit
   rates were read from, each order's scope notice, the fee notice and the fee regulations. A long list continues
   on the next slide.
4. **Orders and deposits**: the antidumping and countervailing orders whose scope names the code, the deposit rate
   chosen under each and why (the company's own rate and the notice that set it, the all-others rate, or a rate
   typed in), and how many open cases on the origin could not be read.
5. **Drawback**, when the page has a share exported: each duty line's paid and refunded amounts with the reason, and a
   table of each condition a proclamation sets on drawback of its duty, met or not and why. The speaker notes quote
   each condition word for word with its document and paragraph. For the UK drones above, 60% used to make exports,
   heading 9903.08.23 reads $1,393.29 refunded with (8)(c) ticked and $0.00 without.

The speaker notes say what the figures assume: US transaction value without freight and insurance, statuses as of
the retrieval date, deposits that are estimates until Commerce reviews the entries, agreement rates not applied,
and how each line was worked out, with the page's own notes (a first sale's saving, for example). When the
shipment bears an arrival fee, the chart has a bar for APHIS's and one for CBP's (named for a barge's or a private
craft's own fee), and the notes say who normally pays each (the vessel's master, the barge's operator, the airline,
the railroad, a private boat's owner) and that it reaches the importer only through the freight invoice. An exempt
arrival's bar is zero, and the notes say so with the rule's words.

The brief of a file of shipments sums each line over the shipments for its chart, lists each source once (a
document that keeps eight headings running is one row naming all eight), and has slides for the orders found on
each shipment, the deposit chosen on each, and the rows that could not be read, with the reason.

If the input cannot be assessed (an empty form, a price that is not a number, an empty or unreadable file), no deck
is made: the page comes back with the message saying what to fix.

The tests open each deck with python-pptx and check every bar and table amount against the worked example to the
cent, and that every link on the shipment page is on the sources slides. The decks were not opened in PowerPoint
itself, which is not available where the tests run.

### Who charges each fee

The duty is not the only money owed at the border, and not everything is owed by the same party or per shipment.

| Charge | Who sets it | Who pays it | Charged per | Fiscal 2027 amount | Rule |
|---|---|---|---|---|---|
| Merchandise processing fee | CBP (Customs and Border Protection), under a 1985 law that pays for processing entries | the importer | entry | 0.3464% of value, at least $34.58 and at most $670.86 | 19 CFR 24.23(b)(1)(i) |
| Surcharge for manual entry | CBP | the importer, when a formal entry is not filed electronically | entry | $4.15 | 19 CFR 24.23(b)(1)(ii) |
| Harbor maintenance fee | CBP collects it for the upkeep of US ports | the importer, on ocean cargo | entry | 0.125% of value | 19 CFR 24.24 |
| Agricultural quarantine inspection (AQI) fee | APHIS, the Department of Agriculture's animal and plant health service; CBP officers inspect and collect it | the carrier: the vessel's master or agent, the airline, the truck's owner or driver, the railroad | arrival of the vessel, aircraft, truck or railroad car | $3,059.61 a vessel ($862.54 on a Great Lakes or Cascadia trip), $320.61 an aircraft, $14.50 a truck, $7.97 a railroad car; $870.60 a year for a truck with a transponder, $382.56 a year for a prepaid car | 7 CFR 354.3(b) to (e) |
| AQI fee on passengers | APHIS | the passenger, through the ticket; the airline or cruise line sends it on | international air or cruise passenger | $3.98 by air, $1.34 by sea | 7 CFR 354.3(f) |
| CBP user fee on carriers | CBP, under the same 1985 law as the processing fee | the carrier: the vessel's master or purser, the barge's operator, the truck's driver or owner, the railroad that brings the car in | arrival of the vessel, barge, truck or loaded railroad car (none on a commercial aircraft) | $604.47 a vessel, at most $8,237.06 a calendar year; $152.15 a barge or bulk carrier from Canada or Mexico, at most $2,074.83 a year; $7.60 a truck, $11.41 a railroad car, or $138.32 a year for either, prepaid | 19 CFR 24.22(b) to (d), CBP Dec. 26-14 |
| CBP user fee on private craft | CBP | the owner or person in charge of a private boat or plane | first arrival of the calendar year; it covers the rest of the year (a decal) | $38.04 | 19 CFR 24.22(e), CBP Dec. 26-14 |
| Prior notice of food | FDA, the Food and Drug Administration | no fee; the importer or broker must file it | shipment of food | none | 21 CFR 1.279 |

**The surcharge and the cap.** The rule caps the ad valorem processing fee, then adds the surcharge "in addition to
any ad valorem fee" under the cap. So the surcharge is never swallowed by the cap: a $1,000,000 entry filed on paper
pays $670.86 + $4.15 = $675.01, more than the maximum. Brokers file almost everything electronically, so the surcharge
is rare; it is a reason not to file on paper.

**Why the AQI fee is per arrival.** Plant pests and animal diseases travel in wood pallets, soil on containers, food
waste and the cargo itself, so APHIS inspects the conveyance, not one entry, and charges every commercial vessel,
truck and railroad car whatever it carries, even empty. The carrier pays and usually passes the cost on in freight.
That is why the worksheet leaves it off unless you say this entry bears it (the "APHIS arrival fee" choice): a
vessel's $3,059.61 is shared by hundreds of shipments. When you do charge it, a file of shipments can name the
`arrival`, and the rows on the same arrival pay the fee once, on the first row; the others show it as already charged.
A row without an arrival is its own arrival.

**The transponder as a yearly cap.** A truck that crosses often can prepay the year with a transponder ($870.60 in
fiscal 2027, 60 times the per-crossing fee before rounding). The worksheet spreads it the way a cap works: each
crossing of the calendar year is charged $14.50 until the year's charges reach $870.60. The 60th crossing still pays
$14.50 (870.60 - 59 x 14.50 = 15.10 left), the 61st pays the last $0.60, and later crossings pay nothing. A prepaid
railroad car works the same way: $382.56 is 48 times $7.97, so its 49th arrival is free. A vessel cannot prepay; it
pays on every arrival.

**FDA prior notice has no fee but can stop the goods.** Food for people or animals must be announced to FDA before it
arrives, at least 8 hours before by sea, 4 by air or rail and 2 by road. Food without a confirmed notice is held at the
port. The worksheet shows it as a step with $0, so the broker sees the task; whether the goods are food is yours to
say.

**Who pays an arrival fee, and why a file shares it.** APHIS's inspection fee and CBP's user fee are owed by the
carrier for bringing the vessel, aircraft, truck or railroad car into the country, not by an importer for an entry.
A vessel's arrival may carry hundreds of entries for different importers; the fee does not grow with them. Whether an
importer pays any of it depends on the freight contract: carriers often pass the fees on as a line of the freight
invoice ("AQI", "COBRA" or "user fee"), and a broker is asked to check that line. So the worksheet asks two things:
which conveyance (or "carrier" to leave the fees off), and which fees the carrier passes on, APHIS's, CBP's or both.
CBP has no fee on an aircraft's arrival (its fees on air travel ride on passenger tickets), so an aircraft can pass on
APHIS's fee only. When several rows of a file name the same `arrival`, the first row bears each fee and the others
show it as already charged. Charging it on every row would count one arrival's fee three times.

**The Great Lakes and Cascadia fee.** A vessel that sails only between the US and Canada within the Great Lakes (with
the St. Lawrence) or Cascadia (British Columbia and the nearby US ports), and carries no cargo from a third country,
no plants or animals and no wood packaging, pays APHIS $862.54 instead of $3,059.61 (354.3(b)(3)): the risk of
pests from a short trip between two neighbours is lower. Whether a vessel qualifies is yours to say. To CBP it is
still a commercial vessel.

**CBP's yearly limit.** CBP stops charging a vessel once its fees of the calendar year reach $8,237.06, prepaid or
not (24.22(b)(1)(ii)). At $604.47 an arrival, 13 arrivals pay $7,858.11, the 14th pays the $378.95 left, and later
arrivals pay nothing; the worksheet asks which arrival of the year this is. A truck or a railroad car pays $7.60 or
$11.41 on every arrival unless the owner prepays $138.32 for the year (a transponder for the truck); prepaid, the
worksheet spreads it like the APHIS transponder: a truck's 19th crossing pays the last $1.52, a car's 13th arrival
the last $1.40. In the workbook this is one formula, `ROUND(MIN(fee, MAX(limit - (arrival - 1) x fee, 0)), 2)`.

**A worked example.** Three entries of goods of China arrive on one aircraft, flight AF-62, and the airline passes
on APHIS's fee:

| Row | Value | Ordinary duty | Heading 9903.05.31 (12.5%) | Processing fee (0.3464%) | APHIS aircraft fee | Owed |
|---|---|---|---|---|---|---|
| A | $50,000 | 3% = $1,500.00 | $6,250.00 | $173.20 | $320.61 | $8,243.81 |
| B | $20,000 | Free | $2,500.00 | $69.28 | charged on row A | $2,569.28 |
| C | $30,000 | Free | $3,750.00 | $103.92 | charged on row A | $3,853.92 |
| File | | | | | $320.61 | $14,667.01 |

There is no harbor fee: the goods came by air. Had each row been treated as its own arrival, the file would show
$961.83 of inspection fees for one landing. The test `test_three_lines_on_one_aircraft_pay_its_fee_once_to_the_cent`
checks these figures, and the workbook's formulas give the same total.

**Passenger fees.** APHIS charges each international passenger $3.98 by air and $1.34 by sea, collected with the
ticket. They are on the Fees sheet so that the whole table of fiscal 2027 is in one place, but no cargo entry bears
them.

**What an arrival fee is, in plain words.** An arrival fee is a charge for bringing a means of transport (a ship, a
barge, a plane, a truck, a railroad car) into the country, not for the goods on it. Two agencies charge one: APHIS,
to pay for looking for pests and diseases, and CBP, to pay for processing the arrival. The fee is owed by whoever
runs the conveyance, the ship's master, the airline, the railroad, the trucker, or the owner of a private boat or
plane. An importer pays it only when the carrier passes it on in the freight bill, which is why the worksheet charges
it only when you choose the conveyance. Each amount for fiscal 2027 is read by the program from Table 1 of CBP Dec.
26-14, stored as the Federal Register printed it (`data/fees/cbp_dec_26-14.txt`), and a test checks every row to the
cent.

**Barges and bulk carriers from Canada or Mexico.** A barge (a vessel without its own engine) or a bulk carrier
(goods poured loose into the hold, such as grain, ore or salt) arriving from Canada or Mexico, empty or with cargo
loaded there only, pays CBP $152.15 an arrival instead of a ship's $604.47, up to $2,074.83 a calendar year instead of
$8,237.06 (19 CFR 24.22(b)(2)). The law gives these short, frequent, low-value trips across the Great Lakes, the St.
Lawrence or the Mexican border their own lower fee. To APHIS a barge is just a commercial vessel, so it pays a
vessel's $3,059.61, or $862.54 if it sails only within the Great Lakes or Cascadia: choose `barge` or `lakes barge`.

A worked example: one barge brings goods from Canada across the Great Lakes for the 13th, 14th and 15th time this
calendar year, and its operator passes CBP's fee on. Before the 13th arrival it has paid 12 x $152.15 = $1,825.80.

| Arrival of the year | Paid before it | Left under $2,074.83 | CBP charges |
|---|---|---|---|
| 13th | $1,825.80 | $249.03 | $152.15, a whole fee |
| 14th | $1,977.95 | $96.88 | $96.88, the rest of the limit |
| 15th | $2,074.83 | $0.00 | nothing |

If the 14th arrival carries two entries and both rows name the same `arrival` in a file, the $96.88 is charged on the
first row only. The tests `test_three_barge_arrivals_reach_the_yearly_limit_on_the_right_row` (worksheet and file),
`test_the_batch_workbook_stops_the_barge_at_its_limit_on_the_same_row_as_the_app` (the workbook's formulas, worked
out by `tests/formula_evaluator.py`) and `test_the_file_brief_of_three_barge_arrivals_charts_the_limit` (the brief's
bar, $249.03) check these figures. The rule counts a barge's fees as a ship's and a barge's together toward the
limit; the worksheet counts arrivals of one kind only, so a vessel that arrives sometimes as a barge and sometimes as
a ship needs its arrival number typed by hand.

**Private boats and planes.** A private vessel or aircraft (a yacht, a private jet) pays CBP $38.04 once a calendar
year, on its first arrival or ahead of it, and receives a decal that covers every later arrival that year (19 CFR
24.22(e)). The worksheet charges $38.04 on arrival 1 and nothing after. APHIS charges private craft nothing, so only
the CBP fee can be chosen.

**When an arrival owes nothing.** Each rule lists arrivals that are exempt. Choose one under "Arrival exempt because"
and the fee line stays on the worksheet at $0.00 with the rule's own words, so a client sees why it is zero rather
than wondering whether it was forgotten:

| Exemption | APHIS fee | CBP fee | Why, in short |
|---|---|---|---|
| Ferry (passengers, or vehicles and railroad cars, within 300 miles) | waived: a ferry is not a commercial vessel (7 CFR 354.3(a)) | waived (19 CFR 24.22(b)(4)(iv)) | the trucks and railroad cars it carries pay their own fees |
| Passenger aircraft of 64 seats or fewer, no fresh produce, plants or meat aboard, snacks only | waived (354.3(e)(2)(iv)) | no CBP fee on aircraft anyway | small planes with little food carry little pest risk |
| Empty railroad car | still owed: APHIS charges each car "(loaded or empty)" (354.3(d)(1)) | not owed: CBP charges "loaded or partially loaded" cars only (24.22(d)(1)) | the two rules count cars differently |
| Railroad car carrying only used containers, racks or dunnage | owed | waived (24.22(d)(6)(ii)) | returning packing is not trade |
| Truck or railroad car carried in on a ship (not a ferry) | owed | waived (24.22(c)(1), (d)(6)(iii)) | the ship pays its own fee |
| Tugboat; government vessel or aircraft | waived (354.3(b)(2)(ii) and (iii), (e)(2)(ii)) | waived for vessels (24.22(b)(4)(ii) and (iii)) | not a commercial arrival |
| Vessel in distress or in for fuel or stores; back from Canada only for fuel | waived (354.3(b)(2)(iv), (vi)) | owed | APHIS's exemption only |
| Foreign passenger vessel making three trips a week to the high seas and back | owed | waived (24.22(b)(4)(i)) | CBP's exemption only |
| Aircraft in an emergency landing, or from the US Virgin Islands to Puerto Rico | waived (354.3(e)(2)(iii), (v)) | no CBP fee on aircraft | |
| Private pleasure vessel under a cruising license, or carried in on a ship | | waived (24.22(e)(3)(ii), (iii)) | |

Two exemptions are refused with the rule's words, because an entry of goods breaks their condition: a private boat
under 30 feet is exempt only "so long as they are not carrying any goods required to be declared to CBP"
(24.22(e)(3)(i)), and a railroad car on a train that starts and ends in Canada only if no cargo is unloaded in the
United States (24.22(d)(6)(i)). An exemption that does not fit the conveyance, or that waives only a fee the entry
does not charge, is refused too. In the workbook, each arrival has a 1/0 flag for APHIS's fee and one for CBP's;
setting a flag to 0 brings the fee back, for a broker who finds the boat was no ferry after all. Every quotation is
checked by a test against the stored texts of 19 CFR 24.22 and 7 CFR 354.3 in `data/fees/`. Whether an arrival
qualifies is for the user to say; the program does not check a ferry's route or an aircraft's seats.

The user gives the HTS code or types the ordinary rate, and picks the product lists. The program does not classify
goods: choosing the right code is the importer's job, and the most common source of a wrong duty.

### Looking up the ordinary rate by HTS code

**Why the rate sits on the 8-digit line.** An HTS code has up to 10 digits. The first 6 are shared by every country
(the Harmonized System). Digits 7 and 8 are the US subheading, and that is the level Congress sets the duty at: the
rate is printed there. Digits 9 and 10 are statistical suffixes, added so the government can count trade in more
detail (organic or not, men's or boys'), and they never change the duty. So the schedule prints 1.9¢/kg once on
0805.10.00 (oranges), and the lines below it, such as 0805.10.00.20 (temple oranges), print no rate. The program looks
for the code as typed; when that 10-digit line has no rate, it takes the rate of its 8-digit parent and says so on the
worksheet. Some lines are complete at 10 digits with nothing above them, such as 0101.30.00.00 (asses, 6.8%).

**The three rate columns.**
- **General** (column 1): the normal rate for countries with normal trade relations, which is almost all of them.
  This is the rate the worksheet uses.
- **Special**: lower rates for goods that qualify under a trade agreement or a preference program. Each is written
  as a rate followed by letters in brackets: "Free (A+, AU, KR, S)" means free under GSP for the least-developed
  beneficiaries (A+), the Australia agreement (AU), the Korea agreement (KR) and USMCA (S). "See 9823.10.01 (S+)"
  sends the reader to chapter 98, where USMCA quotas for that good are set. A special rate is not automatic: the
  importer must claim it and show that the goods meet the agreement's rules of origin. So the worksheet lists the
  special rates of the origin's agreements and does not apply them; to use one, type it as the rate.
- **Column 2**: a much higher rate for countries without normal trade relations: Cuba and North Korea, and Russia and
  Belarus since April 2022. For those origins the worksheet uses column 2 (asses: 15% instead of 6.8%).

**How it is stored.** The 26,246 lines are loaded at start into a small SQL database (SQLite, in memory). Two tables
hold them: `tariff_line` (one row per code, with its description joined to the headings above it, its unit of
quantity and the three rate columns as printed) and `special_program` (one row per code and program letter, with its
rate). The questions asked of it are plain SQL files in `tariffatlas/sql/`: the line with this exact code, the
8-digit parent of a 10-digit code, the lines that start with some digits (which the form shows under the worksheet),
and the special rates for an origin. The worksheet cites the line and the release, for example "2026 HTS Revision 24,
in effect from 2026-12-07".

### Antidumping and countervailing orders: which ones cover the goods

**Two kinds of order.** Both are extra duties on one product from one country, set by the Department of Commerce
(which measures the unfairness) after the International Trade Commission finds that US producers were hurt.
- **Antidumping (AD)**, case numbers starting "A-": the foreign producer sells in the US below its "normal value", its
  home-market price or its cost. The duty is the gap, the dumping margin, as a percentage of the US price.
- **Countervailing (CVD)**, case numbers starting "C-": a foreign government helps the producer with a subsidy (cheap
  loans, land, electricity, tax breaks). The duty offsets the subsidy, as a percentage of the price.
The same goods can be under both: diamond sawblades from China under AD order A-570-900, and many Chinese steel
products under an A- and a C- order at once. Each order sets a rate per producer and a rate for all others; China and
Vietnam, treated as non-market economies, get one country-wide AD rate for producers that do not prove their
independence from the state. That is why the worksheet asks for the rate: it depends on who made and who sold the
goods, not on the code. The importer pays it as a cash deposit; years later an administrative review sets the final
duty, and the difference is billed or refunded with interest.

**Where the list comes from.** The International Trade Administration (ITA, part of Commerce) publishes every case it
has run behind its AD/CVD search page: case number, country, product and status. Of its 1,664 cases, 1,214
are open (843 antidumping and 371 countervailing). That list has no HTS codes. The codes are in the scope of
each order: the paragraphs that describe the goods, printed again every time Commerce publishes the order or, every
five years, continues it after a "sunset" review. `python scripts/refresh.py adcvd` takes the list, finds for each open
case the newest such Federal Register notice, and keeps the case numbers in its header, its scope and its first
background paragraph (which says when the order was published), in `data/adcvd/`. 907 open cases get HTS numbers this
way, 14,051 in all; 291 of those orders are on China.

**Why the HTS codes do not settle it.** A scope ends with a sentence like this one, from the sawblades order: "The
tariff classification is provided for convenience and customs purposes; however, the written description of the scope
of this Order is dispositive." Two things follow. Goods can be covered under a code the scope does not list: the
sawblades order began with 8202.39, and in 2011, at the request of customs (CBP), Commerce added 6804.21 to the codes
customs checks for the order (its "case reference file"). And goods under a listed code can fall outside: a sawblade thinner
than 0.025 inches is excluded whatever its code. Only the words decide; when they are unclear, Commerce decides by a scope
ruling. So the page says "may be under" and links the notice, and an answer of "no order found" means only that no
stored scope names the code.

**How a code is matched.** By prefix, both ways. A listed number covers every line under it (8202.39 covers
8202.39.00.40), and a typed code of six digits or more also finds an order that lists a line under it, since part of
it may be covered. Only orders on the shipment's origin count: the same sawblades from Thailand are under no order
from that case. One code can meet several orders: new radial truck tires, 4011.20.1015 from China, are named by the
two tires orders and by the two steel wheels orders, whose scope covers a wheel imported with a tire mounted on it (the
wheel, not the tire) and so lists tire codes. Only the words of each scope say which apply. In SQL, `adcvd_order` holds one row per order and `adcvd_code` one row per listed number;
`orders_for_code.sql` joins them on the origin and the prefix.

**What is left out.** 307 open cases have no stored notice that prints HTS numbers in its scope. Most of them, in a
sample checked by hand, have no order at all: they are still being investigated, or ended without one, though the list
still calls them open. A few are orders whose scope names no number the reader finds. The worksheet names the origin's
gaps, so a broker knows what the lookup cannot see. Scope rulings, which settle single products, are not read.

### Deposit rates: why the rate follows the producer and the exporter

**The rate belongs to a company, not to the goods.** Commerce measures dumping from each company's own prices and
costs, and a subsidy from what each company received. So an order does not set one rate for "softwood lumber from
Canada"; it sets one for each company it examined, and one for all the others. The same board under the same HTS
code, 4407.11.00.42, pays a deposit of 17.00% if Canfor exported it, 4.71% if West Fraser did, and 6.04% if a mill
that was never examined did (antidumping order A-122-857, final results of the 2024 review, published 19 October
2026). Most deposit errors start here: a broker who knows the case but not who made and who sold the goods, or who
uses the factory's rate for goods sold by a trading company, deposits the wrong amount. CBP collects the difference,
with interest, when the entry is finally liquidated, and a wrong rate claimed on purpose can be
treated as evasion.

**Who counts: the exporter, then the producer.** The cash deposit section of every review notice repeats the order
in which CBP applies the rates (here from the 2024-2025 review of steel plate from Korea, 10 December 2026):
1. a company covered by this review pays the rate the review gave it;
2. a company not in this review but in an earlier one keeps the rate of "the most recently completed segment of this
   proceeding in which the producer or exporter participated";
3. if the exporter has no rate of its own but the producer does, the producer's rate applies;
4. everyone else pays the all-others rate, 7.10% for that order.
In China, Vietnam and the other economies Commerce treats as non-market, the rate belongs to an exporter and
producer pair, and everyone else pays the rate of the "country-wide entity", which is usually far higher. On MDI
from China (order A-570-200, June 2026), Shandong Mingko pays 87.25% on goods Wanhua Chemical made; if it sells goods
from another factory, they pay the China-wide 161.61%. That is why the worksheet asks for both names.

**Why the newest review wins, and what "newest" means.** Each year a company may ask for a review of its own sales,
and the result replaces its deposit rate from then on. A company that stops asking keeps its last rate, so one order
can hold rates from many years. Canfor's rate under A-122-857 was 7.28% in the order of January 2018 and 17.00% in
the final results of the 2024 review; the worksheet takes 17.00%. Newest is judged by the period a review covers,
not by the day a notice was printed: when a court orders an old review recalculated, the amended results are
published years later but do not replace the rate of a newer review. The query `deposit_rates_for_case.sql`
numbers each company's rows by the end of their period, then by publication date, and keeps the first.

**Why a company not examined gets a rate of its own, different from all others.** A review can cover hundreds of
companies: everyone who asked for one, and everyone the domestic industry named. Commerce cannot audit them all, so
it picks the largest exporters ("mandatory respondents"), works out their margins from their own sales, and gives
every other company under review one rate, usually the average of the examined companies' margins weighted by their
sales (zero, de minimis and adverse margins left out). The notice prints that rate in its table under a label such as
"Review-Specific Rate for Non-Examined Companies" and lists the companies in an appendix. Those companies were
covered by the review all the same, so rule 1 above applies to them: they pay that rate from the day the results are
published, not the all-others rate of the original investigation, which only a company never reviewed pays. The two
can be far apart. A small sawmill listed in the 2024 lumber reviews, such as Absolute Lumber Products (item 4 of the
antidumping appendix, item 5 of the countervailing one), pays 10.64% and 14.08%. Choosing "All others" for the
antidumping order instead would deposit 6.04%: on $100,000 of lumber, $6,040.00 instead of $10,640.00, $4,600.00 too
little on every such entry, which CBP collects with interest at liquidation. And a company the review examined in an
earlier year but not this one moves to the new rate: Canfor's countervailing rate was 12.12% from the 2023 review;
the 2024 review did not examine it, and its appendix lists "Canadian Forest Products, Ltd.; Canfor Corporation;
Canfor Wood Products Marketing, Ltd." (item 36), so Canfor now pays 14.08%.

**How the appendix is read.** The reader keeps every appendix whose heading says it lists companies not selected or
not examined one by one, or receiving a separate rate (not the list of topics, the scope, the companies found part
of the China-wide entity, or those whose review was rescinded), and splits it at its numbered items; a name wrapped
over two lines is joined. One item may give one company several names, separated by semicolons (affiliates collapsed
into one entity, or a company with its trade names): each name gets a row, so the company can be found by any of
them, and the item is counted once. In SQLite, `deposit_appendix_company` holds one row per name and notice, with the
item's number and the item as printed; `deposit_rates_for_case.sql` joins each name to the same notice's row for the
companies not selected and ranks it with the companies' own rows, newest first, so the newest segment that names a
company wins whether it named it in the table or in the appendix. 90 notices under 51 orders have such a list read:
3,803 items, 4,133 names. A notice that covers several countries is skipped, so that a name is never put under the
wrong order. Each of the three lists checked by hand was counted item by item against the notice: threaded rod from
India (2026-23272) 14 companies, rectangular pipe from Mexico (2026-18087) 5, softwood lumber from Canada,
countervailing (2026-23520) 215.

Lists are printed in three other ways, and each is read now. *Without numbers*, one company to a line, a long name
going on to the next line: a line joins the one above when the one above does not end like a company name ("Co.,",
"and"). *As exporter and producer pairs*, in two columns, which in China and Vietnam is how a separate rate is given:
it belongs to the pair, so an exporter selling goods made by a producer it is not listed with pays the country-wide
rate. The engines order on China (2021-09318) lists 15 pairs that pay 336.61% (342.88% less export subsidies); Chen
Hui exporting engines made by Kohler Motors pays 336.61%, the same exporter with a producer it is not listed with
pays the China-wide 535.48%. *Inside the text*, in a footnote: "(1) BFN Forgings Private Limited; (2) Echjay
Industries Pvt. Ltd.; and (3) Munish Forge Private Limited" (forged flanges from India, 2026-11374). Of the 32 notices
whose list could not be split, 6 are left, and none of them names a company anywhere in its text.

**Where the rates come from.** `python scripts/refresh.py rates` searches the Federal Register for each of the 907
orders the worksheet can find, and keeps the final results of its three newest reviews and the order notice: only
their rate tables, the sentence that gives the period, the cash deposit section, the paragraphs that state a rate in
words, the appendix of companies not examined, and the final determination an order with no rates points to. The
tables are printed as
fixed-width text, with names wrapped over several lines and dot leaders; the reader splits columns where the rows
start their text (the column heads are centred, so they cannot say), reads a cash deposit column instead of the
margin when an order nets export subsidies off it, and keeps each row under the country it is printed beneath when
one notice sets orders on several countries: a country line above the rows, a country before the first company
("Korea......  Hyundai HYSCO"), a country in the column head ("Exporter/Producer from Brazil"), or, failing these,
the last country named in the text above the table. A table whose head names a dumping margin is antidumping even
when its deposit column is "adjusted for subsidy offsets"; before that rule, the antidumping table of a notice that
set both orders was also read for the countervailing order, and 21 countervailing orders on China took the
China-wide antidumping rate as their rate for all others. In SQLite, `deposit_notice` has one row per case and
notice (segment, period, the all-others rate it states) and `deposit_rate` one row per company and notice. 851 orders
have company rates (6,993 company rows from 1,764 case notices); 865 have a rate for all others.

**One table for several countries.** An order notice often sets the orders on four or five countries at once, in one
table. The reader keeps each row under the country printed over it: a line naming the country between two rules
("Korea" over the rows of Booyoung and Daechang in the brass rod orders, 2024-13041), a section line ("Exporter/
Producer from India:"), or the country named just above the table ("South Africa" over the second table of the lemon
juice orders, after the table of Brazil). Booyoung Industry pays 7.45% under the Korean order, not the 9.18% margin
printed beside it, because the table's last column is the cash deposit "adjusted for subsidy offsets". 11 orders
that had no rate because their rows could not be tied to a country are read this way.

**Rates stated in words.** Some notices print no table at all: an old review of one company, or a review that finds
everyone part of the country-wide entity. They state the rate in a sentence of the cash deposit paragraph, and the
reader reads those sentences when a notice gives the order nothing in a table: "(1) The cash deposit rate for Onoda
will be 24.27" and "(4) the ``all others'' rate ... will be 70.23 percent" (cement from Japan, 1995); "Wah Yuen,
Tianjin Tonghe, and Ningbo Homey are part of the China-wide entity" with "the rate previously established for the
China-wide entity, 114.90 percent, is not changed" (pencils from China, 2023), which gives those three companies
114.90%. It skips sentences about assessment (what is owed for past entries, not the deposit from now on) and
preliminary results. 18 rates come from sentences, under 5 orders.

**Rates in another notice.** Some order notices print no rates and point elsewhere: "a cash deposit equal to the
rates noted below", followed by a picture of the table that the online text leaves out, or "in an amount based on the
net countervailable subsidy rates ... as noted in the Final Determination". The reader then looks among the case's
Federal Register documents for the final determination of the same kind (countervailing only for a C case),
published on or before the order, on the page the footnote cites when it cites one, fetches it and stores it with
the sentence that pointed to it. 10 orders are read this way, such as thermoformed molded fiber products from Vietnam
(order 2026-01604, final determination 2025-18890: Vietnam-wide entity 212.27%).

**Every rate quotes its line.** Each rate keeps the row or sentence it was read from and the heading it is printed
under, and the shipment page, the workbook's Deposit rates sheet (columns *Printed under* and *Printed as*) and the
brief show them, so a broker can find it in the notice. A test checks every one of the 7,020 rows: the quote is in
the notice, the rate is a figure of the quote, and the company's name is made of the quote's words.

**Choosing on the worksheet.** Under the case number there is a list of the case's companies with each rate and the
date of the notice that set it (a company from an appendix is marked "not examined, named in the appendix of the
review of" that date), and "Any other producer or exporter", the all-others rate. The workbook's Deposit rates sheet
has the same rows, its "Set by" column saying which come from an appendix, and the dropdown on the Worksheet offers
them all. A file of shipments can
give the same choice in the columns `antidumping_company` and `countervailing_company`, as `Exporter` or
`Exporter | Producer`. A name not in the list gets the all-others rate, and the worksheet says so: "No
company-specific rate is stored for ... so the all-others rate applies". A typed rate always wins.

**Worked by hand.** $100,000 of lumber, FOB, sold and made by West Fraser Mills. Antidumping A-122-857: 4.71% from the
2024 review, $4,710.00. Countervailing C-122-858: 15.31% from the amended final results of the 2024 review (19
November 2026), $15,310.00. Deposits: $20,020.00. Choose "All others" for the antidumping order instead and it
becomes 6.04%, $6,040.00. A test checks these figures in the app and in the workbook's formulas.

**Worked by hand, three more.** $100,000 of each, FOB. Cement from Japan sold by Onoda (rate in words): 24.27%,
$24,270.00. Brass rod from Korea sold by Booyoung (the Korea rows of a five-country table): 7.45%, $7,450.00. Engines
from China exported by Chen Hui and made by Kohler Motors (a pair of the order's list): 336.61%, $336,610.00. A test
checks each on the shipment page, in the workbook through its formulas, and in the brief, with the line of the
notice each quotes.

**What is left out.** 6 notices print a rate for the companies not examined but name none of them (aluminum sheet
from Turkey, raw honey): when a company's own rate is older than such a rate, the worksheet says that the later one
applies if the company is on that notice's list. A
company spelt differently in two notices ("Mangal Steel Enterprise Limited" and "Mangal Steel Enterprises Limited")
shows twice, each row with its date. Rates in dollars per kilogram (frozen fish fillets from
Vietnam, garlic from China) are shown but not counted, since the worksheet's deposit is a share of value. 18 orders
have no rate read (`data/adcvd/rate_gaps.csv`, each with its reason): 9 with no notice in the Federal Register's
online text; 6 whose only stored notices are Commerce's yearly lists of old orders it did not revoke, which print no
rates; 2 suspended by an agreement; and 1 whose order points to a final determination the Federal Register's search
for the case does not return (pressure pipe from China, E9-6103). The rates are deposits: the duty owed is set later, by the review of
the period the goods entered in.

### Countervailing deposits, and tables with no country over them

**How a countervailing deposit is set.** A countervailing duty offsets a subsidy a foreign government gave the
producer: a cheap loan, a tax break, an input sold below its price. Commerce adds up what each examined company
received and divides it by that company's sales, so the rate is the subsidy per dollar of goods (the "net
countervailable subsidy rate"). When the order is issued, CBP collects that share of the entered value as a cash
deposit at entry; the final duty is set later, when a review measures the subsidy of the year the goods entered, and
CBP refunds or collects the difference with interest. On biodiesel from Indonesia (order C-560-831, 4 January 2018),
PT Musim Mas received subsidies worth 64.73% of its sales, so $250,000 of its biodiesel, FOB, pays
64.73% x 250,000 = **$161,825.00** at entry.

**Why the all-others rate applies to an exporter the order does not name.** Commerce examines only the largest
exporters; the law (section 705(c)(5) of the Tariff Act) sets the rate for everyone else as the average of the
examined companies' rates, weighted by their sales, leaving out zero and tiny rates and those based on "facts
available" (a company that would not answer). An exporter that was not examined had no chance to show its own
subsidy, so it pays that average, the all-others rate, until it asks for a review of its own. The rate follows the
company, not the goods: fine denier polyester fiber from China pays 37.75% if Jiangyin Hailun made and sold it,
47.57% if Jiangyin Huahong did, and 42.66% if any other company did (order C-570-061, 16 March 2018). $48,600 of
fiber from an exporter the order does not name pays 42.66% x 48,600 = **$20,732.76**. 42.66% lies between the two
examined rates, as a weighted average of them must.

**The problem: a table with no country over it.** One notice often sets the orders on the same goods from two or
more countries. Usually each table, or each block of rows, carries its country. These two do not:

- *Biodiesel from Argentina and Indonesia* (2017-28480) prints one table headed "Exporters/Producers from Argentina"
  whose rows run on: LDC Argentina 72.28, Vicentin 71.45, All Others 71.87, then Wilmar Trading 34.45, PT Musim Mas
  64.73, All Others 38.95. Nothing says the last three are Indonesia's, except that a second "All Others" line starts
  again.
- *Polyester fiber from China and India* (2018-05371) prints two tables, both headed "Exporter/producer from
  China". The second lists Bombay Dyeing and Reliance Industries, two Indian companies: a misprint in the notice.

Before, the reader gave up on both (no countervailing deposit at all on the shipment page, so a broker understated
the cash due at entry), and worse, read the rows wrongly for their partners: Argentina's order took Wilmar and Musim
Mas as Argentine companies, and India's order took China's 42.66% as its all-others rate instead of its own 24.80%.

**The rule: the order of the head, checked against everything printed.** The head of a notice lists its case numbers
in a fixed order, "[C-357-821 and C-560-831]", and the title names the countries, "Argentina and ... Indonesia". The
reader cuts the tables into blocks, each ending at an all-others line, and when there is exactly one block per case,
gives the first block to the first case, the second to the second, and so on. It does this only when the tables
cannot be told apart otherwise (rows that run on, or two tables claiming the same country), and only when nothing
contradicts it:

1. *A case number printed beside a block* must be the case in that place. If "(C-533-876)", India's case, were
   printed over the first fiber table, which the head's order gives to China, the reader stops: neither order gets
   a row from that notice, and `rate_gaps.csv` says "case number C-533-876 is printed beside the first block of
   rows, the place of C-570-061 ...". A test makes exactly that notice and checks the reader stops.
2. *A country printed over a table* must be the country in that place, when no two tables print the same country
   (the fiber notice prints "China" twice, so its heads cannot be trusted; the biodiesel notice prints "Argentina"
   once, over the first block, which is Argentina's place).
3. *The title must name the countries in the head's order.* This one is measured, not assumed: of the 75 stored
   notices whose tables each carry a printed country, the tables follow the head's order in 74 and the title's in 59,
   and in all 58 where the two orders agree, the tables follow them. When they disagree and nothing is printed over
   the rows, the reader refuses to guess.

Each row placed this way says so where it is printed: "Subsidy Rates / rows 2 of 2 in the order the head lists
C-357-821, C-560-831", on the shipment page, in the workbook's *Printed under* column and in the brief. Three notices
change: the two above and cold-drawn mechanical tubing from China and India (2018-02045), whose India table the
stored excerpt had joined to China's: China's order no longer lists Goodluck India (8.02%) and Tube Investments of
India (42.60%), and India's order, which had no rate for all others, now has its own 22.40%. Orders with no rate fall
from 20 to 18.

**Kept versions in SharePoint.** A version kept before these rates were read worked its countervailing deposit out
with no rate: the *Deposit rate* column had no line for the order (it writes one only for a stored rate), and the total
lacked the deposit. The weekly review now flags such a version: its column gets the line "Countervailing C-560-831:
worked out with no stored rate for PT Musim Mas (the column has no line for this order); the order now gives PT Musim
Mas its own rate, 64.73%, in notice 2017-28480 ...", its *Changed since kept* is set, and *What changed* says the
total moved by the deposit (+$161,825.00 on the example above). From now on a version kept with no stored rate says
so in its own line ("Countervailing C-570-931: no stored rate for All others"), and the review flags that line the
day a rate is read. This was run only against a fake Graph transport in the tests, never on a real tenant.

### Exemption lists: why a duty does not apply

**What they are.** A country-wide duty such as 9903.05.31 (China, 12.5 points) says it covers "articles the product of
China", except for the goods in headings 9903.05.85 to 9903.05.92. Those exception headings say only "as provided for
in subdivision (b) of U.S. note 52". The note is where the goods are: a list of codes, page after page. Think of the
duty as a fence around all of a country's goods and the lists as gates in it. Note 52(b) frees 863 codes from every
country's duty (crude oil, natural gas, many metal ores, coffee, cocoa, oranges); other lists are for one country
(the United Kingdom, the European Union, Switzerland, Malaysia and others) and note 50 does the same for Brazil's
extra duty.

**Three kinds of gate.**
- **By code alone.** "Shall not apply to articles that are classifiable in the following provisions" and a list. If
  the code is there, the duty is gone, whatever the goods are.
- **By code and description.** "Etrogs (classifiable in subheading 0805.90.01)": only etrogs, not every fruit in that
  subheading. Civil aircraft parts and goods for pharmaceutical use work the same way: the code is on the list, but the
  goods must also be what the list says.
- **By a condition only.** Note 52(g), heading 9903.05.93: Canada's duty "shall not apply to any products of Canada
  entered free of duty under the United States-Mexico-Canada Agreement". No list at all: any Canadian good that
  qualifies under USMCA's rules of origin, and is claimed, is free of it. Mexico has the same (52(h)).

**How a code is checked.** A list entry covers every line that starts with it, the way a folder holds its sub-folders:
0805.10.00 on the list frees 0805.10.00.20 (temple oranges) and the other 10-digit lines under it, while 0709.99.14
(okra), next to the listed 0709.99.05 (jicamas), stays covered. A 10-digit entry, such as organic honey 0409.00.0005
for Brazil, frees only that line. In SQL this is one condition: the code is `LIKE` the entry followed by anything.

**On the worksheet.** With an HTS code, a code on a list of the first kind loses the duty, and the line quotes the
note, the list entry and the note's words, so a broker can show a client why. A code on a list of the second or third
kind keeps the duty and gets a note naming the exception heading: only the importer knows whether the goods are etrogs
or qualify under USMCA, so the importer claims it, and the claimed heading is quoted from its note. Goods of Mexico
cannot claim Canada's heading; the program refuses it.

**Does the good qualify for an agreement's rate?** A good with imported parts counts as made inside a trade agreement
only if enough of its value is regional (the regional value content). There are four formulas:

- **Build-down:** price minus imported parts, over price. The producer's own work and profit count as regional.
- **Build-up:** regional parts over price. Only bought-in regional materials count, so the score is lower and so is the
  threshold (KORUS: 45% build-down or 35% build-up).
- **Transaction value:** USMCA's name for build-down (60%).
- **Net cost:** the same, but on cost without profit, promotion and royalties (USMCA: 50%). A sale to the producer's own
  subsidiary may have to use it.

Passing one allowed method is enough. The page also says how many more dollars of imported parts would still pass, or how many more regional ones build-up needs. A
part of unknown origin counts as imported. [Worked by hand](WORKED_EXAMPLE_ORIGIN.md).

### Rules of origin by change of tariff classification (USMCA)

**The idea.** A good made in Mexico from Chinese steel is Mexican only if Mexico did enough to it. Most USMCA rules
measure "enough" by the tariff code, not by dollars: every imported material must end up in a different part of
the schedule than the good. The codes have levels, like an address:

| Level | Digits | Example |
|---|---|---|
| chapter | 2 | 84, machinery |
| heading | 4 | 84.02, steam boilers |
| subheading | 6 | 8402.90, parts of steam boilers |

"A change to subheading 8402.90 from any other heading" means each non-originating material must be classified in
a heading other than 84.02. Steel of 7308.90 (heading 73.08) passes; a finished boiler part of 8402.90 bought in and
fitted does not, because buying a part and selling it on is not making something new. "From any other chapter" is
stricter (a different first two digits), "from any other subheading" looser. A rule can name codes a material may
not come from ("except from heading 38.23"), or extra codes it may come from. Where a rule adds "provided there is a
regional value content of not less than 60 percent", the good needs both. Where it says "or No required change in
tariff classification ..., provided there is a regional value content", the value test is a second way in: either is
enough. The page reads every rule of Annex 4-B as data (1,037 rules, `data/usmca/chapter4_annexes.txt`), picks the
rule of the good's code (a subheading's own rule wins over the heading range around it), and tests each way the rule
offers.

**De minimis.** A small slip is forgiven: materials that fail the change are ignored if together they are worth no
more than 10% of the good's transaction value (without international shipping) or of its total cost (Article
4.12.1). Annex 4-A lists the exceptions, mostly farm goods: imported cream in butter, sugar in sugar, coffee in
instant coffee, and for any good of chapters 1 to 27 a material of the good's own subheading. If every
non-originating material together is 10% or less, the value test is not needed either (Article 4.12.3).

**Worked by hand: boiler parts of 8402.90, made in Mexico.** The figures are invented; this is the example the
page opens with its link "A worked USMCA example with a tariff shift". The good sells for $10,000; the producer's
total cost is $9,000, of which $1,000 is promotion and royalties, so the net cost is $8,000. The non-originating
materials are steel structure of 7308.90 ($3,000) and a boiler part of 8402.90 ($900): $3,900 in all.

The rule, quoted on the page: "A change to subheading 8402.90 from any other heading; or No required change in
tariff classification to subheading 8402.90, provided there is a regional value content of not less than: (a) 60
percent where the transaction value method is used; or (b) 50 percent where the net cost method is used."

| Way | Step | Working | Result |
|---|---|---|---|
| 1. change of heading | steel, 7308.90 | heading 73.08 is not 84.02 | makes the change |
| | boiler part, 8402.90 | heading 84.02 is the good's own | fails |
| | de minimis | $900 / $10,000 = 9.00%, at most 10%; Annex 4-A names no good of chapter 84 | ignored: way 1 met |
| 2. value content | transaction value | (10,000 - 3,900) / 10,000 = 61.00% against 60% | met |
| | net cost | (8,000 - 3,900) / 8,000 = 51.25% against 50% | met |

Both ways pass; one is enough, so the part originates. Now change one figure at a time:

- **The boiler part costs $1,100.** Way 1: $1,100 is 11% of $10,000, over the $1,000 de minimis allows, so it
  fails. Way 2: (10,000 - 4,100) / 10,000 = 59%, short of 60%. The good does not originate.
- **The steel costs $1,000 and the part $2,000.** Way 1 fails (20%). Way 2: (10,000 - 3,000) / 10,000 = 70%. The
  good originates by value although it fails the shift.

**Three more rules, by hand.**

- *Passes on value, still does not originate.* Butter of 0405.10 made with $500 of imported cream (0401.40) and sold
  for $10,000. The rule is "A change to heading 04.05 from any other chapter, except from tariff item 1901.90.aa or
  2106.90.dd." Cream is chapter 4, like butter, so it fails. $500 is only 5%, but Annex 4-A (a) says de minimis does
  not apply to "a non-originating material of heading 04.01 through 04.06 ... used in the production of a good of
  heading 04.01 through 04.06". The rule offers no value test, so the butter does not originate, although its
  content by transaction value is (10,000 - 500) / 10,000 = 95%.
- *Blocked by an exception.* Margarine of 1517.10 with $1,500 of industrial fatty acids of 3823.19, sold for $10,000.
  The rule of 15.01-15.18 is "from any other chapter, except from heading 38.23". The acids change chapter (38, not
  15) but the exception catches them, and $1,500 is 15%, too much for de minimis. At $800 (8%) de minimis would save
  them: Annex 4-A names margarine nowhere, and (k) reaches only materials of the good's own subheading.
- *Shift and value both.* A motorboat of 8903.92, sold for $10,000 with a net cost of $8,000, from an imported engine
  of 8407.21 ($3,000) and fittings of 7326.90 ($1,500). The rule is "A change to heading 89.03 from any other
  heading, provided there is a regional value content of not less than 60% (transaction value) or 50% (net cost)".
  Both materials change heading, but (10,000 - 4,500) / 10,000 = 55% and (8,000 - 4,500) / 8,000 = 43.75%: it fails.
  With fittings of $500 it scores 65% and 56.25% and originates.

`tests/test_tariff_shift.py` runs each of these cases through the program and checks the figures above.

**How the rules became data.** `tariffatlas/sources/usmca.py` reads the annex text paragraph by paragraph. A
paragraph that starts with a code or a range ("8402.90", "15.01-15.18") starts a rule; the sentences after it are
split at "; or" into ways to qualify; each way is matched against a small grammar: "A change to ... from any other
heading", "except from ...", "whether or not there is also a change from ...", "provided there is a regional value
content of not less than ...". What it finds goes into three SQLite tables (`origin_rule`, `origin_alternative`,
`origin_code`), and `origin_rules_for_code.sql` picks the narrowest rule holding a code. 178 of the 1,417 ways use
words the grammar does not cover, such as materials described in words or "more than one of the following"; the
page quotes them and says they must be read by hand, instead of guessing.

**Party-specific tariff items.** The six-digit subheading is the last level all three countries share; below it
each country splits goods its own way, with its own 8-digit lines. Where the agreement needed a rule finer than a
subheading, it wrote the code with letters, such as 8427.10.aa, and put a table after the rules (Section C of
Annex 4-B) that says which 8-digit lines of each country's schedule the letters stand for. For 8427.10.aa,
"Rider-type, counterbalanced fork-lift trucks", that is Canada's 8427.10.10, the United States' 8427.10.40 and
Mexico's 8427.10.01 and 8427.10.02. Section A(c) of the annex says such a rule wins: "a rule applicable to a tariff
item shall take precedence over a rule applicable to the heading or subheading which is parent to that tariff
item". So the page needs the table to know which rule a good has. It reads the table's 140 items from the PDF
(`data/usmca/annex_4b_section_c.txt`, see DATA.md); when the good's US line is listed under an item, the item's rule
is applied instead of the subheading's, and the page says so with Section A(c). An item can also appear inside a rule:
"except from tariff item 7321.90.aa, 7321.90.bb or 7321.90.cc" means only cooking chambers (7321.90.10), top panels
(7321.90.20) and door assemblies (7321.90.40), not every part of a stove in 7321.90, so a material is now matched on
those lines. The table's limit was its age, which the next part deals with.

**Three items the table leaves out.** The rules name 118 items, and the table lists 115 of them. The other three,
8483.50.aa, 8529.90.cc and 8702.90.bb, appear in the rules (the press rules of 8462.10 to 84.63 say "except from
tariff item 8466.94.aa or 8483.50.aa"; a hose rule of 4009.12 is for "a motor vehicle of tariff item 8702.10.bb or
8702.90.bb"), but no row of the table says which lines they stand for, so an exception that names one matched
nothing exact. The agreement's own text describes only one of them: Note 3 to Chapter 85 says 8529.90.cc "covers the
following parts of television receivers, video monitors, and video projectors" and lists five kinds of circuit. For
the lines, the place to look is the United States' own copy of the rules. The US wrote the agreement into its tariff
schedule as General Note 11, and there every lettered item is replaced by the US lines it stands for. Three passages
of that note settle the three items, and the method can be checked on the same passages. Where the note writes an
item the table does list, it prints exactly the table's lines:

| Item | The annex says | General Note 11 says (2026 schedule) | So the item is |
|---|---|---|---|
| 8483.50.aa | "except from tariff item 8466.94.aa or 8483.50.aa" (rule of 8462.10) | "except from tariff items 8466.94.20, 8466.94.65, 8483.50.40, 8483.50.60 or 8483.50.90" | the table gives 8466.94.aa 8466.94.20 and 8466.94.65, so the other three lines are 8483.50.aa: every line of 8483.50, flywheels and pulleys |
| 8529.90.cc | "Tariff item 8529.90.cc covers the following parts ..." (Note 3 to Chapter 85) | "Tariff items 8529.90.83, 8529.90.93 and 8529.90.99 cover the following parts ..." | those three lines; 8529.90.99 was deleted in 2022 and 8529.90.98 added in its place |
| 8702.90.bb | "a motor vehicle of tariff item 8702.10.bb or 8702.90.bb" (rule of 4009.12) | "a motor vehicle of tariff items 8702.10.60, 8702.90.30 or 8702.90.60" | the table gives 8702.10.bb 8702.10.60, so 8702.90.30 and 8702.90.60 are 8702.90.bb; both were renumbered in 2017, to 8702.90.31 and 8702.90.61 |

One reading needs a warning, and the page gives it. Section C gives 8702.10.bb only the line for buses of 15 or fewer
persons, but General Note 11 gives 8702.90.bb both lines of 8702.90, so in the US text the item also takes buses of 16
or more persons (today's 8702.90.31). The page uses the US lines and says where they come from. A dbt seed,
`warehouse/seeds/section_c_supplement.csv`, keeps one row per item quoting all three texts (the annex, General Note 11
and the change record of each renumbered line), and a test finds every quote word for word in the stored files. A
material on one of those lines is now matched as the item. Take an invented press of 8462.10 made in Mexico, $20,000,
total cost $18,000, with a flywheel of 8483.50.90 ($800) and a cast bed of 8466.94.65 ($500), both from outside the
region. The rule excepts both items, so both fail. Together they are $1,300, 6.5% of $20,000, within the $2,000 de
minimis allows, so the press meets the rule. The page lists each item the rule names with its US lines and says
whether they come from the table or from General Note 11, with the passage quoted.

**Renumbered lines: why an old number changes the rule.** A tariff schedule is a numbered list of goods, and the
numbers move. Every five years the World Customs Organization revises the six-digit Harmonized System (2007, 2012,
2017, 2022), and the US moves its own 8-digit lines in between, for a trade agreement, a law or a statistical need.
When that happens the old number is deleted and the goods get a new one: sometimes one new line for one old line
(a renumbering), sometimes several new lines for one old line (a split), sometimes one new line for several old ones
(a merge). Customs today accepts only today's numbers, so a broker declares the good under today's line.

Section C still prints the old ones. Its columns say "HS 2012", but 33 of its 236 US lines are not lines of today's
schedule, and 13 of those 33 were already gone in 2012: the table's US column is older than its header. A rule that
applies "to the item's lines" therefore misses a good declared under the line its old number became. That changes
the result, not only the label: an item's rule is often stricter than its subheading's (it was written for those
goods because they are sensitive), and the rules themselves are written in HS 2012 subheadings, so a good on a line
whose subheading HS 2017 or 2022 renamed finds no rule at all.

The US International Trade Commission publishes a change record with every edition of the schedule: a table of
every line deleted, added or redesignated, with its date and the proclamation or law behind it. Four of them, stored
whole in `data/hts/change_records/`, cover all 33 lines (2005 Supplement 1, 2007, 2017 and 2022). A record lists
what was deleted and what was added, not where the goods went; that comes from reading the lines' words in the
editions before and after. The concordance (`warehouse/seeds/section_c_concordance.csv`, a dbt seed) writes one row
per step, quoting the record's entries word for word (a test finds each quote in the stored text, with its date and
source). Three steps worked by hand:

| Kind | Section C line | The record says | The words before and after | Today |
|---|---|---|---|---|
| straight renumber | 2202.90.10 (2202.90.cc, beverages containing milk) | "2202.90.10 Deleted January 1, 2017 PP 9549"; "2202.99.10 Added January 1, 2017 PP 9549" | "Chocolate milk drink" both times: HS 2017 opened 2202.91 for non-alcoholic beer and moved the rest of 2202.90 to 2202.99 | 2202.99.10 |
| split | 8708.29.20 (8708.29.aa, body stampings) | "8708.29.2000 Deleted 2004/12/18 P.L. 108-429"; "8708.29.2100 Added ..."; "8708.29.2500 Added ..." | "Body stampings" became "Body stampings:" with ".21 For tractors suitable for agricultural use" and ".25 Other" | 8708.29.21 and 8708.29.25 |
| merge | 8507.40.40 (8507.40.aa) and 8507.80.40 (8507.80.aa), batteries that power electric vehicles | "8507.40.40 Deleted January 27, 2022 PP 10326"; "8507.80.40 Deleted ..."; "8507.80.41 Added ..." | HS 2022 deleted 8507.40, nickel-iron batteries, and left them to 8507.80, "other storage batteries", whose new line .41 has the same words | 8507.80.41 |

Over the 33 lines: 19 are one-to-one renumberings, 9 split, 3 merged, one was renumbered twice and then shared its
line with another item (8473.10.40 became 8473.10.41 in July 2016 and 8473.40.41 in January 2017) and one split
into lines that also took in another item's goods (8473.10.60). They end on 45 lines of today, all in the stored schedule; a dbt model walks the steps
(`stg_section_c_concordance`, a recursive query) and a dbt test fails if any line ends nowhere. A good or material
on one of those 45 lines is now on the item.

Two cases need care, and the page says so. A merge can join the lines of two items with different rules:
8473.40.41 took in parts of word processing machines (8473.10.aa, "from any other heading") and parts of
typewriters (8473.10.bb, the same or a regional value content of 60%), so the line alone cannot say which rule a
part takes; the page applies both and its verdict reads "depends" when they disagree. And a new line can hold goods
that were never the item's: 8549.11.10 holds lead-acid scrap as well as spent batteries, so only the spent batteries
take 8548.10.aa, as with an "ex." line of the table. One line of Section C does not say what its item says: it gives
2202.90.30 for "fortified juice of any single fruit or vegetable", but the 2012 and 2016 schedules already printed 2202.90.30
as fortified orange juice not made from a concentrate. The concordance follows the number, as the record does, and notes it.

**Worked by hand: a chocolate milk drink of 2202.99.10, made in Mexico.** Invented figures, opened on the page by
the link "one on a line renumbered since Section C was printed". Sold for $10,000 (transaction value), total cost
$9,000. Non-originating materials: skimmed milk powder of 0402.10 from New Zealand, $3,000; cocoa powder of 1805.00,
$500; sugar of 1701.99, $400. De minimis allows 10% of the higher of $10,000 and $9,000: $1,000.

| Step | Working | Result |
|---|---|---|
| The rule | 2202.99 is not a subheading of the rules (written in HS 2012); the concordance takes 2202.99.10 back to 2202.90.10, a US line of 2202.90.cc | the rule of 2202.90.cc: "A change to tariff item 2202.90.cc from any other chapter, except from Chapter 4 or tariff item 1901.90.aa." |
| milk powder, 0402.10 | chapter 4, which the rule excepts | fails |
| cocoa 1805.00, sugar 1701.99 | chapters 18 and 17, not 22 | pass |
| de minimis | $3,000 / $10,000 = 30%, more than 10% ($1,000) | cannot save it |

The drink does not originate. Before the concordance the page found no rule for 2202.99.10 at all. Had a broker
used the rule of the old subheading 2202.90, "A change to subheading 2202.90 from any other chapter", the milk powder
(chapter 4, not 22) would have passed and the drink would have originated: the item's rule, which Section A(c) says
takes precedence, turns the answer round. The item's exception reaches materials on today's lines too: a dairy
preparation of 1901.90.61 is Section C's 1901.90.42 (item 1901.90.aa) split in 2017, so in place of the milk powder
it is excepted and the drink still fails; one of 1901.90.69 (over 10% sugar, no line of the item) makes the change
and the drink meets.

In the origin workbook the rule is a formula: a Concordance sheet lists the 48 pairs of Section C line and line of
today with their paths, and the Origin check's cell "Rule applied" is
`IF(Concordance_hits>0, INDEX(Concordance_rule, MATCH(LEFT(Good_code,8), Concordance_today, 0)), ...)`, where
`Concordance_hits` is `COUNTIF(Concordance_today, LEFT(Good_code,8))` and the fallback names the rule the way sheets
were built on.
Retype the good as 2202.99.22 and it still reads "rule of tariff item 2202.90.cc"; as 2202.99.30 it reads 2202.90.aa,
and the cell "Way sheets fit the rule applied" turns to 0, since the way sheets were written for 2202.90.cc.
`tests/test_section_c_concordance.py` works all of this through the page and through the workbook's formulas.

**Accumulation.** USMCA treats the three countries as one area. Article 4.11.2: "an originating good or material of
one or more of the Parties is considered as originating in the territory of another Party when used as a material in
the production of a good in the territory of another Party". A mast made in Ohio that qualifies as US-originating
counts as originating in a Mexican fork-lift truck, exactly as a Mexican-made mast would. In practice the producer
can rely on it only with the supplier's certification of origin, so the page makes it a choice: mark a material with
CA, MX or US as the last field of its line and tick "Accumulation". The material then takes no tariff-shift test,
and its value moves from non-originating (VNM) to originating (VOM). Article 4.11.3 goes further: work done in the
region on a material that is still non-originating can count too (see "Production in the region" below).

**Worked by hand: an electric fork-lift truck made in Mexico.** The figures are invented; the page opens this case
from the link "one under a Party-specific tariff item". The truck is US line 8427.10.40, sold for $30,000 (the
transaction value); the producer's total cost is $27,000, of which $1,500 is promotion and royalties, so the net cost
is $25,500. De minimis allows 10% of the higher of $30,000 and $27,000: $3,000. The materials:

| Material | Code | US dollars | Origin |
|---|---|---|---|
| traction motor | 8501.52.80 | 2,400 | China |
| mast assembly | 8431.20.00 | 3,000 | United States, with a certification |
| lithium-ion battery | 8507.60.00 | 6,000 | Korea |
| cast iron counterweight | 7325.99.10 | 1,200 | China |
| solid tyres | 4012.90.10 | 600 | China |

8427.10.40 is listed under 8427.10.aa, so its rule applies: "A change to tariff item 8427.10.aa from any other heading,
except from subheading 8431.20 or 8483.40 or heading 85.01; or A change to tariff item 8427.10.aa from subheading
8431.20 or 8483.40 or heading 85.01, whether or not there is also a change from any other heading, provided there is a
regional value content of not less than: (a) 60 percent where the transaction value method is used; or (b) 50
percent where the net cost method is used."

| | Way 1: change of heading, with exceptions | Way 2: those codes allowed, with value content |
|---|---|---|
| Without accumulation (VNM $13,200) | motor (85.01) and mast (8431.20) are excepted: $5,400 = 18% of $30,000, over $3,000. Not met | (30,000 - 13,200) / 30,000 = 56.00% < 60%; (25,500 - 13,200) / 25,500 = 48.24% < 50%. Not met |
| With accumulation (VNM $10,200) | only the motor fails: $2,400 = 8%, forgiven. Met | (30,000 - 10,200) / 30,000 = 66.00%; (25,500 - 10,200) / 25,500 = 60.00%. Met |

Without accumulation the truck does not originate; with it, it does, by either way. The item matters too: an electric
truck of the other US line, 8427.10.80, keeps the rule of subheading 8427.10, which excepts only 8431.20. There the
motor passes, the mast alone fails at $3,000, exactly 10%, which de minimis forgives, and the truck originates even
without accumulation. `tests/test_usmca_section_c.py` runs these cases through the page, `tests/test_origin_workbook.py` through the workbook below.

**Production in the region on non-originating materials (Article 4.11.3).** Accumulation as above helps only when a
material is itself originating. Many are not: a Mexican machine shop buys steel from China, machines it into a part,
and the part still sits in the same tariff heading as the steel it was cut from, or fails its own rule some other
way. Without more, the producer who buys that part must count its whole price as non-originating, although most of
what it paid was for work done in Mexico. Article 4.11.3 says that work counts: "production undertaken on a
non-originating material in the territory of one or more of the Parties may contribute toward the originating status
of a good, regardless of whether that production was sufficient to confer originating status to the material
itself." To use it the producer needs figures only the supplier has: what the supplier's own non-originating
materials in the part were worth, and that the supplier made it in Canada, Mexico or the United States. Then only
the supplier's non-originating materials stay in VNM, and the rest of the part's price leaves it.

On the page, end the material's line with `supplier Mexico 1500`: the country where the supplier made it and the US
dollars of non-originating materials the supplier used. A supplier anywhere else changes nothing, because the article
counts only production inside the three countries. Only VNM moves, so only the regional value content moves; the
part is still a non-originating material, so it still takes the change of tariff classification and still counts at
its full price in de minimis (the cautious reading: the page does not check whether the supplier's own materials
would have made the change). The figures are the supplier's, as typed; a broker keeps the supplier's statement of
them with the claim.

**Worked by hand: a boiler part with a shell machined in Mexico.** Invented figures; the page opens this case from the
link "in Mexico, whose work counts under Article 4.11.3". A boiler part of 8402.90 made in Mexico sells for $10,000
(transaction value); the producer's total cost is $9,000, of which $1,000 is excluded (promotion, royalties,
shipping), so the net cost is $8,000. Two non-originating materials:

| Material | Code | US dollars | Supplier's figures |
|---|---|---|---|
| steel frame from China | 7308.90 | 2,000 | none |
| machined boiler shell | 8402.90 | 4,500 | made in Mexico; its imported steel was worth $1,500 |

The rule of 8402.90 has two ways: a change from any other heading, or no change at all with regional value content
of 60% by transaction value or 50% by net cost. The shell stays in heading 84.02, so it fails way 1, and at $4,500 it
is far over the $1,000 de minimis forgives (10% of the higher of $10,000 and $9,000). Everything rests on way 2.

| | VNM | Transaction value | Net cost | Way 2 |
|---|---|---|---|---|
| Without the supplier's figures | 2,000 + 4,500 = 6,500 | (10,000 - 6,500) / 10,000 = 35.00% | (8,000 - 6,500) / 8,000 = 18.75% | not met |
| With them (Article 4.11.3) | 2,000 + 1,500 = 3,500 | (10,000 - 3,500) / 10,000 = 65.00% | (8,000 - 3,500) / 8,000 = 56.25% | met |
| Shell machined in China instead | 2,000 + 4,500 = 6,500 | 35.00% | 18.75% | not met |

The $3,000 the shell cost above its imported steel was work done in Mexico, and the article lets it count. Without
it, a good that qualifies would be reported as failing. The page shows each such material's value in VNM before and
after, quotes the article on the rows it changes and gives the content both ways; the origin workbook does the same
by formulas (below); the PowerPoint brief has a slide with VNM before and after, the content by both methods and the
article in its notes. `tests/test_supplier_costs.py` works the three rows on the page, in the workbook and on the
slide, and `tests/test_sharepoint.py` checks that the published check is marked *Supplier costs used*: Yes (No for
the Chinese shell). If the shell's line also ended in MX and accumulation were ticked, the shell would be originating
under Article 4.11.2 and leave VNM whole; its supplier's figures are then not counted a second time.

**De minimis by weight: clothes and textiles.** For most goods the 10% slip is counted in dollars. For a textile or
apparel good (chapters 50 to 63, and heading 96.19) Article 4.12.4 sends the reader to Chapter 6, where it is counted
in kilograms. Article 6.1.2 covers yarns and fabrics (chapters 50 to 60, and heading 96.19): the failing materials may
weigh no more than 10% of the good. Article 6.1.3 covers clothing and made-up articles (chapters 61 to 63). There the
10% is of "the component of the good that determines the tariff classification", usually the main fabric. Both add a
second limit: "of which the total weight of elastomeric content may not exceed 7 percent". Stretch yarn such as
spandex is the elastomeric content. (The issue asked for "Article 6.3"; in the stored text Article 6.3 is "Special
Provisions", and the weight rule is Article 6.1, paragraphs 2 and 3, the paragraphs Article 4.12.4 names.)

A worked example, with the page's link "a knitted cotton shirt with de minimis by weight". The shirt is invented: a
men's knitted cotton shirt of 6105.10, made in Mexico, sold for $12.00 with a total cost of $10.00. The rule of 61.05
asks every non-originating material to come from another chapter, "except from ... Chapter 54" (and the other yarns
and fabrics it lists). Its knitted body is the component that decides its classification, and it weighs 200 g. Two
materials come from outside the region: nylon filament yarn of 5402.45, knitted into the body ($0.40), and plastic
buttons of 9606.21 ($0.30).

| Step | Working | Result |
|---|---|---|
| buttons, 9606.21 | chapter 96 is not chapter 61, and not a chapter the rule excepts | make the change |
| nylon yarn, 5402.45 | chapter 54, which the rule excepts | fails |
| the 10% of Article 6.1.3 | 10% of 200 g = 20 g | the limit |
| 16 g of nylon | 16 / 200 = 8%, at most 10%; no elastomeric content | ignored: the rule is met |
| 24 g of nylon | 24 / 200 = 12%, more than 10% | not ignored: the shirt does not originate |
| 16 g of spandex (5402.44) | 16 / 200 = 8%, at most 10%; but all of it is elastomeric, and 7% of 200 g is 14 g | not ignored: the 7% limit refuses it |

Counted in dollars, the nylon would always pass ($0.40 is 3.3% of $12.00). That is why the weight rule matters: a
cheap yarn can still be too much of the fabric. The 8% shirt meets the rule only if its condition also holds: the
shirt must be "both cut (or knit to shape) and sewn or otherwise assembled" in the region. No code can show that, so
the page reads "meets, if the conditions below hold". On the page, give the component's weight in its own box and
each material's weight on its line ("5402.45.00, 0.40, nylon filament yarn, 0.016 kg", or "16 g"). Add `elastomeric`
to a material of stretch yarn; 5402.44 and 5404.11, the schedule's own "Elastomeric" lines, count without it. A
failing material with no weight cannot be weighed, so de minimis cannot save it, and the page says so. Every result
quotes the paragraph of Article 6.1 it used. `tests/test_textile_de_minimis.py` works the three shirts on the page
and in the workbook.

**The origin workbook.** A broker who documents a USMCA claim keeps a worksheet a reviewer can recalculate. The page
exports one (Excel, live formulas): the good's figures, de minimis and an Accumulation switch (1 or 0) as named
inputs; one row per material with its code, value and country; one sheet per way of the rule, where each material
gets a formula for "excepted by the rule" (its first digits against the codes the rule names, or a lookup in the
item's US lines), "allowed", "changes classification" (`LEFT(code, 4) <> LEFT(Good_code, 4)` for a change of heading)
and "passes"; then the value that fails, de minimis, the rule's thresholds and whether the way is met; and a Sources
sheet with the rule, the item's row of Section C (or General Note 11's passage for the three items the table leaves
out) and Articles 4.11 and 4.12. For a textile good the same sheets weigh the materials. Beside the inputs sit the
component's weight and the two limits, 10% and 7%, as named inputs. Each material has its weight and an elastomeric
flag (1 or 0). Each way sheet adds up the weight and the elastomeric weight that fail. Its "De minimis saves" cell
switches to the weight test when `Textile_good` is 1: `ROUND(weight that fails, 9) <= ROUND(10% x Component_weight,
9)` and the same for 7%. The Sources sheet then quotes Article 6.1.2 and 6.1.3. Type 0.024 for the nylon's weight in
the shirt's workbook and the verdict turns from "meets" to "does not meet". Set Accumulation to 0 in the fork-lift
workbook and the verdict turns from "meets" to "does not meet", with 56.00% and 48.24%, the figures above. Each
material row also carries its supplier's country and non-originating materials (Article 4.11.3) as inputs, a formula
for "supplier in the region" (`IF(OR(L16="CA",L16="MX",L16="US"),1,0)`) and one for the value moved out of VNM
(`IF(AND(E16=0,N16=1,ISNUMBER(M16)),MAX(C16-M16,0),0)`, nothing when the material is already counted as originating);
VNM is `Non_originating_before_4_11_3 - Supplier_production_moved`. In the boiler part's workbook VNM is 6,500 - 3,000
= 3,500 and the content 65.00% and 56.25%; type CN for the supplier and they go back to 35.00% and 18.75%, and the
verdict to "does not meet". What no
formula can decide is an input the app filled in and labelled: whether Annex 4-A excludes a material, whether a
condition in words holds, and a way the program could not read.

**What the page does not do.** It trusts the code and the origin you give for each material, and a supplier's figures
as typed. It does not trace a supplier's own materials through the rule of the good (Article 4.11.3 is applied to
value content only), nor apply
the automotive Appendix for vehicle parts (the page says when a rule's footnote sends a part there; a whole passenger
vehicle or light truck is tested below), the chapter notes of
chapters 61 to 63 (for example Chapter 61's rules on sewing thread and pocket bags), conditions in words such as "at
least 70 percent by weight" (quoted as conditions). De minimis by weight trusts the weights given.

### Rules of origin by code under KORUS and CAFTA-DR

**The same idea, other annexes.** The agreements with Korea (KORUS) and with Central America and the Dominican
Republic (CAFTA-DR) also say, code by code, how much a producer must do to a non-originating material. The rules are
in KORUS Annex 6-A and CAFTA-DR Annex 4.1 and use the same words as USMCA: "a change to heading 04.01 through 04.10
from any other chapter, except from subheadings 1901.90 and 2106.90". The program reads both annexes from USTR's
PDFs with the USMCA reader (665 KORUS rules with 858 ways to qualify, 1,017 CAFTA-DR rules with 1,190 ways), stores
the text it read in `data/fta_origin/texts.jsonl` and the rules in the seed `warehouse/seeds/fta_origin_rules.csv`,
and a dbt test checks that every rule's words are in the stored text. Each annex prints one rule per code or range,
so the count is easy to check: KORUS prints 665 code lines, CAFTA-DR 1,016, and 22.07 (ethyl alcohol) has two
rules, one within its quota and one outside it.

Two differences from USMCA matter:

- **The value test is measured differently.** Where a rule asks for regional value content, it gives two levels,
  such as "35 percent under the build-up method, or 45 percent under the build-down method". Build-up counts what
  is originating: originating materials / adjusted value. Build-down counts what is not: (adjusted value -
  non-originating materials) / adjusted value. Build-up is the harder of the two, so it asks less. The adjusted
  value is the customs value without international freight and insurance, the agreements' word for what USMCA calls
  the transaction value.
- **De minimis has no shortcut.** Under KORUS Article 6.6.1 and CAFTA-DR Article 4.6.1, the materials that fail the
  change are ignored if they are worth no more than 10% of the adjusted value. There is no total-cost base and no
  USMCA Article 4.12.3, under which small non-originating content also waives the value test: under KORUS and
  CAFTA-DR a rule that asks for value content always gets the test. The exclusions are KORUS Annex 6-B (eleven
  subparagraphs) and CAFTA-DR Annex 4.6 (nine), stored as code ranges with their words: imported milk in cheese,
  sugar in sugar goods, citrus in juice, and for any good of chapters 1 to 24 a material of the good's own
  subheading. Imported milk (0401.20) in Korean cheese (0406.90) fails the change of chapter, and even at 5% of
  the value, Annex 6-B (b) keeps de minimis out.

**Clothes are weighed, not priced.** For a textile or apparel good both agreements send de minimis elsewhere.
CAFTA-DR Article 3.25.7 forgives fibers or yarns that fail the change if they weigh no more than 10% of the
component that decides the good's tariff classification (for a T-shirt, the shirt's body fabric), and Article
3.25.8 refuses any non-originating elastomeric yarn (spandex) in that component. The page asks for that weight and a
weight per material. KORUS is stricter: Article 6.6.2 sends textiles to Article 4.2.7, which forgives no more than
7% of the component's weight, and Annex 6-A sends chapters 50 to 63 to Annex 4-A, whose rules are worked through
with three Korean T-shirts below.

**Worked by hand: a Korean electric range, 8516.60.40.** The figures are invented; this is the page's example "an
electric range from Korea saved by de minimis". The range's adjusted value is $10,000; $2,500 of its materials are originating. The non-originating
materials: a stainless steel housing of 7326.90 ($1,800), a control board of 8537.10 ($1,200) and heating elements
of 8516.80 ($450), $3,450 in all. The rule of 8516.60: "A change to subheading 8516.60 from any other heading; or A
change to subheading 8516.60 from subheading 8516.90, whether or not there is also a change from any other heading,
provided that there is a regional value content of not less than: (a) 35 percent under the build-up method, or (b)
45 percent under the build-down method."

| Way | Step | Working | Result |
|---|---|---|---|
| 1. change of heading | housing, 7326.90 | heading 73.26 is not 85.16 | makes the change |
| | control board, 8537.10 | heading 85.37 is not 85.16 | makes the change |
| | heating elements, 8516.80 | heading 85.16 is the good's own | fails |
| | de minimis | $450 / $10,000 = 4.50%, at most 10% (Article 6.6.1); Annex 6-B names no good of chapter 85 | ignored: way 1 met |
| 2. from 8516.90, with value content | heating elements | 8516.80 is neither 8516.90 nor another heading | fails; de minimis saves it as above |
| | build-down | (10,000 - 3,450) / 10,000 = 65.50% against 45% | met |
| | build-up | 2,500 / 10,000 = 25.00% against 35% | not met, but one method is enough |

The range originates. Make the heating elements cost $1,200 and they are 12% of the value: de minimis no longer
forgives them, and since the second way allows a material only from 8516.90 (parts), both ways fail and so does the
range.

**Worked by hand: a Guatemalan cotton T-shirt, 6109.10.00.** The page's example "a T-shirt sewn in Guatemala from Chinese fabric". The
shirt's adjusted value is $6.00, of which $1.20 is originating; it weighs 0.2 kg. It is cut and sewn in
Guatemala from Chinese cotton jersey fabric of 6006.22 ($2.10, 0.19 kg) and carries a woven label
of 5807.10 ($0.05, 0.002 kg). The rule of 61.09 through 61.11 is the "yarn-forward" rule: "A change to heading 61.09
through 61.11 from any other chapter, except from heading 51.11 through 51.13, 52.04 through 52.12, 53.10 through
53.11, chapter 54, heading 55.08 through 55.16, or 60.01 through 60.06, provided that the good is cut or knit to
shape, or both, and sewn or otherwise assembled in the territory of one or more of the Parties." The exceptions are
the yarns and fabrics, so a shirt is originating only if its yarn, and the fabric knit from it, come from the region.

| Step | Working | Result |
|---|---|---|
| label, 5807.10 | chapter 58 is not 61, and 58.07 is not excepted | makes the change |
| fabric, 6006.22 | chapter 60 is not 61, but 60.01 through 60.06 is excepted | fails |
| de minimis by weight | 0.19 kg / 0.2 kg = 95%, more than 10% (Article 3.25.7) | not ignored |

The shirt does not originate under CAFTA-DR, whatever its value content (build-down (6.00 - 2.15) / 6.00 = 64.17%,
build-up 1.20 / 6.00 = 20.00%): the rule of 61.09 asks for no value test, only the change. The condition "cut or knit
to shape ... and sewn" is quoted, not checked. Article 3.25.7 speaks of fibers and yarns; the page weighs whatever
material fails, so a light non-originating fabric could be forgiven where the article would not forgive it.

### Accumulation and cumulation under KORUS and CAFTA-DR (Article 6.5, Article 4.5, Appendix 4.1-B)

**The idea in plain words.** A rule of origin tests only the materials that are not originating. A material made in
another country of the same agreement, and originating there, is treated as if it had been made in the country that
uses it: KORUS Article 6.5.1, "originating goods or materials of one Party, incorporated into a good in the territory
of the other Party, shall be considered to originate in the territory of the other Party", and CAFTA-DR Article
4.5.1, the same words for "one or more of the Parties". The agreements call it accumulation; people in the clothing
trade say cumulation. It matters most for clothes from Central America: the fabric is often woven in one country (a
Honduran mill) and the garment cut and sewn in another (a Guatemalan factory). Without cumulation the Honduran fabric
would count as foreign in Guatemala, and most regional garments would fail their yarn-forward rule.

**What you type.** End a material's line with the country it originates in (its name or code) and tick
"Accumulation". The Parties are each agreement's own: under KORUS Korea (KR) and the United States (US); under
CAFTA-DR the United States, Costa Rica (CR), the Dominican Republic (DO), El Salvador (SV), Guatemala (GT), Honduras
(HN) and Nicaragua (NI). A material marked with any other country, such as Mexico under KORUS or `originating in
China`, is refused with a message that names the Parties, ticked or not: a Chinese material is simply
non-originating, and the line should say so by leaving the mark off. As under USMCA, the mark rests on the producer's
certification of origin, which the page does not check. A counted material takes no tariff-shift test and its value
moves from non-originating (VNM) to originating (VOM); the page lists each one with the article that counts it and
the article's words, quoted from the stored text.

**Mexico and Canada in Central American clothes (Appendix 4.1-B).** The issue that asked for this work named Article
3.25 for the cumulation of Mexican or Canadian inputs; Article 3.25 as USTR prints it names neither country. The rule
is in Appendix 4.1-B of Annex 4.1, to which Chapter Rule 5 of chapter 62 points: "For purposes of determining whether
a good of chapter 62 of the Harmonized System is originating, materials used in the production of such a good that
are produced in Canada or Mexico and that would be originating under this Agreement if produced in the territory of a
Party shall be considered as having been produced in the territory of a Party." So the page counts a Mexican or
Canadian material only in a good of chapter 62 (woven clothes), and refuses it for anything else, a knitted T-shirt
of chapter 61 included, saying why. Even in chapter 62 the Appendix's footnote 1 says the rule enters into force for
Mexican materials, and separately for Canadian ones, only on the date several things have happened (exchanges of
notifications, amended agreements between Mexico or Canada and the Central American Parties, a US agreement on
textile verifications), and its paragraphs 2 and 3 cap the goods that can use it in square meter equivalents. The
program has no record of either, so a garment that meets its rule only thanks to a Mexican or Canadian material is
shown as "meets, if the conditions below hold", with the footnote quoted.

**Worked by hand: cotton trousers sewn in Guatemala from Honduran denim, 6203.42.40.** Invented figures; the page
opens the case from the links under "Cumulation". The trousers' adjusted value is $14.00, of which $1.50 is
originating (thread and labels bought in Guatemala). The shell fabric, the component that determines the
classification, weighs 0.6 kg. The materials:

| Material | Code | US dollars | Weight | Origin |
|---|---|---|---|---|
| cotton denim | 5209.42.00 | 6.00 | 0.55 kg | woven in Honduras from yarn spun there, with the mill's certification |
| metal buttons | 9606.22.00 | 0.30 | | China |
| zipper | 9607.11.00 | 0.40 | | China |

The rule of 6203.41 through 6203.49: "A change to subheading 6203.41 through 6203.49 from any other chapter, except
from heading 51.11 through 51.13, 52.04 through 52.12, 53.10 through 53.11, chapter 54, heading 55.08 through 55.16,
58.01 through 58.02, or 60.01 through 60.06, provided that the good is cut or knit to shape, or both, and sewn or
otherwise assembled in the territory of one or more of the Parties." Denim of 52.09 is one of the excepted fabrics.

| | Denim | Buttons and zipper | De minimis by weight | Verdict | Build-down | Build-up |
|---|---|---|---|---|---|---|
| Without cumulation (VNM $6.70) | excepted (52.04 to 52.12): fails | chapter 96, not excepted: pass | 0.55 / 0.6 = 91.67%, over 10% (Article 3.25.7) | does not meet | (14 - 6.70) / 14 = 52.14% | 1.50 / 14 = 10.71% |
| Denim counted as Honduran (VNM $0.70) | originating (Article 4.5.1): not tested | pass | nothing fails | meets | (14 - 0.70) / 14 = 95.00% | 7.50 / 14 = 53.57% |
| Denim from Mexico instead | counted only under Appendix 4.1-B | pass | nothing fails | meets, if footnote 1's conditions hold | 95.00% | 53.57% |

The rule of 62.03 asks no value content; the percentages are shown because the page always scores them. The
cut-and-sewn condition is settled by the box "it was cut ... and sewn ... in the territory of the Parties". Mark the
same Mexican denim in a knitted shirt of 6109.10 and the page refuses it: "Appendix 4.1-B counts materials produced in
Canada or Mexico only for a good of chapter 62, and 6109.10.00 is of chapter 61."

**Worked by hand: a cable with connectors assembled in Korea, 8544.42.90.** Invented figures. The cable's adjusted
value is $100; $5 of originating packaging is typed as other originating materials. Its materials: insulated copper
wire of 8544.49.30 bought in China ($30), connectors of 8536.69.40 made by another producer in Korea and originating
there ($25), and plastic cable ties of 3926.90.99 from China ($5). KORUS Annex 6-A gives 8544.30 through 8544.49 two
ways: a change from any other heading, or a change from any other subheading with regional value content of 35% by
build-up or 45% by build-down.

| | Way 1: change of heading | Way 2: build-down | Way 2: build-up | Verdict |
|---|---|---|---|---|
| Connectors listed as non-originating (VNM $60) | the wire stays in 85.44: $30, 30% of $100, over the $10 Article 6.6.1 forgives | (100 - 60) / 100 = 40.00% < 45% | 5 / 100 = 5.00% < 35% | does not meet |
| Connectors marked Korean (VNM $35) | the wire still fails: not met | (100 - 35) / 100 = 65.00% >= 45% | 30 / 100 = 30.00% < 35% | meets by way 2 |

One method is enough, so the cable meets way 2 on build-down alone. The connectors here are Korean in a Korean
cable: Article 6.5.2 lets a good be produced "by one or more producers", so a part bought from another originating
producer counts as the producer's own originating material once its origin is certified; the same mark of US
connectors (US) would count by Article 6.5.1.

**In the workbook, the brief and SharePoint.** The KORUS and CAFTA-DR origin workbook used to fix its Accumulation
switch at 0. It is now an input like USMCA's: each material's column D holds the code of the Party it originates in,
typed from the list of the agreement's Parties in column N (a list validation refuses any other code), and *Counted as
originating* is `IF(AND(Accumulation=1, D<>"", COUNTIF(Cumulation_parties, D)>0), 1, 0)`, with Canada and Mexico
counted only when `LEFT(Good_code,2)="62"` (Appendix 4.1-B). Column M names the article that counted the material.
Set the switch to 0 and the trousers' workbook reads "does not meet", VNM 6.70 and 52.14%; set it to 1 and it reads
"meets", VNM 0.70 and 95.00%, the page's figures both ways (the cable: 40.00% and 65.00%). The Sources sheet quotes
the article, and for a good of chapter 62 Appendix 4.1-B and the opening words of its footnote 1. The PowerPoint brief
gets a slide *Counted by cumulation* with each counted material, its value, Party and article, VNM without and with
them, and each method's content both ways; its notes quote the articles. Each published origin file in the
SharePoint library gets a *Cumulation* column (a multi-line text column) with one line per counted material, such as
"cotton denim woven in Honduras (5209.42.00), $6.00: originating in Honduras, CAFTA-DR Article 4.5.1", blank when
none was. `tests/test_cumulation.py` works all of the above, and `tests/test_sharepoint.py` checks the column.

### KORUS textiles: the yarn-forward rule and 7% de minimis (Annex 4-A, Article 4.2.7)

**Why clothes have their own rules.** Apparel and fabrics are where origin is most often refused, because a garment
is several goods stacked on each other: fiber is spun into yarn, yarn is knit or woven into fabric, fabric is cut and
sewn into a garment. Each step changes the tariff chapter (cotton fiber 52.01, cotton yarn 52.05, knit fabric 60.06,
a knitted T-shirt 61.09). If the rule only asked for a change of chapter, a shirt sewn in Korea from fabric bought in
China would qualify. KORUS does not allow that, so it prints its own textile rules in Annex 4-A, not in Annex 6-A,
and its own de minimis in Article 4.2.7 of the textile chapter, not Article 6.6 (Article 6.6.2: "With respect to a
textile or apparel good, Article 4.2.7 ... applies in place of paragraph 1").

**Yarn forward, in plain words.** The rule of a T-shirt (61.09 through 61.11) asks for a change from any other
chapter, "except from heading 51.06 through 51.13, 52.04 through 52.12, ... 54.01 through 54.02, subheading 5403.33
through 5403.39, 5403.42 through heading 54.08, or heading 55.08 through 55.16, or 60.01 through 60.06". Those
headings are the yarns and the fabrics of wool, cotton, flax, man-made filament and man-made staple fibres, and the
knitted fabrics. The fibers themselves (cotton 52.01 to 52.03, man-made staple fibres 55.01 to 55.07) are not on the
list. So a non-originating fiber may be used, but a non-originating yarn or fabric may not: the yarn must be spun (or
the filament extruded) in Korea or the US, and everything after it done there too. That is what "yarn forward" means.
The program reads it from the exceptions: for each way of a rule of chapters 50 to 63 it asks at which stage
(fiber, yarn, fabric) a non-originating material would first fail, and stores the answer in the seed's `forward`
column. Of the 101 KORUS ways read, 84 are yarn forward, 11 fiber forward (cotton yarn itself: "A change to heading
52.01 through 52.07 from any other chapter", so Indian cotton fiber cannot become Korean-originating cotton yarn) and
5 fabric forward (silk fabric of 50.07 may be woven from any yarn); the last, 6104.33 to 6104.39 (women's and girls' knitted jackets and blazers of synthetic and other fibres), excepts nothing and asks only that the good be cut and sewn in the territory. One reading fix came with it: "5403.42 through
heading 54.08" is one range, from subheading 5403.42 to the end of heading 54.08, not two codes; read as two, the
nylon and polyester filament yarns of 54.04 to 54.07 would have slipped through every apparel rule.

**The 7% rule.** Article 4.2.7: a good that fails "because certain fibers or yarns used in the production of the
component of the good that determines the tariff classification of the good do not undergo an applicable change ...
shall nonetheless be considered to be an originating good if the total weight of all such fibers or yarns in that
component is not more than seven percent of the total weight of that component." Three things to notice: it is
counted by weight, not value; only the component that decides the classification counts (a T-shirt's body, not its
label or sewing thread: Chapter Rule 2 of chapter 61 says the rule "shall only apply to the component that
determines the tariff classification of the good"); and the limit is 7%, against CAFTA-DR's 10%. The same article
adds that elastomeric yarn (spandex) in that component must be "wholly formed and finished in the territory of a
Party", so a non-originating spandex yarn is never forgiven, however light. The page asks for the component's
weight and a weight per material, shows each failing material's weight as its own share of the component, adds the
shares and compares the total with 7%.

**Three T-shirts, by hand.** All three are invented and linked from the page. A Korean mill spins, knits and sews
cotton T-shirts of 6109.10.00 (adjusted value $8.00, originating materials $1.20). The body, the component that
determines the classification, weighs 0.2 kg; 7% of it is 0.07 x 0.2 = 0.014 kg. The user ticks the box that the
shirt was cut and sewn in Korea, which is the rule's only condition ("provided that the good is both cut (or knit to
shape) and sewn or otherwise assembled in the territory of one or both of the Parties"); without it the page says
"meets, if the conditions below hold".

*Shirt 1, meets the yarn-forward rule.* The only non-originating material is raw cotton from India (5201.00.18,
$0.70). The mill spins it itself.

| Material | Working | Result |
|---|---|---|
| raw cotton, 5201.00.18 | chapter 52 is not 61, and 52.01 is not among the excepted headings (52.04 to 52.12 are) | makes the change |

No material fails, so de minimis is not needed: the shirt originates under KORUS.

*Shirt 2, fails.* The mill buys cotton yarn from China (5205.12.10, $1.90, 0.19 kg in the body).

| Material | Working | Result |
|---|---|---|
| cotton yarn, 5205.12.10 | 52.05 is inside 52.04 to 52.12, which the rule excepts | fails |
| de minimis by weight | 0.19 kg / 0.2 kg = 95.00%, more than 7% (0.014 kg) | not forgiven |

The shirt does not originate, whatever its value content (build-down (8.00 - 1.90) / 8.00 = 76.25%): the rule of
61.09 asks for the change, not a value.

*Shirt 3, saved by de minimis.* The mill spins Indian raw cotton as in shirt 1, but knits in thin stripes of two
Chinese yarns: nylon filament yarn (5402.45.90, $0.12, 0.008 kg) and viscose yarn (5510.11.00, $0.06, 0.005 kg).

| Material | Working | Weight that fails | Share of the 0.2 kg body |
|---|---|---|---|
| raw cotton, 5201.00.18 | makes the change, as in shirt 1 | 0 | 0.00% |
| nylon filament yarn, 5402.45.90 | inside 54.01 to 54.02, excepted | 0.008 kg | 0.008 / 0.2 = 4.00% |
| viscose yarn, 5510.11.00 | inside 55.08 to 55.16, excepted | 0.005 kg | 0.005 / 0.2 = 2.50% |
| together | | 0.013 kg | 6.50%, no more than 7% |

Article 4.2.7 forgives both yarns and the shirt originates. With 0.007 kg of viscose instead the shares are 4.00% +
3.50% = 7.50%, over 7%, and it does not; replace the viscose by 0.004 kg of Chinese spandex (5402.44, 2.00%) and it
fails too, because no non-originating elastomeric yarn is allowed.

What the page does not settle: whether a yarn the mill buys from another Korean spinner is itself originating (it is
a material with a rule of its own, 52.01 to 52.07, which is fiber forward: Korean yarn of Indian cotton is not
originating, so a shirt knit from it bought in fails like shirt 2) and the visible linings of suits and coats
(Chapter Rule 1 of chapters 61 and 62, quoted as a condition). Short supply and sets have their own section below.
Like CAFTA-DR's, the page weighs whatever material fails; Article 4.2.7 speaks of fibers and yarns.

**In the workbook and the brief.** The Excel workbook of a KORUS or CAFTA-DR check has the same sheets as USMCA's
without the item and concordance sheets: Origin check (the named inputs `Adjusted_value`, `De_minimis_percent`, the
materials, and `RVC_build_up` and `RVC_build_down` as formulas), one sheet per way (each material's change as a
formula on its code, the value that fails, `De_minimis_limit` = 10% x `Adjusted_value`, and the rule's thresholds
for build-up and build-down), and Sources quoting the rule, Article 6.6 or 4.6 and, for a CAFTA-DR textile, Article
3.25.7 and 3.25.8. Worked by the tests' formula evaluator, the range's workbook gives a $1,000 limit, $450 failing,
de minimis saving way 1, build-down met and build-up not met in way 2, and "meets"; the shirt's gives 0.19 kg failing
and "does not meet". A textile good also gets a De minimis sheet: one row per material with formulas for whether it
fails the way, its weight that fails and its share of `Component_weight`, then the shares added, the test against
`Weight_de_minimis_percent` (7% under KORUS, 10% under CAFTA-DR) and a cell that checks it agrees with the way sheet.
For shirt 3 the evaluator gives 0, 4.00% and 2.50%, 6.50% in all, and "meets"; type 0.007 kg for the viscose and it
gives 7.50% and "does not meet". The PowerPoint brief adds a slide per rule (a table of each material against each
way, the de minimis and value content lines, notes quoting the rule; for a textile, "met, yarn forward") and, for a
textile good with a failing material, a de minimis slide: each fiber or yarn with its weight and share, the total
against the limit and the verdict, with Article 4.2.7 and the chapter rule quoted in the notes.

### KORUS short supply and sets (Section XI's Rules 1 to 3, Appendix 4-B-1, Article 4.2.8)

**What short supply is meant to do.** A yarn-forward rule assumes the yarn can be bought inside the agreement. When
a yarn or fabric is simply not made in Korea or the US in the quantity a mill needs, the rule would push the mill to
give up the preference. Trade agreements answer this with a short-supply list: fibers, yarns and fabrics that count
as originating even when imported. KORUS does it in Section XI of Annex 4-A. Rule 1 treats a yarn or fabric of
chapters 51, 52, 54, 55, 58 or 60 as originating when it is made in the Parties "from: (a) one or more fibers and
yarns on its list in Appendix 4-B-1"; Rule 2 treats clothing of chapters 61 and 62 as originating when "the fabric of
the outer shell, exclusive of collars and cuffs" is wholly of fabrics on the list, or of fabrics formed in the
Parties "from one or more of the yarns on its list in Appendix 4-B-1"; Rule 3 does the same for a visible lining.
So the Rules work on the outer shell of a garment, which for a T-shirt is the body: the same component Article 4.2.7
weighs. "Its list" is the importing Party's: for a shirt entering the United States, the list of the United States.

**What the list says.** USTR's PDF of Appendix 4-B-1, stored word for word, reads:

    List of Korea:
    No items.

    List of the United States:
    No items.

A Note lets a Party publish a replacement list, and Annex 4-B (stored too) says how an item gets added: within 30
business days of a request, if the fiber, yarn or fabric "is not available in commercial quantities in a timely
manner in its territory". But the same Annex ends itself: "Unless the Parties otherwise agree, this Annex shall cease
to apply beginning on January 1 of the sixth calendar year in which this Agreement is in force." ITA's Office of
Textiles and Apparel, which handles these requests for the US, states the date on its Korea page (stored): "Annex
4-B, the commercial availability provision of the U.S.-Korea FTA, ceased to apply beginning on January 1, 2017."
So no fiber, yarn or fabric counts as originating by short supply today, and none ever did off the printed lists. A
broker who claims KORUS for a garment because "the yarn is in short supply" makes a false claim. What remains is the
consultation of Article 4.2.3, under which the two governments can change a rule itself; ITA's page lists two such
requests (cuprammonium rayon yarn, in force from August 1, 2024, and triacetate filament yarn, still pending), which
change the rule's exceptions, not the list, and which USTR's annex does not show yet. The first is now read from the
documents that made it and applied from its date (*When the rule itself changes*, below).

**How the page applies it anyway.** The Rules are applied as written, against the list as stored, so that a list
printed later would work without new code. A material line ending in `short supply` is a claim; a box on the form
confirms that the material matches an entry of the list by its description and HS code, and a date of entry
(blank: today) is asked for. A marked material counts as originating only when all five hold: the good is of a
chapter the Rules cover (51, 52, 54, 55, 58, 60 under Rule 1; 61 and 62 under Rules 2 and 3), the material is at a
stage the Rule names (a fiber or yarn under Rule 1, a fabric or yarn under Rule 2), the box is ticked, an entry of
the stored list of the United States carries its code, and the good entered before January 1, 2017. A table shows
each test for each marked material and quotes the Rule, the list, Annex 4-B paragraph 13 and ITA.

*Shirt 2 again, ticked.* The cotton yarn from China (5205.12.10, 0.19 kg of the 0.2 kg body) is marked short supply
and the box is ticked; the shirt entered on 1 December 2026.

| Test | Working | Result |
|---|---|---|
| Rule for chapter 61 | Rule 2 (a fabric formed in the Parties from a listed yarn) | applies |
| stage | 52.05 is a yarn heading, and Rule 2 names yarns | yes |
| ticked | the user confirms the match | yes |
| entry of the US list | the list prints "No items." | none |
| entered before the end | 2026-12-01 is after 2017-01-01 | no |
| counts as originating | two tests fail | no |

So the yarn is checked as usual: 52.05 is excepted by the rule of 61.09, and 0.19 / 0.2 = 95.00% is far over 7%.
The shirt does not originate.

*The same shirt without the tick.* The claim is not confirmed, which is a third reason; the list and the date fail
as before. The shirt does not originate, for the same reason as shirt 2.

A test gives the program a made-up entry for 5205.12 (no such entry exists) and a 2016 entry date, to show the
Rules are really applied: then the yarn takes no change, nothing is left to weigh, and the shirt "meets, if the
conditions below hold". The conditions are Annex 4-B's yearly cap of 100 million square meter equivalents, which no
single entry can show, and Rule 2(b)'s fabric knit in the Parties from that yarn.

**Sets.** A gift box, a pajama set sold as one pack or a bed linen set is classified as one good under General Rule
of Interpretation 3, usually by the item that gives it its character. Article 4.2.8 then decides its origin,
"Notwithstanding the specific rules of origin set out in Annex 4-A": the set is not originating "unless each of the
goods in the set is an originating good or the total value of the non-originating goods in the set does not exceed
ten percent of the customs value of the set." So each good is first judged by its own rule (one at a time, on the
page), and then the set is judged by value, not weight. The page takes each good's code, value and origin and the
set's customs value (blank: the goods' values added), and applies no single good's rule to the set as a whole; each
good's own origin can be typed, as here, or traced from its materials (next section).

*A scarf and gloves, by hand.* An invented gift box from Korea holds a knitted cotton scarf (6117.10.60), which
originates, and knitted cotton gloves (6116.92.64), which do not; the scarf gives the set its character, so it is
classified in 6117.10.60. The customs value of the set is $20.00.

| | Scarf | Gloves (non-originating) | Share of $20.00 | Article 4.2.8 |
|---|---|---|---|---|
| set at 9% | $18.20 | $1.80 | 1.80 / 20 = 9.00% | no more than 10%: the set originates |
| set at 11% | $17.80 | $2.20 | 2.20 / 20 = 11.00% | more than 10%: the set does not originate |

Exactly 10% ($2.00) still originates, because the article says "does not exceed". If the gloves were originating
too, the set would originate whatever their value. The page quotes the article and shows each good's share.

**In the workbook and the brief.** A KORUS textile check gains a Short supply sheet: the named inputs `SS_Ticked`,
`SS_Entry_date` and `SS_Annex_end` (dates as yyyymmdd numbers, 20170101), `SS_US_entries` (0, from the stored list)
and `SS_Rule_chapter` (a formula on `Good_code`: 2 for a T-shirt), then one row per material with its stage, whether
the Rule names it, whether it matches an entry, and `Counts` = all of those, the tick and the date. The Origin check
counts a material as originating when its row counts, so every way sheet and the De minimis sheet follow. For the
ticked shirt the evaluator gives 0 entries, `Counts` 0, 95.00% and "does not meet"; a reviewer who types one entry,
a match and 20160601 sees `Counts` 1, 0.00% and "meets". A set gives a Sets sheet: each good's value and origin
(1 or 0), `Set_non_originating` = the values of the goods marked 0, `Set_share` = that over `Set_customs_value`, and
`Set_verdict` = "originates" when every good originates or the share is no more than `Set_limit_percent` (10%): the
evaluator gives 9.00% "originates" and 11.00% "does not originate". The brief gains a short-supply slide (a table of
each marked material against the five tests, the list's words, the verdict, and the Rule, Annex 4-B and ITA quoted
in the notes) and a sets slide (each good's value, origin and share, the total against 10%, the article in the notes).

### Tracing each good of a set through its own rule (KORUS Article 4.2.8, CAFTA-DR Article 3.25.9)

The set test above is only as good as the origin of each good in it. If a broker types "originating" for every good,
the page has to believe it, and the most common mistake slips through: one good of the set (the gloves, a T-shirt)
was made from imported yarn and does not originate at all. So a good can now be given with its own materials, and
the page works out its origin with the rule of its own code, the same way it does for a single good, before the set
test is run.

**What you type.** Each good is one line, as before: code, value, name, and now, if it is a textile, the weight of the
part that decides its classification (for gloves, the gloves themselves), such as `0.05 kg`. Under it, each
non-originating material on a line that starts with `-`, written as in the materials field: code, value, name, and
its weight for a textile. A good with materials needs no "originating" or "non-originating": its rule decides. A
good with no materials keeps the word typed for it, because there is nothing to check; the page marks it *typed*.
The boxes above the set (the good was cut and sewn in the Parties, short supply, the date of entry) apply to every
good of it.

**What the page does with each good.**

1. It finds the rule of the good's own code: KORUS Annex 4-A for a textile (Annex 6-A otherwise), CAFTA-DR Annex 4.1.
2. It checks each material against the change of classification the rule asks for, with the rule's exceptions.
3. It lets de minimis forgive the materials that fail: for a textile by weight (KORUS Article 4.2.7, 7% of the
   component; CAFTA-DR Article 3.25.7, 10%; no non-originating elastomeric yarn under either), for other goods by
   value (10% of the good's adjusted value). Short supply is checked where KORUS allows it.
4. *Meets the rule* gives "originating, traced"; *does not meet* gives "non-originating, traced". When the rule
   leaves a condition no code can settle (most often "cut and sewn in the Parties" with the box not ticked), the good
   counts as originating and the condition is listed beside it. When the program cannot decide the rule at all (a
   code with no rule, a rule it cannot read), the typed origin is kept and marked typed; with no typed origin the
   page asks for one.
5. A typed origin given beside materials is shown, but the rule's answer is the one counted, and the page says when
   they disagree.

Then the set is judged as before: the non-originating goods' value over the set's customs value (KORUS) or adjusted
value (CAFTA-DR), against 10%.

**CAFTA-DR's article on sets.** The issue that asked for this work named "Article 4.11"; the article USTR prints is
Article 3.25.9 of Chapter Three (Textiles and Apparel), right after the de minimis paragraphs 3.25.7 and 3.25.8 the
project already stored. It is stored now too, read from the same PDF, and says the same as KORUS's, except that the
10% is of "the adjusted value of the set": "Notwithstanding the specific rules of origin in Annex 4.1 (Specific Rules
of Origin), textile or apparel goods classifiable as goods put up in sets for retail sale as provided for in General
Rule of Interpretation 3 of the Harmonized System, shall not be regarded as originating goods unless each of the
products in the set is an originating good or the total value of the non-originating goods in the set does not
exceed ten percent of the adjusted value of the set."

*The 9% and 11% sets again, traced, by hand.* The same gift box from Korea, but nobody types an origin. The scarf
(component 0.1 kg) is knitted in Korea from yarn spun there from raw cotton bought in India; the gloves (0.05 kg) are
knitted from cotton yarn bought in China, 0.045 kg of it. Both are in 61.13 to 61.17, whose rule in Annex 4-A is "a
change to heading 61.13 through 61.17 from any other chapter, except from" the yarns of 52.04 through 52.12, among
others (yarn forward).

| Good | Material | Makes the change? | De minimis by weight (7%) | Origin, traced |
|---|---|---|---|---|
| Scarf | raw cotton 5201.00.18 | yes: chapter 52, not 61, and 52.01 is not excepted | not needed | originating |
| Gloves | cotton yarn 5205.12.10 | no: 52.04 to 52.12 is excepted | 0.045 / 0.05 = 90.00%, more than 7% | non-originating |

| | Scarf | Gloves | Non-originating share | Article 4.2.8 |
|---|---|---|---|---|
| set at 9% | $18.20 | $1.80 | 1.80 / 20 = 9.00% | no more than 10%: the set originates |
| set at 11% | $17.80 | $2.20 | 2.20 / 20 = 11.00% | more than 10%: the set does not originate |

The verdicts are those of the typed set above, but now the gloves were found non-originating by their rule, not by
what someone typed. Had the gloves' Chinese yarn weighed 0.0035 kg (7.00% of the gloves), Article 4.2.7 would forgive
it, because 7% is "not more than seven percent"; at 0.0036 kg (7.20%) it would not.

*The mistake a typed origin hides, under CAFTA-DR.* The same scarf and gloves are knitted in Honduras and sold as a
set, the scarf at $8.60 and the gloves at $1.40; no customs value is typed, so the adjusted value of the set is the
goods' values added, $10.00. Someone typed the gloves "originating". Typed alone, every good would be originating and
the set would pass. Traced: CAFTA-DR's rule of 61.13 through 61.17 also excepts the yarns of 52.04 through 52.12, the
Chinese yarn is 0.045 / 0.05 = 90.00% of the gloves, over the 10% of Article 3.25.7, so the gloves are
non-originating whatever was typed. 1.40 / 10.00 = 14.00%, more than 10%: the set does not originate. The page
shows "typed originating, which its rule does not bear out" beside the gloves.

**In the workbook.** The Sets sheet now has one row per good: its number, name, code and value, *Found by* (traced
or typed), the typed origin (1, 0 or blank), the component's weight, and *Rest of the way met* (1 unless the
materials pass and the way still fails for another reason, such as value content). A second sheet, *Set materials*,
lists each traced good's materials with the good's number, value, weight and whether it makes the change (the one
reading of the rule the app fills in), and works out by formula what fails: its value, its weight, and whether it is
unweighed, elastomeric or excluded from de minimis. The Sets row adds those up with SUMIF by the good's number and
decides:

    Traced origin = 0 if the rest of the way is not met; else 1 if no material fails;
                    else, for a textile (chapters 50 to 63, a formula on the code): 1 if the component is weighed,
                    no failing material is unweighed or elastomeric, and weight that fails / component <= 7% (KORUS)
                    or 10% (CAFTA-DR);
                    else, for any other good: 1 if no failing material is excluded and value that fails / value <= 10%
    Originating   = the traced origin for a traced good, the typed origin for a typed one

and the set's share and verdict follow as before, with `Set_traced_goods` and `Set_typed_goods` counting the two. A
reviewer who learns the gloves' yarn was in fact spun in Korea types 1 under *Makes the change* and sees the gloves
and the 11% set originate; one who weighs the yarn at 0.0035 kg sees de minimis forgive it. The Sources sheet quotes
the article on sets and, for each traced good, the rule and way it took.

**In the brief and in SharePoint.** The set slide gains a *Found by* column (its own rule, or typed), a sentence
naming the goods traced and the goods typed, and in the speaker notes each good's finding. An origin check can now be
kept in the SharePoint library too (`scripts/sharepoint_library.py publish-origin "<origin page link>"`): its
workbook and brief are uploaded as *Origin workbook* and *Origin brief*, and two columns record the set: *Set origin*
(every good traced, some goods typed, or every good typed) and *Set goods* (one line per good with its origin and how
it was found, then the verdict), so a team can find the sets whose origin rests on a typed word. The weekly review of
kept shipments leaves these files alone.

### Is a bought-in yarn originating? Tracing it to its supplier's fiber (KORUS Annex 4-A, CAFTA-DR Annex 4.1)

The T-shirt rules above are *yarn forward*: the rule of 61.09 excepts the cotton yarns of 52.04 through 52.12, so a
shirt knit from non-originating yarn fails. That raises the question every apparel maker has to answer: is the yarn I
bought originating? A yarn is not originating just because a spinner in Korea or Honduras sold it. It is originating
only if it meets **its own rule**, and the rule of cotton yarn is printed further up the same annex:

> A change to heading 52.01 through 52.07 from any other chapter, except from heading 54.01 through 54.02, ...
> (KORUS Annex 4-A; CAFTA-DR Annex 4.1 prints the same change with its own exceptions)

Raw cotton is heading 52.01, in the same chapter 52 as the yarn, so raw cotton never makes "a change from any other
chapter". The rule is therefore *fiber forward*: the cotton itself must be grown in the Parties (Korea and the United
States under KORUS; the United States, Costa Rica, the Dominican Republic, El Salvador, Guatemala, Honduras and
Nicaragua under CAFTA-DR). Until now the page took the user's word for which yarns were originating: whatever was not
listed among the non-originating materials was. Now a supplier can be traced.

**What you type.** List the yarn among the materials, as before (code, value, name, weight). Then in the new field
*Bought-in yarns and their suppliers*, give a block for it: the yarn's code, the country where it was spun, a name and
its weight; under it, one line per fiber starting with `-`: the fiber's code, the country where it was formed (grown,
or extruded for a man-made fiber) and its weight.

    5205.22.00, Korea, combed cotton yarn for the stripes, 0.016 kg
    - 5201.00.18, India, raw cotton, 0.016 kg

A material line may also end with `originating`: that is your word that a bought-in material is originating. It is
used only where no supplier block is given, and the page then says the material was counted *on your word*. Where a
supplier block is given, the yarn's own rule decides, whatever the mark says.

**What the page does with each yarn.**

1. Spun outside the Parties: the yarn is non-originating. It was not produced in a Party, so no rule can help it.
2. Spun in a Party: every fiber formed outside the Parties is a non-originating material of the yarn. The page reads
   the rule of the yarn's own code from the stored rules (the same SQL that finds a good's rule) and applies it to
   those fibers, with de minimis by weight of the yarn (7% under KORUS Article 4.2.7, 10% under CAFTA-DR Article
   3.25.7) when the weights are given. A fiber formed in a Party is taken as originating; its own rule is not traced
   in turn.
3. Meets its rule: the yarn is originating. It leaves the materials the good's rule tests, and its value moves from
   non-originating materials (VNM) to originating materials (VOM). Does not meet: it stays a non-originating material
   of the good and is tested against the good's rule like any other.
4. A rule the program cannot read (KORUS's rule for the staple-fiber yarns of 55.08 to 55.11 is kept as text) leaves
   the decision to your mark, and the page says so.

*The yarn, by hand.* A Korean mill buys 0.19 kg of cotton yarn of 5205.12.10 for each T-shirt from a spinner in Korea.

| Cotton from | Is the cotton originating? | Does it make the change of 52.01-52.07? | De minimis by weight (7%) | The yarn |
|---|---|---|---|---|
| the United States | yes, the US is a Party | nothing to test: no non-originating fiber | not needed | originating |
| India | no | no: 52.01 is in the yarn's own chapter 52 | 0.19 / 0.19 = 100.00%, more than 7% | non-originating |

*The T-shirt, by hand.* The shirt (6109.10.00, $8, body 0.2 kg, knit and sewn in Korea) is knit from that yarn.

| Yarn spun from | The yarn in the shirt's rule | De minimis by weight of the body (7%) | The shirt |
|---|---|---|---|
| US cotton | originating: not tested, $1.90 moves from VNM to VOM | not needed | meets the rule of 61.09 |
| Indian cotton | non-originating, and 52.04-52.12 is excepted | 0.19 / 0.2 = 95.00%, more than 7% | does not meet it |

*When de minimis saves the shirt, and when it does not.* Now the body is knit from the US-cotton yarn (0.184 kg) with
stripes of a combed cotton yarn of 5205.22.00 that the Korean spinner made from Indian cotton (0.016 kg). The body
yarn is originating; the stripe yarn is not, and the rule of 61.09 excepts it. De minimis is the only way out:

| Agreement | Stripe yarn spun in | Stripe weight / body weight | Limit | The shirt |
|---|---|---|---|---|
| KORUS | Korea | 0.016 / 0.2 = 8.00% | 7% (Article 4.2.7) | does not meet the rule |
| KORUS, lighter stripes | Korea | 0.012 / 0.2 = 6.00% | 7% | meets it |
| CAFTA-DR, sewn in Honduras | Guatemala | 0.016 / 0.2 = 8.00% | 10% (Article 3.25.7) | meets it |

Under CAFTA-DR the body yarn is spun in Honduras from US cotton and the stripe yarn in Guatemala from Indian cotton.
Guatemala is a Party, but that does not make the stripe yarn originating: its cotton is Indian, and its own rule is
fiber forward. The same 8% that fails under KORUS passes under CAFTA-DR only because CAFTA-DR's de minimis is 10%.

**In the workbook.** A *Suppliers* sheet has one row per bought-in yarn (or per material marked originating) and
below it one row per fiber. Each fiber's *Formed in a Party* is `COUNTIF(Supplier_parties, country) > 0` over the list
of the Parties on the same sheet; *Fails* is 1 for a fiber formed outside the Parties that does not make the change of
the yarn's rule (that one reading of the rule is filled in by the app); its weight that fails is added up for its
yarn with SUMIF. The yarn's traced origin is 0 when it was spun outside the Parties, 1 when no fiber fails, and
otherwise 1 only if the failing fibers weigh no more than `Yarn_weight_percent` (7% or 10%) of the yarn. *Found by* is
"typed" when no supplier was given (or the rule could not be read), and then the mark typed on the page counts. The
Origin check counts a yarn as originating when its Suppliers row does, so a reviewer who types "United States" in
place of "India" for the cotton sees the yarn, and then the T-shirt, meet their rules. The Sources sheet quotes each
yarn's rule.

**In the brief.** A slide *Bought-in yarns* lists each yarn, where it was spun, its fibers formed outside the Parties,
its rule, how its origin was found (its supplier or the mark) and what was counted, then whether the good meets its
rule with those yarns; the speaker notes quote each yarn's rule.

**Held to the stored rules by dbt.** The yarns of these worked cases and the rule each was traced under are written
by `scripts/yarn_traces.py` to the seed `yarn_supplier_traces` (six rows: rule 672 of KORUS and rule 401 of CAFTA-DR,
both "52.01-52.07"). The dbt test `yarn_supplier_traces_hold_to_stored_rules` finds each row's rule in
`fta_origin_rules` with the same number, way, range and words, checks that it holds the yarn's code, that no narrower
stored rule does, and that it is a rule of chapters 50 to 55 read into a test.

### When the rule itself changes: a proclamation and a date of entry (KORUS 54.08)

A trade agreement's rules of origin are not frozen. KORUS Article 4.2.3 says "On the request of either Party, the
Parties shall consult to consider whether the rules of origin applicable to a particular textile or apparel good
should be revised to address issues of availability of supply of fibers, yarns, or fabrics in the territories of the
Parties", and Article 4.2.5 says what an agreed revision does: it "shall supersede any prior rule of origin for such
good when approved by the Parties". So the two governments can rewrite one rule without reopening the agreement.

**Why a proclamation, and not USTR's annex, is the law at the border.** A US customs officer does not apply the
agreement's PDF. Congress approved KORUS in an Implementation Act, and, as Proclamation 10053 recites (p. 39824),
"Section 202(o)(2)(B)(i) of the KORUS Act authorizes the President to proclaim, as a part of the HTS, the rules of
origin set forth in the KORUS, and, subject to the consultation and layover requirements of section 104, to proclaim
modifications to such previously proclaimed rules of origin." Proclamation 8783 (2012) wrote the rules into the
Harmonized Tariff Schedule as General Note 33. A revision therefore reaches the border the same way: another
proclamation changes General Note 33. USTR's posted annex is the agreement's text as signed and has not been re-issued
with the change, which is why it still prints the old rule. An analyst reading only the annex today gets heading 54.08
wrong.

**The four documents, and what each one does.** All are stored in `data/fta_origin/amendments.jsonl`, page by page,
the Federal Register ones from its API by document number:

| Step | Document | What it says (quoted) | Where |
|---|---|---|---|
| The two governments agree | Proclamation 10053, paragraph 28 | "The United States and Korea have agreed to modify a certain rule of origin under the KORUS and to apply the modified rule to their bilateral trade." | 85 FR 39821 (document 2020-14448), p. 39824 |
| The President changes the schedule | Proclamation 10053, paragraph (19), signed June 29, 2020 | "general note 33 to the HTS is modified as set forth in Annex VI of Publication 5060" | p. 39827 |
| The new words, and when they start | Annex VI of USITC Publication 5060 | the new rule 4 of chapter 54, effective "the first day of the month following" USTR's notice that Korea has done the same | PDF page 417 |
| The date | USTR's notice | "Pursuant to Presidential Proclamation 10053 this change takes effect August 1, 2024." (Korea finished on April 19, 2024) | 89 FR 54950 (document 2024-14094) |

The proclamation itself does not print the rule: it points to an annex published separately by the USITC, and it does
not give a date either, only a condition. That is why three documents are needed, and why the HTSUS General Notes of
today (Revision 24 (2026), GN p.676, stored too) are kept as a fourth check: they print the amended rule.

**What changed.** USTR's Annex 4-A prints the rule of 54.08 (woven fabrics of artificial filament yarn) as "A change
to heading 54.08 from subheading 5403.10, 5403.31 through 5403.32, 5403.41, or any other chapter, except from ...".
A fabric woven from imported viscose rayon yarn (5403.31) qualifies; one woven from imported cuprammonium rayon yarn
(cupro, of 5403.39, "other" artificial filament yarn) does not, because 5403.39 is in the fabric's own chapter and is
not named. The amended rule adds "cuprammonium rayon yarn of subheading 5403.39" to the subheadings named and adds
"any other good of subheading 5403.39" to the exceptions. Korea asked because Korean weavers buy cupro yarn abroad: the
point of Article 4.2.3 is exactly a yarn the Parties do not make in commercial quantities.

**Which rule applies: the date of entry.** An origin decision follows the law in force when the good is entered (or
withdrawn from a warehouse) for consumption. The form's *Date of entry* field now decides the rule too: before August
1, 2024 the page applies the way as USTR's annex prints it, on or after that date the way as Annex VI prints it, and a
box above the rule's table says which, with every quote above and its page. A blank date means today.

One reading needs words, not codes: 5403.39 holds both cupro yarn and "any other good", so the page counts a material
of 5403.39 as the cupro yarn only when its name on the material line says *cuprammonium*. A material line named
"lyocell filament yarn" of 5403.39 is still excepted.

*By hand.* A Korean mill weaves and dyes a roll of fabric of 5408.22.10 ("Of cuprammonium rayon", dyed; general duty
14.9%, KORUS free), 10 kg, adjusted value $1,200, from 10 kg of cuprammonium rayon filament yarn bought in Japan
(5403.39.90, $520). The fabric's rule is yarn forward, and de minimis by weight is 7% of the fabric (Article 4.2.7).

| Entered | Rule in force | The cupro yarn (5403.39) | De minimis by weight | The fabric |
|---|---|---|---|---|
| 31 July 2024 | as USTR's annex prints it | not named, and chapter 54 is the fabric's own chapter: fails | 10 / 10 = 100.00%, more than 7% (0.7 kg) | does not originate: 14.9% of $1,200 = $178.80 duty |
| 1 August 2024 | as amended (Proclamation 10053) | "cuprammonium rayon yarn of subheading 5403.39" is named: makes the change | not needed | originates: free under KORUS |
| 1 August 2024, lyocell yarn of 5403.39 | as amended | "any other good of subheading 5403.39" is excepted | 100.00%, more than 7% | does not originate |
| either date, viscose yarn of 5403.31 | either | 5403.31 is named in both | not needed | originates |

One day's difference in the entry date moves the same roll from $178.80 of duty to none.

**In the workbook.** The *Way 1* sheet tests each material by formula against the way in force: *Excepted by the rule*
is 0 and *Allowed by the rule* is 1 for a material of 5403.39 whose name has "cuprammonium" (`SEARCH`), so a reviewer
who renames the yarn sees the verdict turn. The Origin check sheet has a row *Rule in force on* the date with "amended"
or "as printed", the source (Proclamation 10053, 85 FR 39821, p. 39827, and Annex VI) and the date it took effect
(USTR, 89 FR 54950); the Sources sheet quotes both ways and every step above with its page.

**In the brief.** A slide *Rule of 54.08 in force on* the date puts the way as printed and as amended side by side with
each one's source, its dates and which applied; the title slide says the same in one line, and the notes quote every
document.

**Held to the stored documents by dbt.** The amended way is the seed `fta_rule_amendments` (one row: its rule number,
way and range in `fta_origin_rules`, the printed and amended words, the codes read from the new words, the effective
date) and the quotes behind it are the seed `fta_rule_amendment_quotes` (nine rows, each with its document number,
citation and page). The dbt test `fta_rule_amendments_quote_their_sources` finds every quote on its stored page, checks
that each step has its quote, that the amended words are those Annex VI and General Note 33 print, that the date in
the seed is the date USTR's notice writes ("August 1, 2024"), that the printed way is a row of `fta_origin_rules` with
the same number, way, range and words, and that USTR's annex as stored still prints the old words (if USTR ever
re-issues it, the test says the seed is out of date). The triacetate request ITA lists is still pending, so nothing
about it is stored.

### Cars and light trucks: the automotive Appendix (USMCA)

Cars and their parts are the largest trade under USMCA, and the case a broker is asked about most. For headings
87.01 to 87.08 Section B prints no rule. It says only that "The Appendix (Provisions Related to the Product-Specific
Rules of Origin for Automotive Goods) includes the product-specific rules". The Appendix follows Section C in the
same Chapter 4 PDF. For a **passenger vehicle** (8703.21 to 8703.90, without diesel cars, motorcycles, all-terrain
vehicles and motorhomes) or a **light truck** (8704.21 or 8704.31, not for off-road use) it sets four tests, and the
vehicle must pass all four:

| Test | What is measured | Asked (from 2023) | Where |
|---|---|---|---|
| (a) Regional value content | (net cost - non-originating materials) / net cost of the vehicle | at least 75% | Article 3.1(d) |
| (b) Core parts | each part of Table A.1 the vehicle uses (engine, gear box, axles, suspension, steering, body, chassis, battery): its own (NC - VNM) / NC | at least 75% each, or all of them added up as one "super-core" | Articles 3.2(d), 3.7, 3.9 |
| (c) Steel and aluminum | the share of the producer's steel purchases in North America that is originating, and the same for aluminum | at least 70% each | Article 6.1 |
| (d) Labor value content | points of high-wage spending: material and manufacturing, technology, assembly | at least 40 (45 for a light truck), of which at least 25 (30) from material and manufacturing | Articles 7.1(d), 7.2, 7.3 |

Three words need explaining. **Net cost** is the producer's total cost less sales promotion, royalties, shipping and
non-allowable interest; profit is not in it, so the test cannot be passed by charging more. **Super-core**: a producer
may add up the net costs and the non-originating materials of all its core parts and test them as one part (Article
3.9). One weak part can then be carried by strong ones. **Labor value content** is about wages, not origin. It has
three parts:

- *material and manufacturing*: what the producer buys from plants that pay their production workers at least
  US$16 an hour (and, if it chooses, its own assembly labour), as points of the vehicle's net cost. A plant paying
  less does not count at all, wherever it is.
- *technology*: the producer's North American wages for research and development and IT, as points of its North
  American production wages; at most 10 points count.
- *assembly*: 5 points if the producer has (or has a long-term contract with) an engine, transmission or advanced
  battery plant in North America paying at least US$16 an hour (footnote 81: of 100,000 engines or transmissions,
  or 25,000 battery packs, a year).

**One car, by hand.** The page's link "meets its four tests" is an invented passenger vehicle of 8703.23.01 assembled in
Mexico: sold for $32,000, total cost $30,000, of which $2,000 is excluded from net cost, and $7,000 of non-originating
materials.

| Test | Working | Result |
|---|---|---|
| (a) | net cost 30,000 - 2,000 = 28,000; (28,000 - 7,000) / 28,000 = 75.00% | 75% is "not less than 75": met |
| (b) engine, 8407.34 | (4,000 - 800) / 4,000 = 80% | originating |
| (b) gear box, 8708.40 | (2,500 - 700) / 2,500 = 72% | short of 75% alone |
| (b) suspension, 8708.80 | (1,500 - 300) / 1,500 = 80% | originating |
| (b) body stampings, Ex 8708.29 | (2,000 - 400) / 2,000 = 80% | originating |
| (b) super-core | net costs 4,000 + 2,500 + 1,500 + 2,000 = 10,000; VNM 800 + 700 + 300 + 400 = 2,200; (10,000 - 2,200) / 10,000 = 78% | all four count as originating: met |
| (c) steel | 36,000,000 originating of 50,000,000 bought = 72% | met |
| (c) aluminum | 7,500,000 of 10,000,000 = 75% | met |
| (d) material and manufacturing | engine plant 5,600 at $24.50 + transmission plant 1,400 at $19.00 + own assembly labour 560 at $16.00 = 7,560 (the seats plant, 3,000 at $8.20, is left out); 7,560 / 28,000 = 27 points | at least 25: met |
| (d) technology | R&D and IT wages 135 million / production wages 1,500 million = 9 points | at most 10: all count |
| (d) assembly | an engine plant paying more than $16 | 5 points |
| (d) total | 27 + 9 + 5 = 41 | at least 40: met |

The car meets the Appendix. Change one figure and it does not:

- **65% steel.** Originating steel of 32.5 million: 32,500,000 / 50,000,000 = 65%, under 70%. The car still has 75%
  regional value content, but it fails test (c), so it is not originating. The two tests measure different things:
  regional value content is about this car's parts, steel and aluminum about everything the producer buys.
- **38% labor value content.** R&D and IT wages of 90 million: 90 / 1,500 = 6 points, and 27 + 6 + 5 = 38, short of 40.
- **A light truck at 44%.** The same figures as a light truck of 8704.21.01, whose engine plant sells it 6,440 in place
  of 5,600: 6,440 + 1,400 + 560 = 8,400, and 8,400 / 28,000 = 30 points, exactly the light truck's minimum. Then
  30 + 9 + 5 = 44: enough for a car (40) but not for a light truck (45). Technology and assembly are capped at 10 and
  5, so a light truck needs at least 30 points of high-wage purchases whatever else it does.

Each threshold is read from the dbt seed `warehouse/seeds/automotive_thresholds.csv` through SQL in the SQLite book,
and each row quotes the stored Appendix word for word; a core part is found in Table A.1 (the seed
`automotive_core_parts.csv`, 17 rows) by its first six digits. A part not in Table A.1 is refused, and a battery of
8507.60 that propels the vehicle is left out of the 75% (Article 3.3 excepts it; its own rule decides). A test whose
figures are blank is "not tested", and the vehicle is then "not shown to meet" the Appendix.

**In the workbook and the brief.** The origin workbook gains an Automotive sheet. The vehicle type, the producer's
figures and the thresholds are named inputs; the thresholds that differ for a light truck are formulas, for example
`IF(Vehicle_type="light truck",0.45,0.4)`. Each test is a formula: `RVC_met` compares `RVC_net_cost` of the Origin check
sheet with 75%; `Core_parts_met` is 1 when no part is below 75% or when `Super_core_RVC` is at least 75%;
`Steel_aluminum_met` needs both shares at 70% or more; `LVC_met` adds `Material_points`, `MIN(technology share, 10%)`
and the assembly credit, and counts a purchase only when its wage is at least `High_wage_rate`. Type "passenger
vehicle" into the light truck's `Vehicle_type` and its 44% passes; type 32,500,000 into `Steel_originating` and it fails
again. The PowerPoint brief of the check (the page's last link) draws the four tests as a native bar chart PowerPoint
can edit, the vehicle's figure beside the figure asked, with a table of the same figures, the result and the article
behind each, and slides for the core parts and the labor value content. `tests/test_automotive_appendix.py` works the
four vehicles on the page, through the workbook's formulas and in the brief's table.

**What it does not do.** It trusts the producer's figures: it does not trace a supplier's certificate or check a
plant's wage. It does not apply the change of heading of Article 2, the parts of Tables B to G, heavy trucks, the
averaging periods of Articles 5, 6.2 and 7.5, the transition rules of Article 8, or the 85% transaction value
option for a core part whose own rule has one. The thresholds are those from January 1, 2023 on.

## 9. US stocks: an event study

Question: did an industry move differently from its usual link to the market when a tariff action was signed?

1. Fit industry return = a + b x market return on 120 trading days that end 10 days before the event.
2. Abnormal return = actual return minus a + b x market, added over the signing day and the next trading day.
3. Average over events and divide by its standard error. That is t.

In this signing window, an action within a day of an earlier one is left out, so no two windows share a day. A
weekend signing moves to Monday. Documents that raised some duties and cut others on one day are left out, with the
reason. A second window looks before signing (below).

**Is it luck?** A p-value is the chance of a result at least this far from zero when there is no effect.

| Test | Looks at | Right when | Weak when |
|---|---|---|---|
| t test | the average | returns are near normal | one extreme day moves the average |
| signed-rank test | the order of the sizes | there are extreme days | events are few |
| sign test | ups and downs only | nothing else can be assumed | almost always the weakest on normal returns |

The benchmark shows this on synthetic events: the t test finds most effects when the spread is normal, and the rank test
when it is heavy-tailed. With 24 averages per window and two windows (48 in all), about two pass 5% by luck, so the
p-values are also corrected, over all 48 at once.
**Benjamini-Hochberg** limits the expected share of false finds. **Holm** limits the chance of even one. After either
correction nothing is left. A t of 1.84 on 9 events sounds like a find, but with 8 degrees of freedom its p is 0.10.

### Before signing, and why events that share days make a t test too sure

Many 2025 and 2026 actions were announced or leaked before they were signed, so the market may have moved before
the signing window opens. A second window takes the **10 trading days ending the day before signing**. Where a
stored document dates an earlier public announcement, the window ends the day before that instead (five actions; a
test checks that each quote is in its stored document word for word):

| Action | Signed | Window ends before | What the stored document says |
|---|---|---|---|
| UK deal implemented | 2025-06-16 | 2025-05-08 | "On May 8, 2025, United Kingdom Prime Minister Keir Starmer and I announced the General Terms..." |
| Japan deal implemented | 2025-09-04 | 2025-07-22 | "On July 22, 2025, I announced a framework agreement..." |
| China truce: lower rates kept | 2025-11-04 | 2025-10-30 | "Following my meeting with President Xi Jinping ... on October 30, 2025 ... reached a historic and monumental deal" |
| 25 percent on Brazil under Section 301 | 2026-07-15 | 2026-06-04 | USTR's notice proposing the tariffs, published that day (2026-11158) |
| Section 301 duties on 60 economies | 2026-07-23 | 2026-06-05 | USTR's notice proposing 10% and 12.5%, published that day (2026-11296) |

The 10 days are exactly the gap between the 120 fitting days and the event, so the usual link to the market is the
same as for the signing window. Every action is kept here, and actions up to two weeks apart then **share days**.

**Why sharing days matters, in plain words.** The t test divides the average by its standard error, and that error
assumes each action is a fresh, independent reading. Two actions whose windows share eight days are not: on those
eight days both carry the same industry return, so if health stocks jumped that week, both actions "see" the jump.
The t test counts that one jump twice and believes it has more evidence than it has. The error bar comes out too
narrow and t too large.

Two tests allow for it:

1. **Calendar-time portfolio.** On each trading day inside at least one window, take the average abnormal return of
   the actions live that day. A day shared by three actions enters once. Then test the mean of that daily series
   with its own day-to-day spread (T days, T - 1 degrees of freedom).
2. **Adjusted t.** Keep the t test, but add the covariance of every pair that shares days to the variance of the
   average. If an action's 10-day return has spread s squared, one day carries s squared / 10 of it, and two actions
   that share k days move together by k x s squared / 10:

       variance of the average = s^2 / n^2 x (n + sum over every ordered pair of shared days / 10)

   With no shared days it is the ordinary t test, which is why the signing window's adjusted t equals its t.

Shared days are counted twice: by numpy and by a SQL query over a table with one row per action and day of its
window (`tariffatlas/sql/shared_event_days.sql`, a self-join on the day). The refresh stops unless the two agree
exactly, and a test reruns both on the stored windows.

**One industry worked out: health and drugs before actions that eased duties.** Nine actions. Their 10-day abnormal
returns, in points: 5.057, 5.840, -5.222, -1.720, -1.360, -0.646, 6.612, 6.408 and 1.906. Average 1.875, spread
(sample variance) s squared = 18.62, so the ordinary standard error is sqrt(18.62 / 9) = 1.438 and t = 1.30 (p 0.229
with 8 degrees of freedom).

Four pairs share days. The offset for car makers' parts (window 14 to 28 April 2025), the UK deal (announced 8 May,
window 24 April to 7 May) and the China cut (signed 12 May, window 28 April to 9 May) overlap: 3, 1 and 8 days. The
food and Brazilian farm exemptions of 14 and 20 November 2025 share 6. That is 18 shared days, 36 counting each pair
both ways, and 36 / 10 = 3.6:

    variance of the average = 18.62 / 81 x (9 + 3.6) = 2.896,  standard error 1.702,  adjusted t = 1.875 / 1.702 = 1.10

The error bar widens by sqrt(12.6 / 9) = 1.18, and p rises from 0.229 to 0.303. The calendar-time portfolio has
73 trading days, not 90, because 17 event-days repeat a day already counted (18 shared pair-days, less one because
28 April is in three windows). Its average is 0.174 points a day, with t = 1.54 on 72 degrees of freedom (p 0.128).
Its t is not smaller here: it weighs each day once, and its error comes from 73 daily readings rather than 9 sums, so
the two tests can move in different directions. Neither is below 5%, and with 48 averages (12 industries, two
directions, two windows) none survives Holm's or Benjamini-Hochberg's correction.

`tests/test_shared_days.py` builds three actions with two shared days by hand and checks the shared-day count, the
calendar-time average and the adjusted t to 1e-9, and checks this example from the stored figures.

### Placebo dates: what luck looks like here

The tests above lean on theory (a t distribution, or symmetry). A placebo study asks the data instead: run the same
study on days when nothing was signed, many times, and see how often results like the real ones turn up.

1. Candidate days: every trading day from 2016 on whose two-day window shares no day with the window of any listed
   or left-out tariff document, and that has its 120 days of fitting history.
2. One run: draw 17 days for "raise" and 9 for "ease" (as many separate windows as the real study used; two of the
   27 actions share a window), never overlapping each other, and compute the same 24 averages and t tests.
3. Repeat 2,000 times with a fixed seed, so a refresh on the same returns stores the same figures.
4. Empirical p of a real figure: the share of runs at least as far out on the same side, doubled (two-sided).

A tiny example by hand. Four ordinary days have abnormal returns 1, -1, 2 and 0, and each run takes two. The six
possible pairs average 0, 1.5, 0.5, 0.5, -0.5 and 1. A real average of 1.2 has one pair at or above it (1.5) and five
at or below, so the empirical p is 2 x 1/6 = 0.33: luck alone gets this far one time in three.

The real example: after actions that raised duties, cars and other durables averaged -1.66 points. In the 2,000
placebo runs the middle 95% of the same average ran from -1.07 to 1.17, and only 2 runs were at or below -1.66:
2 / 2,000 = 0.001, doubled 0.002. After Holm's correction for the 48 averages of both windows it is 0.096 (it was
0.048 when only the 24 of the signing window were tested). Its t of -1.49 is
ordinary among placebo t statistics (empirical p 0.128). The two readings disagree because tariff days were stormy:
car shares swung by up to 9 points either way, more than on calm days, so the average of 17 such days lands far out.
The t divides by those events' own spread and finds no steady lean. Read together, the placebo says the tariff days
were unusual in size, not that an industry reliably went one way.

How often does luck look like a find? In 61.1% of the placebo runs at least one of the 24 averages passed 5% by the
t test, and 1.06 did on average, close to the one in 20 times 24 = 1.2 that theory predicts. The real study had none.

### Placebo days matched to the market move

Were tariff days simply days when the whole market was stormy? If so, the first placebo compares stormy days with
mostly calm ones, and a large average says only "it was a stormy day". The second placebo design removes that.

1. A day's market move is the market return (the French market factor) over its two-day window, with the sign
   dropped: a day when the market fell 2% counts as stormy as one when it rose 2%.
2. The 2,639 candidate days are sorted by their move and cut into ten groups of about equal size (deciles).
3. Each real tariff day is put in the decile its own move falls in. In a run, each tariff day gets one placebo day
   drawn from the candidates of its decile. The windows still never touch an event window or each other, and the
   seed and the 2,000 runs are the same as before.

A four-day example by hand, with two groups (calm and stormy) instead of ten. Four candidate days:

| Day | Market move | Group | Abnormal return |
|---|---|---|---|
| A | 0.2 | calm | 0.2 |
| B | 0.4 | calm | -0.2 |
| C | 1.5 | stormy | 2.0 |
| D | 2.1 | stormy | -1.6 |

The real study has two tariff days, one calm and one stormy, with an average abnormal return of 1.0.

- Any two days (the first design): the six pairs average 0 (A, B), 1.1 (A, C), -0.7 (A, D), 0.9 (B, C), -0.9 (B, D)
  and 0.2 (C, D). One of six is at or above 1.0, so p = 2 x 1/6 = 0.33.
- Matched: the calm tariff day takes A or B, the stormy one C or D. Four pairs average 1.1, -0.7, 0.9 and -0.9. One
  of four is at or above 1.0, so p = 2 x 1/4 = 0.50.

Next to equally stormy days, 1.0 is less unusual: the matched p is larger. `tests/test_placebo.py` checks this
example, and also checks on a made-up return series that every matched day falls in its event's decile.

What it found here: the tariff days were not stormy for the market as a whole. Of the 26 days, 3 fell in the two
stormiest deciles, where 5.2 would be expected by chance. So matching changes little. The same three averages are
below 5% against the matched placebo: telecom after duties were raised (p 0.002, 0.094 after Holm over 48), cars and
other durables (0.004, 0.184 after Holm) and non-durables (0.016). None is below 5% against the matched t, and 60.9% of
matched runs found at least one average below 5% by the t test. The large averages therefore came from how those
industries moved on tariff days, not from a stormy market.

### Placebo days matched to each industry's own volatility

The three designs ask three questions about the same real averages:

| Design | Placebo days drawn from | Question it answers |
|---|---|---|
| Any ordinary day | every candidate day | Were tariff-day moves larger than on a random day without tariff news? |
| Matched to the market move | days whose market move was in the same tenth | Were they larger than on days when the whole market moved as much? |
| Matched to each industry's own volatility | for each industry, days after weeks as stormy for that industry | Were tariff days unusual for that industry? |

The third is the one the event study really claims. Some industries are stormier than others, and an industry has
calm months and wild months. If car shares had been swinging hard for weeks before a tariff action, a big move on the
day says little: it may be the same storm going on.

1. For each day and each industry, the measure is the standard deviation of the industry's daily returns over the 60
   trading days ending 11 days before the window. It stops where the event study's fitting period stops, so the
   event itself never feeds it.
2. Each industry's 2,639 candidate days are cut into ten deciles by that industry's own measure. Cars and
   utilities get different cut points (cars' are higher).
3. Each tariff day goes into the decile its measure falls in, for that industry. In a run, each industry draws its own
   placebo days, one from each tariff day's decile. Cars and utilities draw different days in the same run. The
   seed, the 2,000 runs and the rule that windows never touch an event window or each other are unchanged.
4. Because each industry has its own draws, the stored figures (percentiles, the empirical p of the average and
   of its t, and how many averages passed 5% in each run) sit per industry under `volatility_matched`.

The measure is computed twice, by numpy and by the SQL query `tariffatlas/sql/pre_event_volatility.sql` (a window
function over a table of daily returns, run in SQLite). The refresh stops if the two differ by more than 1e-9 on
any day.

An example by hand, for one industry and two groups instead of ten. Car shares, four candidate days:

| Day | Cars' volatility in the 60 days before | Group | Cars' abnormal return |
|---|---|---|---|
| A | 0.8 | calm | 0.3 |
| B | 1.0 | calm | -0.5 |
| C | 2.1 | stormy | 2.4 |
| D | 2.6 | stormy | -2.2 |

The tariff day came after stormy weeks for cars (volatility 2.3), and cars' abnormal return was 2.0.

- Any day: the four placebo returns are 0.3, -0.5, 2.4 and -2.2. One of four is at or above 2.0, so p = 2 x 1/4 =
  0.50.
- Matched to cars' own volatility: only C and D are allowed, with 2.4 and -2.2. One of two is at or above 2.0, so
  p = 2 x 1/2 = 1.0. After weeks that stormy, a 2-point move is what cars do anyway.

For utilities the same day might fall in their calm group, and a 2-point move would then be compared only with
utilities' calm days, where it would stand out. `tests/test_placebo.py` checks this example, and on 300 made-up
days with two industries, one twice as volatile as the other, checks the deciles and that every drawn day lies in
its event's decile for that industry.

What it found here: tariff days often came after stormy weeks for the industry. Of the 312 pairs of an industry and
a tariff day, 70 fell in the industry's two stormiest deciles and 16 in its two calmest (about 62 each if tariff
days were ordinary); none fell in a calmest decile. Cars and other durables are the clearest case: 7 of the 17
"raise" days fell in its two stormiest deciles. Against days that stormy for cars, the middle 95% of placebo
averages widens from -1.07 to 1.17 (any day) to -1.43 to 1.49, and cars' -1.66 has p 0.023 instead of 0.002 (Holm
1 instead of 0.096). Telecom (0.008) and non-durables (0.014) stay below 5%, but after Holm's correction no
signing-window average is left. None is below 5% against the volatility-matched t, and 67.3%
of these runs found at least one average below 5% by the t test. So part of the large averages was the industries'
own stormy weeks before tariff days.

### The pre-event window on placebo days

The three designs are run again on the 10-day window before signing, with their own candidate days: 2,368 days from
2016 on whose 10-day window touches no day from ten days before any action's announcement or signing to the day after
its signing. Each run draws 18 "raise" and 9 "ease" days, as the real pre-event study has. Because the real windows
share days, the placebo windows are allowed to share days too (a run only never draws the same day twice).

But random days do not bunch the way tariff actions did. The real "raise" windows share 51 days and the "ease"
windows 18; an average placebo run shares 5.7 and 1.3 (any day), 5.5 and 1.3 (matched to the market move) and 8.5
and 1.7 (matched to each industry's volatility). A set of windows that shares fewer days has a less variable
average, so the placebo spread is too narrow for this window and its p-values are too small. That shows in the one
place it matters: health and drugs before actions that eased duties (average 1.88, the worked example above) has a
placebo p of 0.005 against any day and 0.001 against both matched designs, 0.048 after Holm, the only average of
the 48 below 5% after Holm in any design. Yet three of its windows sit in the same three weeks of April and May
2025, its p against the placebo t is 0.150 to 0.187, and the two tests that allow for shared days give 0.128
(calendar time) and 0.303 (adjusted t). The honest reading is that it is one stretch of health-stock gains counted
up to three times, not a pattern.

### Moving the real windows together: a fairer placebo for the pre-event window

**Why it is fairer, in plain words.** A placebo test asks: "if nothing special had happened, how far would an
average like this one land by chance?" To answer it, the placebo averages must be built like the real one in every
way except the news. The real pre-event windows are not built like random days. Tariff actions came in bursts (three
actions that eased duties fall in the same three weeks of April and May 2025), so their ten-day windows overlap, and
the same trading day is counted in two or three windows at once. One good or bad day for an industry then pushes
several of its window returns the same way, and the average swings more than an average of separate days would.
Drawing placebo days one by one loses that: random days rarely bunch, so the placebo averages swing less, the real
average looks more unusual than it is, and the p-value comes out too small. Think of judging a student's test score
against classmates who each answered 27 different questions, when the student answered 27 questions of which several
were the same question asked twice: one lucky guess counts double for the student only.

The fourth design keeps the bunching. Each run takes the whole real calendar of pre-event windows, the 18 "raise"
and the 9 "ease" windows together, and slides it back in time by one number of trading days. Every window moves by
the same amount, so two windows that were three days apart are still three days apart, and every run shares exactly
the days the real set shares: 51 among the "raise" windows and 18 among the "ease" windows, in every one of the
2,000 runs (against 5.7 and 1.3 in an average run of the first design). The only thing that changes is the news:
the moved windows hold none of it.

**Which offsets are allowed.** An offset is allowed when every moved window is a candidate window of the pre-event
placebo above: from 2016 on, with the 120 trading days of the market-model fit before it, returns for every industry, and touching no
day from ten days before any listed or left-out action's announcement or signing to the day after its signing (so
no moved window touches a real one). In the stored data that leaves 1,892 offsets, from 393 to 2,284 trading days
back; none moves forward (see "Moving the windows on" below). Each run
draws one with the same seed as the other designs; 1,216 different offsets came up in the 2,000 runs. For every
allowed offset the refresh counts the shared days of the moved windows twice, with numpy and with
`tariffatlas/sql/shared_event_days.sql` (one window name per offset), and stops unless both give the real count.

**A three-event example, by hand** (`tests/test_placebo.py`). Trading days 0 to 22 and a two-day window, the two
days before each event. Three real events fall on days 10, 11 and 14, with windows {8, 9}, {9, 10} and {12, 13}:
the first two share day 9, so the real set shares 1 day. A candidate window touches none of days 8 to 13 and lies in
the data, so it starts on days 2 to 8 or 16 to 22. An offset k is allowed when 10 + k, 11 + k and 14 + k are all
candidates:

- moving back, 14 + k must be at most 8 and 10 + k at least 2, so k = -8, -7 or -6;
- moving on, 10 + k must be at least 16 and 14 + k at most 22, so k = 6, 7 or 8;
- no offset puts the set astride the real windows (10 + k at most 8 and 14 + k at least 16 at once is impossible).

One industry's abnormal returns on the candidate days are

| Day | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 16 | 17 | 18 | 19 | 20 | 21 | 22 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Abnormal return | 0.1 | -0.3 | 0.4 | 0.0 | 0.2 | 0.2 | 0.2 | 0.6 | 0.5 | -0.5 | 0.3 | 0.1 | 0.9 | 1.7 |

Under k = 7 the events move to days 17, 18 and 21, and the average is (0.5 - 0.5 + 0.9) / 3 = 0.3; the windows
{15, 16} and {16, 17} still share one day. The six averages are 0.0 (k = -8), 0.1 (-7), 0.2 (-6), 0.4 (6),
0.3 (7) and 0.5 (8). A real average of 0.45 has one of the six (0.5) at or above it, so its empirical p is
2 x 1/6 = 0.33. The test draws 6,000 runs and finds each offset about a sixth of the time, each run's average equal
to its offset's, and an empirical p within 0.03 of 1/3.

**What it changed.** With the bunching kept, luck alone passes 5% more often: at least one of the 24 pre-event
averages of the 12 passed by the t test in 80.2% of shifted runs, against 64.4% with days drawn one by one (1.91
per run on average, against 1.14). That is the dependence the first design threw away. The spread of the placebo
averages widens: for health and drugs before actions that eased duties (average 1.88), the 2.5% to 97.5% range goes
from -1.47 to 1.29 points to -1.62 to 1.53, its empirical p from 0.005 to 0.013 and its p against the placebo t
from 0.187 to 0.315. After Holm or Benjamini-Hochberg over the 24 pre-event averages it is 0.312. Below 5% against
the placebo averages, before correction:

| Pre-event averages | Any ordinary day | Shifted together |
|---|---|---|
| 12 industries (24 averages) | 1 | 1 |
| 49 industries (98 averages) | 7 | 4 |
| 49 industries, against the placebo t | 3 | 2 |

None of either set passes after Holm or Benjamini-Hochberg in the shifted design. In the 49, laboratory equipment,
tobacco and medical equipment drop out (p 0.029, 0.041 and 0.043 against any day; 0.065, 0.061 and 0.065 shifted); drugs, gold, agriculture and
clothing stay below 5% before correction. The page shows the shifted percentiles and p-values beside the other three
designs in the pre-event tables, and both CSV files carry them (`shifted`, `shifted_t`, `shifted_holm` and
`shifted_bh` in the tests file; the design "the real windows shifted together by one offset" in the placebo file).

A limit: there are only 1,892 different moved sets, and neighbouring offsets overlap almost entirely, so the 2,000
runs hold less independent information than 2,000 random draws would. The finest p-value step is still 0.001, but
nearby runs agree with one another, which a reader should keep in mind for p-values near 0.05.

### Moving the windows on: placebo weeks after the actions

**A placebo test in plain words.** Suppose a coin landed heads 8 times in 10 and you want to know whether it is
bent. You could look up a formula, or you could toss a coin you know is fair, ten times, again and again, and see how
often it lands heads 8 times or more. A placebo test does the second. The "fair coin" is the same study run on weeks
with no tariff news: if averages as large as the real ones turn up often there, the real ones prove nothing. The
test is only as good as its fair coin, so the placebo weeks must be like the real ones in every way except the news.

Moving the real windows back keeps their bunching, but puts every placebo week in the years before the actions,
from December 2015 to January 2025, when the market had no tariff war to price and may have moved differently. Moving them on, into the
months after the actions, would compare the real weeks with ordinary weeks of the same market. So the shifted design
now has two sides, each with the same rule (every moved window a candidate window: inside the data and clear of
every real one):

- moved back (`shifted`, k below 0), the design above;
- moved on (`shifted_forward`, k above 0), where the whole moved set still fits: the last moved window must end on
  or before the last day of the returns.

Each side is its own Airflow task (`placebo_shifted` and `placebo_shifted_forward`) with its own 2,000 runs from the
same seed, and the stored file says how many runs came from each side (`shifted_draws`). A side no offset fits
draws no runs and says which offset came closest.

**Checked in SQL as well.** For every offset of a side, `tariffatlas/sql/moved_window_days.sql` takes a table of the
moved windows' days, a table of the blocked days and the position of the data's last day, and counts the moved days
that fall on a blocked day and those past the end. numpy counts the same; the refresh stops unless the two agree
and both are 0. The shared days of every forward offset are counted by `sql/shared_event_days.sql` and numpy as for
the backward ones.

**The three-event example again, moved on** (`tests/test_placebo.py`). The real windows are {8, 9}, {9, 10} and
{12, 13}, and the data end on day 22.

| Offset k | Moved windows | Day on a real window | Day past 22 | Allowed |
|---|---|---|---|---|
| 5 | {13, 14}, {14, 15}, {17, 18} | 1 (day 13) | 0 | no |
| 6 | {14, 15}, {15, 16}, {18, 19} | 0 | 0 | yes |
| 7 | {15, 16}, {16, 17}, {19, 20} | 0 | 0 | yes |
| 8 | {16, 17}, {17, 18}, {20, 21} | 0 | 0 | yes |
| 9 | {17, 18}, {18, 19}, {21, 22} | 0 | 0 | no: the last event would be day 23, which the data do not have |
| 10 | {18, 19}, {19, 20}, {22, 23} | 0 | 1 (day 23) | no |

So only k = 6, 7 and 8 move on, the SQL query and numpy give the same counts for k = 1 to 10, and the moved windows of
6, 7 and 8 still share one day, as the real ones do. Their averages are 0.4, 0.3 and 0.5.

**Placebo averages beyond the real one.** For each real average the page shows, per side, the share of that side's
placebo averages at least as far from zero on the same side: at or above a real rise, at or below a real fall. In
the example the real 0.45 has one of the three forward averages beyond it (0.5): one third. Moved back (0.0, 0.1
and 0.2) none is. With no effect, a real average is just another draw; where the placebo averages center on zero its
share is spread evenly from 0% to about 50% (it is counted on its own side only), so the mean over many averages is
about 25%, and about one average in 40 has under 2.5% beyond it by chance.

**What it found.** Moved back, the mean share of placebo averages beyond the real one is 29.5% over the 12's 24
pre-event averages and 24.3% over the 49's 98, close to the 25% that chance gives. 1 of the 24 and 4 of the 98 have
under 2.5% beyond them, against about 0.6 and 2.5 by chance; these are the averages below 5% in the table above.
Moved on, no offset fits yet. The real windows end the day before actions or announcements dated from 3 February
2025 to 13 August 2026, and only 56 trading days of returns follow the last window (to 30 October 2026). Moving 27
windows that are spread over a year and a half by 1 to 55 days lands many of them on other real windows: the best of
those 55 offsets (38 days on) still puts 19 of the 27 windows on or next to a real one. So the forward task draws no
runs on the stored data, for both sets, and the page says so; its draws will start once the returns run far enough
past the last action with no new action in between, which, since the whole set must fit, takes more than the span of
the actions themselves (383 trading days from the first to the last). Until then the averages are compared only
with weeks of December 2015 to January 2025.

### Moving the groups on apart (`grouped_forward`)

The whole set needs 383 trading days after the actions to move on, but it does not have to move as one piece to keep
its bunching. What makes the shifted design fair is that its windows share exactly the days the real ones share; the
weeks or months between windows that share nothing do not matter. So a fifth design cuts the real windows into
**groups**: windows that share a day, directly or through a chain of windows each sharing a day with the next, are one
group, whatever their direction. Windows of different groups share no day. Each group then moves on by its own number
of trading days, drawn with the seed from the offsets that keep every one of its windows a candidate window (clear of
every real window and inside the data), and a draw is kept only if no two moved groups share a day. A draw that
breaks the rule is thrown away whole and drawn again, so every allowed combination is equally likely.

**The three-event example, group by group** (`tests/test_placebo.py`). The real windows are {8, 9}, {9, 10} and
{12, 13} in days 0 to 22, and the candidate positions after them are 16 to 22. The first two windows share day 9, so
they are group A (events on days 10 and 11); the third shares nothing, so it is group B (event on day 14).

- A moved by kA needs 10 + kA and 11 + kA among 16 to 22: kA = 6 to 11.
- B moved by kB needs 14 + kB among 16 to 22: kB = 2 to 8.

That makes 6 x 7 = 42 pairs. Moved, A covers days 8 + kA to 10 + kA and B days 12 + kB to 13 + kB, so they share a day
exactly when kA - 5 <= kB <= kA - 2. Taking those out:

| kA | kB that clash | kB allowed |
|---|---|---|
| 6 | 2, 3, 4 | 5, 6, 7, 8 |
| 7 | 2 to 5 | 6, 7, 8 |
| 8 | 3 to 6 | 2, 7, 8 |
| 9 | 4 to 7 | 2, 3, 8 |
| 10 | 5 to 8 | 2, 3, 4 |
| 11 | 6, 7, 8 | 2, 3, 4, 5 |

20 pairs, and the code lists the same 20. The whole set moved together allowed only 3 offsets on (6, 7 and 8, the
pairs where kA = kB); moving the groups apart allows 20, because the groups can fill the room separately. In the pair
(8, 2) the groups even swap places: B lands on 16 (window {14, 15}) and A on 18 and 19 (windows {16, 17} and
{17, 18}), still sharing one day between them. The pair (8, 3) is refused: B's window {15, 16} would share day 16 with
A's first window.

**Why this is still a fair comparison.** The spread of an average of event windows depends on two things: how many
windows it averages and how many days they share. With the adjusted t of the event study (each day's abnormal return
has variance s^2 / L, here L = 2 days, and two windows that share a day share that day's return):

    var(average of 3 windows) = s^2 / 9 x (3 + 2 x shared days / 2)

| How the placebo windows are drawn | Shared days | Variance of the average |
|---|---|---|
| The real windows | 1 | 4/9 s^2 |
| Whole set moved by one offset | 1 | 4/9 s^2 |
| Each group moved by its own offset, groups apart | 1 | 4/9 s^2 |
| Each window drawn one by one (they rarely touch) | usually 0 | 3/9 s^2: too narrow, p-values too small |
| Groups moved with no rule, as in the refused (8, 3) | 2 | 5/9 s^2: too wide, p-values too large |

So keeping the groups apart is exactly what keeps the comparison fair: every kept draw has the real 1 shared day,
no more and no fewer. What is given up is only the spacing between groups (in the example, B was 3 days after A and
may land before it), and windows that share no day carry no shared return whatever the gap between them. The
caveat is the one every placebo design carries: the weeks the groups land on must be ordinary apart from the news.

**Checked in SQL by group.** `sql/moved_window_days.sql` now has a column for the group: for every group and every
offset it allows, it counts the moved days that fall on a real window or past the data's end, and numpy counts the
same (both must find none). `sql/shared_event_days.sql` now counts, beside the total, the shared days within groups and
between groups; for every kept draw the two must agree with numpy, the days within groups must equal the real count
and the days between groups must be 0, or the refresh stops. In the example, the 6 + 7 = 13 group offsets and every
kept draw pass; the refused (8, 3) would show 1 day within and 1 between.

**Room.** Since moved groups share no day, the draw needs at least as many free days as the groups cover between them
(each group from the first day of its first window to the last day of its last). In the example the groups cover
3 + 2 = 5 days, and the candidate windows after the real ones (events on days 16 to 22) cover days 14 to 21, 8 days:
room enough. Cut the example's data at day 18 and only days 14 to 17 are free, 4 days for 5 needed: no draw fits,
and indeed all 6 pairs left (kA 6 or 7, kB 2, 3 or 4) clash.

**What it found.** The 27 real pre-event windows (18 "raise", 9 "ease") form 14 groups of 1 to 4 windows, which allow
39 to 93 offsets each. Moved apart, they cover 196 trading days between them (the days the real windows cover). After
the first real window, candidate windows can cover only 147: stretches of 12, 24, 13, 17 and 28 days between real
windows, and 53 after the last one (to 29 October 2026, the window of an event on the last day of the returns, 30
October, ending the day before). So no draw fits yet, for either set: the groups need 49 days more than are free.
The task still runs on every refresh and stores the closest of its 10,000 tries, which leaves 8 of the 14 groups
sharing a day with another. More returns help: each trading day after 30 October 2026 with no new action adds one
free day, so draws can fit after about 49 more trading days (if the groups then pack into the stretches, which the
tries will show), against more than 327 more for the whole set.

### Twelve industries or 49, and why more industries means stricter corrections

The French library sorts the same US firms, by their SIC code, into 12 broad industries or 49 narrow ones. The 12
pool very different goods: steel works, fabricated metal and machinery all sit in "Manufacturing", together with
paper, textiles and much else. A duty on one product can then be averaged away. The US stocks page and its CSV
files take either set (`/markets?industries=49`, `/export/event-tests.csv?industries=49`,
`/export/events.csv?industries=49`); the study is the same, with the same 27 actions, windows, market and fitting
period, and the stored results sit in `data/markets/event_study_49.json` and `placebo_49.json`.

**One abnormal return of the 49, by hand: steel works when steel duties were restored and raised.** The
proclamation was signed on Monday 10 February 2025, so the window is 10 and 11 February. The market model fitted on
the 120 trading days from 2 August 2024 to 24 January 2025 gives an intercept of -0.1804 points a day and a beta
of 1.2604: on an ordinary day steel works move 1.26 points for each point of the market. Then

| Day | Steel works' return | Market return | Expected: -0.1804 + 1.2604 x market | Abnormal |
|---|---|---|---|---|
| 10 Feb 2025 | 4.22 | 0.68 | 0.6767 | 3.5433 |
| 11 Feb 2025 | 0.07 | -0.13 | -0.3442 | 0.4142 |
| Window | | | | **3.9575** |

The stored figure is 3.958 points (t 1.81). The 12 industries' "Manufacturing" moved 0.398 points the same two
days (t 0.50): steel's gain was diluted by the industries around it. Car makers (automobiles and trucks, which buy
steel) fell 9.357. `tests/test_industries_49.py` checks this table against the stored file, and, where the
returns are in the cache, the intercept, beta and the four returns against the library's files.

**The price: four times as many tests.** Each average is tested at 5%, so about one in twenty passes by luck. The
12 industries give 48 averages (12 x 2 directions x 2 windows), about 2.4 lucky passes; the 49 give 196, about 9.8.
The placebo runs show it: on random days, at least one of the 98 signing-window averages of the 49 passed 5% in
97.2% of runs (4.31 per run on average), against 61.1% of runs and 1.06 per run for the 24 of the 12. The real
study had 6 such averages in the 49, and 27.5% of placebo runs had as many or more: no more than luck gives.

So the corrections must be stricter, and they are run over every average of the set shown, 196 in the 49:

- **Holm** sorts the p-values from smallest up and multiplies the smallest by the number of tests, the next by one
  fewer, and so on (never letting a later one fall below an earlier one). It keeps the chance of even one false
  find under 5%.
- **Benjamini-Hochberg** multiplies the p-value of rank k by (number of tests / k). It keeps the expected share of
  false finds among those called significant under 5%, so it is less strict.

Two of the 49's averages show what that does:

| Average | p | Rank among 196 | Holm, 196 tests | Benjamini-Hochberg, 196 tests | The same p among 48 |
|---|---|---|---|---|---|
| Healthcare after actions that raised duties, signing window (17 actions, average 0.982, t 5.14) | 0.0000991 | 1 | 196 x 0.0000991 = 0.019 | 0.019 | Holm 48 x 0.0000991 = 0.0048 |
| Steel works in the 10 days before actions that eased duties (9 actions, average 2.507, t 3.45) | 0.0087 | 4 | (196 - 3) x 0.0087 = 1.68, so 1 | 0.0087 x 196 / 4 = 0.427 | BH 0.0087 x 48 / 4 = 0.105 |

Healthcare (hospitals, clinics and other health services, which the 12 put in "Health and drugs" together with
drug makers) is the one average of the 196 left below 5% after either correction by the t test. Drug makers fell
(-0.286) as healthcare rose, so the 12's "Health and drugs" averaged -0.016: the move was averaged away. It is
worth a look, not a finding: against placebo days its average has p 0.004, but 0.772 after Holm over the 196, and
the calendar-time test gives 0.008 before correction. Steel works before eased duties, which looks striking alone
(t 3.45), is ordinary once the 196 are counted. Splitting industries finds where a duty lands only if the effect is
large enough to clear a bar 196 tests high.

### The refresh as an Airflow DAG

`airflow/dags/refresh_markets.py` runs the refresh of both sets in the Airflow image of part 13:

    fetch -> events -> placebo_any, placebo_matched, placebo_volatility_matched, placebo_shifted,
                       placebo_shifted_forward, placebo_grouped_forward (at once) -> check

- `fetch` downloads the factors file and both industry files into the cache (`.cache/french`, a named volume in
  docker compose). It is the only task that calls the library, so it alone retries (3 times, waiting 1, 2 and 4
  minutes) and it runs in a one-slot pool, `french`, so two runs never download at once.
- `events` computes both event studies from the cache.
- The five placebo designs run as six parallel tasks, the fourth once per side. They can, because each starts its
  own random generator from the same seed, so run apart or one after another they give the same figures; a test
  checks this. Each keeps its part in the cache. The fourth, `placebo_shifted` (moved back) and
  `placebo_shifted_forward` (moved on), runs on the pre-event window only and stops unless numpy and the SQL queries
  give every allowed offset of its side the real shared-day count and no moved day on a real window or past the end.
  The fifth, `placebo_grouped_forward` (each group of windows that share days moved on by its own offset), also runs
  on the pre-event window only and stops unless numpy and the SQL queries agree on the moved days of every group and
  offset and on the shared days within and between groups of every kept draw.
- `check` counts the shared days of every stored window of both sets with `tariffatlas/sql/shared_event_days.sql`
  and with numpy. Only if the two agree exactly does it write `placebo.json` and `placebo_49.json` from the six
  parts.

`python scripts/refresh.py events placebo` runs the same steps of `tariffatlas/market_refresh.py` in order without
Airflow. `tests/test_markets_dag.py` loads the DAG, checks the task order, the retries and the pool, and runs it once
over a fake fetcher (made-up returns in the library's layout) whose first download is refused, so `fetch` takes two
tries.

The figures come from `python scripts/refresh.py events placebo` (which downloads the returns into the ignored
`.cache/french`) and are printed by `python scripts/results.py`.

The exposure table on each country page is separate. It spreads the scenario's dollars over industries (dearer
imports, rivals' lost sales, lost exports) and makes no claim about share prices.

## 10. The chatbot

There is no language model. Steps:

1. Refuse investment questions.
2. Find one or two countries, a product group, a direction (their duty on us, or ours on them) and words like
   "proposed". Three or more countries are refused.
3. If those are found, look the figure up and print it with its source.
   A question about drawback on an action's duties gets that action's drawback rule, quoted from its document.
4. Otherwise search the stored passages with BM25. Rare words count more, repeats count less each time, and long
   passages are marked down.
5. If the best passage has under 55% of the question's weighted words, say the sources do not answer it.

It quotes sentences. It can miss a question whose words differ from the documents' words.

In the code, step 2 is `question.py`, step 3 builds its lines in `answers.py`, and `chat.py` tries the lookups in a
fixed order (drawback, proposals, rates, a named tariff action) before falling back to the search. A question with
"proposed" in it never gets a rate answer: if no proposal names the country, the search looks only at proposals.

### Two countries in one question

A buyer choosing between two suppliers asks "Is China's duty on machinery higher than Vietnam's?" or "Compare
Mexico and Canada on steel". Until December 2026 the box read only the first country and silently answered for it.

**Reading.** `question.py` now lists every country the question names, in order, each once. A country is found by
its stored name, the schedule's other names ("Türkiye", "South Korea") or the adjective ("Chinese", "Swiss"), so
"Japan vs Japanese cars" is one country, Japan, and gets the ordinary one-country answer. The United States is never
one of them: it is the other side of every rate. Three or more countries are refused politely ("ask about two of
them at a time") rather than answered for the first two.

**Answering.** Two countries get two columns, built from the same functions as the Two countries page
(`comparison.py`): for each country its live country-wide chapter 99 headings and the ordinary US rate on its goods
for the product group named (the applied trade-weighted average, or the simple one where WITS has no weighted
figure), plus the headings of a tariff action the question names (steel: section 232). If the question is about
their duty on US goods ("What do Mexico and Canada charge on US steel?"), each column has the country's rate on US
goods and on the world instead. Every line keeps its citation and its year. Above the columns one sentence sets the
two rates side by side, for example:

| Question | First | Second | Sentence |
|---|---|---|---|
| Is China's duty on machinery higher than Vietnam's? | China, Mach and Elec 1.05% | Vietnam 0.45% | China's is 0.60 points higher |
| What do Mexico and Canada charge on US steel? | Mexico, Metals 0.00% | Canada 0.73% | Canada's is 0.73 points higher |

The sentence compares only the ordinary rates, because a chapter 99 heading can add to the ordinary rate (China's
9903.05.31: 12.5 points on top) or replace it (Japan's 9903.05.49: 12.5% in total), and exemption lists decide
which goods it reaches. Those headings are listed under each country instead of being added up. If one of the two
has no figure (Taiwan has no WITS tariff averages), the sentence says so and does not compare. On the Ask page the
two columns sit side by side and stack one above the other on a phone.

**Keeping the record fair.** The 50 test questions of the box and their score were frozen in
`benchmarks/frozen/questions_2026-12-21.json` before this change: 37 of 39 answerable questions answered from an
expected source, 36 of 39 with it as the first line, 9 of 11 off-topic questions refused. `benchmarks/run.py` scores
that set again on every run, and a test fails if any of those figures or its four misses moves. (On 10 December the
first-line figure was 35; it rose to 36 as more documents were stored, before this change.) New questions, ten
about two countries and two naming three, go into `benchmarks/questions.json`, which starts with the same 50. If the
box ever answers the old misses, the frozen set shows it as a change to the old score, not as a quietly rewritten
test.

### Annexes: the part of a proclamation after the signature

**What an annex is.** A proclamation or a USTR notice has two parts. The body is the legal text: why the action is
taken, the rate, the date it starts, who is exempt, and it ends with the signature. The annexes come after it and hold
what is too long for the body: the list of HTS codes the duty covers, the products exempted, the new chapter 99
headings and US notes written into the schedule word for word. The body points to them ("articles listed in Annex
I-B"), so the body alone says *that* there is a list but not *what is on it*.

**Why the app now reads them.** It used to keep only the first 24,000 characters of each document,
to keep the files small. For 21 of the 125 documents that cut off the end, and the end is where the annexes are. Two
things went wrong because of it. A status or a list could not be quoted from an annex, and the question box could not
find what was never stored. Worse, one cut fell in the middle of a legal paragraph: the metals proclamation 2026-06960
sets four conditions on drawback, and the stored text stopped after the second, at character 23,745. The two missing
ones say the goods must come from a Trade Agreement Partner and their metal must be smelted or poured in one. So for
Chinese steel the app counted a refund of $9,290.16 (worked example E) that CBP would refuse. Now every document is
stored whole (2.4 million characters for the 125, 0.7 MB more on disk) and a test checks that each stored text is as
long as when it was read and ends with the document's own filing line ("[FR Doc. 2026-06960 Filed ...]").

**How the annexes are found.** An annex starts at a line that is only its heading, such as "Annex I" or "Annex V.A:
Tariffs on Ship-to-Shore Cranes". A line that only talks about an annex ("Annex III, paragraph (d), defines ...") is
not a heading. Each document is cut at those lines into the body and its annexes, and each part is kept as a range of
characters of the text (`document_parts.jsonl`): 199 parts, 74 of them annexes, in 61 documents.

**Counted by hand.** Proclamation 11021 on aluminum, steel and copper (91 FR 18201) runs from page 18201 to 18266 of
the Federal Register, 66 pages. Its text ends with the signature on page 18208, so its annexes take the other 58 pages,
18209 to 18266. In the printed PDF each of those pages is one picture, and the stored text has exactly 58 lines
"[GRAPHIC] [TIFF OMITTED]", one for each. The USTR notice on Brazil (91 FR 45516, 100 pages) has Annex I as text, on
pages 45522 to 45529, and Annex II on page 45529 followed by 86 pages of pictures, 45530 to 45615; the stored parts are
Annex I with no picture and Annex II with 86.

**What it changes for a user.** The Brazil action's status now also quotes Annex I, where note 50 says that "heading
9903.05.01 imposes an additional ad valorem rate of duty on imports of all products of Brazil" (character 55,259, far
past the old cut), and the quote is checked inside Annex I only. The question box searches each annex as a part of its
own and names it in the source, "Federal Register 2026-14542, Notice of Action: Brazil's ..., Annex I". A stacking rule
can quote an annex the same way, by starting its clause with the annex's name.

**What it still cannot do.** A president's proclamation prints its annexes only as pictures of pages, even on the
Federal Register's own site; 38 documents are like that. The app knows where those annexes are and how many pages they
fill, but cannot read the codes in them, so the product lists still come from the US notes of chapter 99 instead.

## 11. The news tab

Three free feeds are read separately with a short time limit. Each shows live, cached, stale or error. A failing feed
does not hide the others. Services without a free feed are listed as stubs.

## 12. What really happened to US imports

Every model above starts from WITS trade of 2023, before the duties of 2025. The "US imports" page sets the models
aside and shows what the US recorded importing from each partner, as published by the IMF. Pick two years; for each
partner the page shows:

- **Change** = imports in the second year minus imports in the first, in dollars and as a percentage of the first.
- **Share** = imports from the partner divided by US imports from the whole world, in each year.
- **Points** = the second share minus the first. A partner can sell more dollars and still lose share, if total
  imports grew faster.

From 2024 to 2025, all US imports rose 4.54%, from $3,267.4 billion to $3,415.7 billion. China fell 29.7%, from
$438.9 billion to $308.4 billion, and its share from 13.43% to 9.03% (-4.41 points). Taiwan rose 73.2% and Vietnam
41.9%. Check one by hand: 308.4 / 3,415.7 = 9.03%.

What this page cannot tell you is why. A fall in one country and a rise in another fits trade moving away from a
duty, as section 5 describes, but exchange rates, demand for particular goods, buying ahead of a
duty, and goods sent through a third country move the same figures. The IMF gives totals only, so a jump like
Switzerland's (+66.8%) could come from a single good. Mexico is a useful check on the models: the every-origin page
has it among the largest losers, yet its sales to the US rose 5.7%. The model now counts half of the trade on the
USMCA list as freed, but a duty that exempts most of a country's goods by a condition is still the widest
uncertainty of its result.

The US counts imports at customs value, without freight and insurance, and so does this page. Puerto Rico and Guam
have no figure: they are inside the US customs area, so their goods are not imports.

### The same figures as lines on the map

The map's "Trade flows to the US" button (or the F key with the map in focus) draws the same IMF figures as lines,
one from each partner to the US. Two things to read:

- **Width** = the partner's US imports in the year chosen, as a share of the largest partner's, times 14 pixels.
  Width is proportional to dollars: a line half as wide carried half the imports. In 2025 Mexico was the largest at
  $534.9 billion, so its line is 14 pixels. Check China by hand: 14 x 308.4 / 534.9 = 8.07 pixels. Canada: 14 x
  383.0 / 534.9 = 10.02 pixels.
- **Colour** = the change since the year compared with, in five classes: fell more than 20% (red), fell 5% to 20%
  (light red), within 5% either way (grey), rose 5% to 20% (light blue), rose more than 20% (blue). China's line is
  red (-29.7%), Canada's light red (-7.2%), Mexico's light blue (+5.7%), Taiwan's and Vietnam's blue (+73.2% and
  +41.9%). A partner with a figure for the year chosen but none for the earlier year keeps its line in dark grey
  (North Korea, 2024 compared with 2023).

The colour shows the shift of 2025 at a glance: the thick red line comes from China, the thick blue ones from
Taiwan and Vietnam. A country with no IMF figure gets no line and is hatched; pointing at it says why (for 30 of
them, Puerto Rico and Western Sahara among them, the IMF publishes no US imports at all; the US is where every line
ends). The lines follow the shortest path on the globe, so China's crosses the north Pacific; they are not shipping
routes.

### Checking the model against the record

`scripts/results.py` lines up the every-origin model (section 5) with the recorded change from 2024 to 2025, for the
58 origins that sold the US at least $5 billion in 2024. Two simple measures:

- **Rank correlation (Spearman).** Sort the origins from the largest predicted fall to the largest predicted rise and
  number them 1, 2, 3 and so on; do the same with the recorded change; then measure how closely the two numberings
  agree. +1 is the same order, 0 no relation, -1 the reverse. Check one by hand: three origins ranked 1, 2, 3 by the
  model and 1, 3, 2 by the record differ by 0, 1 and 1 places, so rho = 1 - 6 x (0 + 1 + 1) / (3 x (9 - 1)) = 0.5.
- **Direction.** An origin "loses ground" when it does worse than all imports together, which is the same as losing
  share. Count the origins where the model and the record agree.

The answer points the wrong way: a rank correlation of -0.264 (p = 0.04), and 28 of 58 directions right, fewer than
the plain guess that every origin lost share (36). (Before the USMCA claims were read off the car and wood lists by
10-digit line, section 19, it was -0.269 and 29 of 58: Canada and Mexico now lose less, all imports fall a little
less, -5.76% against -5.85%, and South Africa, at -5.79%, now falls below that line though it gained share. With every chapter's covered share read by 10-digit line,
section 15, all imports fall by -5.75%.) Until cars and listed wood products were taken out of the
country-wide duty (section 18) it was -0.148 (p = 0.27, within what chance gives) and 30 of 58: Slovakia and Sweden,
whose cars no longer pay the country-wide duty, now look to the model as if they gained, but both lost share in 2025.
Today's duties say little about 2025's, which is the point of this comparison. These use the covered shares of
section 15 for 86 partners (rerun on 12 December 2026 with the last 63 partners with trade: the same figures, since
each of them sold the US less than $5 billion in 2024) and, for Canada and Mexico, the share claimed under USMCA of section 19. (With half the
trade on the USMCA condition taken to meet it, as before, the correlation was -0.143 (p = 0.28) and the directions the
same. With 81, before Angola, Bahrain and Malta, which each sold the US less than $5
billion, the figures were the same. With the 40 largest alone the figures were +0.219 and 36 of 58; with nine partners,
+0.147 and 33 of 58; before the covered shares reached the every-origin model, and before Taiwan joined it, -0.018
and 32 of 57. The 41 partners added last turned ten origins the other way: the lists take out so much of the trade
of Venezuela, Guyana, Nigeria and Iraq (crude oil, on the lists) and of Slovenia, Portugal, Honduras and Guatemala
that the model has them falling less than all imports, yet all eight lost share; Argentina and Slovakia turned the
right way. 36 - 8 + 2 = 30. None of the four figures is out of reach of chance.) Taiwan is the second-largest miss: the model has it losing 2.2% (1.8% with half the USMCA condition met), because
most of its machinery and electronics are on the lists, and it rose 73.2%. (Before its own ordinary rates of section 17 replaced the
all-origin averages, the model had it losing 0.8% and all imports falling 8.31% instead of 8.32%.) The model is run on the duties in force now, and those are 10% or
12.5% for nearly every origin, while the 2025 duties that moved trade (since ended) ranged from 10% to 50% by
country. A model is only tested fairly on the duties of the same period, and those, by product and month, are not
stored.

## 13. Fetching trade by code for every partner: one task per partner

The covered share of part 4 needs US imports by 6-digit code from each partner, and UN Comtrade gives them for free
through a "preview" address with no key. Its catch is a throttle: after a run of calls it answers HTTP 429 ("too
many requests"), then 403 ("refused") for some minutes. One partner is about 13 calls (5,612 codes, 450 to a call;
a big partner needs more, since an answer is cut at 500 rows and is then asked again in halves). All 234 partners
are some 3,000 calls.

- **Why not one loop?** A loop over 234 partners stops at the first long refusal, or sleeps inside the loop while
  nothing else moves, and a crash halfway leaves no record of who was done.
- **One task per partner.** The refresh is cut into small jobs, one per partner (`fetch_DEU`, `fetch_VNM`, ...),
  run by Airflow, a scheduler that runs jobs in a set order and retries the ones that fail. A refused partner fails
  alone and waits; the others go on. Tasks run one at a time, because the throttle counts calls from one machine.
- **Retries with a growing wait (exponential backoff).** A refused partner is tried again up to six times, waiting
  2, 4, 8, 16, 30 and 30 minutes: each wait doubles, up to a cap of 30 minutes. By hand: 120 s, 240, 480, 960, then
  1,920 would pass the cap of 1,800, so 1,800 twice. A partner refused every time costs 7 tries and
  120 + 240 + 480 + 960 + 1,800 + 1,800 = 5,400 seconds (90 minutes) of waiting before it is given up.
- **Not every failure is worth a retry.** A refusal (429, 403, "quota") is; an answer that waiting will not change
  is not. The US Virgin Islands have no current Comtrade code, so their task fails at once, without retries.
- **A cache, so nothing is asked twice.** Every answer is saved under `.cache/comtrade`, named after the address
  asked. A retry, or a second run of the whole thing, finds the answers it already has and asks only for the rest.
- **A failure is a gap, not a stop.** After all the partner tasks, `merge` runs whatever happened to them (Airflow's
  trigger rule "all done"). It joins the partner files into one and writes every partner without a file to
  `data/comtrade/gaps.csv` with the reason of its last try. Then `manifest` records partners asked, partners got
  and gaps, and `history` runs the dbt step of part 14.
- **Largest partner first.** Each partner task gets a priority (Airflow's `priority_weight`) from what the US
  imported from it in 2025 by the IMF's count (`data/imf/us_imports.csv`): Mexico ($534.9 billion) first, then
  Canada ($383.0 billion), China, Taiwan, Vietnam, Germany, Japan, Ireland, Korea, Switzerland and so on. When only
  one task can run, Airflow picks the waiting task with the highest priority. So if a run stops after two hours,
  what it has fetched is the trade that matters most, not the partners whose names come first in the alphabet
  (Aruba, Afghanistan, Angola).
- **Choosing the partners.** `TRADE_TOP_N=40` fetches the 40 largest; `TRADE_PARTNERS=GBR,FRA` those two; both
  together, both sets. Left blank, every partner, as before. A typo (`TRADE_PARTNERS=UK`, which is not an ISO code)
  stops the DAG with a message before any call is made, rather than starting a run of hours that fetches nothing.
- **A pool for the address.** An Airflow pool is a number of slots shared by every task that names it. The fetch
  tasks all name the pool `comtrade`, which has one slot, so only one of them can be asking Comtrade at a time,
  even if a second run is triggered by mistake or someone tests one task by hand. "One task at a time" for the
  whole DAG (`max_active_tasks=1`) stays as a second guard, but it only knows about one run of one DAG; the pool is
  tied to the thing that is really limited, the address.
- **Which code is a partner?** Comtrade's own list of areas, not the ISO numbers: France is 251 (with Monaco), not
  250; Switzerland 757, not 756; India 699. Taiwan's trade is recorded under 490, "Other Asia, nes": US imports of
  laptops (847130) in 2023 are $2,092,159,370 under 490 and nothing under Taiwan's own code 158.

The same steps run without Airflow (`python scripts/refresh.py comtrade`), in order and with the same waits.

**Checking the codes against the total (`report`).** After the Spark step, the `report` task adds up each
partner's codes and divides by the US imports the IMF records from that partner in the same year (2023), then
writes `data/comtrade/coverage_report.csv`. A share near 1 says nothing big was lost; one more than 5% away is
flagged. By hand, from the stored files: Canada's 4,581 codes add up to $409,556,773,847 and the IMF records
$421,096,201,172, so 409.6 / 421.1 = 0.9726, 2.7% short; Germany's 4,215 codes add up to $152.7 billion of $159.7
billion, 0.9563, 4.4% short. Neither is flagged.

On the codes alone, seven of the 40 would be flagged: Singapore (84.3%), the Netherlands (85.1%), Australia (88.1%),
Switzerland (91.3%), the United Kingdom and Ireland (91.8% each) and Costa Rica (93.6%). The missing part has a
reason, Comtrade's chapter 99 (next section), and once it is added none of the seven is flagged. Some shares are above
1 (Peru 104.7%, Cambodia 104.4%): Comtrade's total and the IMF's are not the same publication and need not agree to
the dollar; the report shows by how much they differ rather than guessing why.

### Chapter 99 of Comtrade: trade that is real but not classified

The Harmonized System (HS), the code book every customs office shares, has chapters 1 to 97 for goods. Chapters 98
and 99 are left to each country for its own special entries. The US uses its chapter 98 for things such as US goods
coming back home, goods sent abroad for repair or assembly and returned, and personal belongings, and its chapter 99
for the extra duties of part 3 (those are always declared beside a code of chapters 1 to 97, so the goods keep
their product code). When the US reports its trade to the UN, what has no code of chapters 1 to 97 goes
into one bucket that Comtrade calls chapter 99, "commodities not specified according to kind". It is real trade: the
goods crossed the border and were paid for, and the IMF's total for the partner counts them. They are only not
sorted into a product.

That matters for the coverage report, because the refresh asks Comtrade only for the 6-digit codes of chapters 1
to 97. A partner whose codes add up to less than its IMF total can be short for two very different reasons:

1. **Something was not downloaded**: a batch went missing, or the partner never came in. Then the figures are
   wrong and the refresh should run again.
2. **The goods are there but unclassified**: they sit in chapter 99, which no code asks for. Then nothing is
   missing; the covered share describes the ordinary goods only, which is what the exemption lists can name.

So the DAG's `chapter_99` task asks Comtrade for each partner's chapter 99 total (one call a partner, in the same
one-slot pool and answer cache as the fetch tasks, with the same retries), and the report says how much of each
gap it accounts for. By hand, with round numbers (the test does the same):

| Partner | Codes | IMF total | Gap | Chapter 99 | Share of the gap it explains | Codes + chapter 99 over IMF | Flagged |
|---|---|---|---|---|---|---|---|
| A | 850 | 1,000 | 150 | 120 | 120 / 150 = 0.80 | 970 / 1,000 = 0.97 | no |
| B | 880 | 1,000 | 120 | 30 | 30 / 120 = 0.25 | 910 / 1,000 = 0.91 | yes |

A was flagged before (85%, 15% short); chapter 99 explains four fifths of its gap and the 3% left is within the
5% tolerance, so it is no longer flagged. B keeps its flag: three quarters of its gap is not chapter 99, so
something else is missing or the two publications differ, and that is worth a look. Where chapter 99 is bigger than
the gap it explains all of it (1.00), and the codes plus chapter 99 then pass the IMF total; where the codes already
pass the IMF total there is no gap to explain and the column is blank.

Singapore, from the stored files: codes $34,008,174,624, IMF $40,339,687,760, a gap of $6,331,513,136. Comtrade's
chapter 99 for it is $6,702,042,016, more than the gap, so it explains all of it, and $40,710,216,640 / $40,339,687,760
= 1.0092: within 5%, not flagged.

Australia is the case where chapter 99 explains only part (a test does this sum from the stored files): codes
$14,061,321,262, IMF $15,955,150,097, a gap of $1,893,828,835. Chapter 99 holds $1,251,791,368, which is
1,251,791,368 / 1,893,828,835 = 66.1% of the gap. The codes and chapter 99 together are $15,313,112,630, 0.9598 of
the IMF total: 4.0% short, within 5%, so Australia is not flagged, and its note says that chapter 99 explains 66.1%
of the gap and the 4.02% left is within 5%.

**What the report says now (12 December 2026).** Every one of the 233 partners with a file has a chapter 99 figure
(`data/comtrade/chapter99.csv`). Of the 217 with trade, the note of each row puts it in one of these cases:

| Case | Partners | What it means for an analyst |
|---|---|---|
| The codes alone are within 5% (or already pass the IMF total) | 112 | nothing to explain |
| More than 5% short on codes, and chapter 99 closes the gap | 34 (Singapore, the Netherlands, Ireland, Hong Kong ...) | not missing data: the goods are there, only unclassified |
| Below the IMF total even with chapter 99 | 0 | the case that would mean a batch is missing; no partner is in it |
| Above the IMF total by more than 5% with chapter 99 | 57 (Chile, Turkey, Peru, Fiji ...) | flagged, but nothing is missing: Comtrade counts more than the IMF does, and the note says why in dollars (next section) |
| No IMF figure for 2023 | 14 (Andorra, the Cayman Islands ...) | cannot be judged |

So the 42 partners whose codes fall more than 5% short were two different things: for 34, chapter 99 is the whole
answer, and the other 8 (Panama, French Polynesia, Turkmenistan, Bhutan, Seychelles, South Sudan, Anguilla and
Suriname) overshoot the IMF total once chapter 99 is added (Panama: 71.6% on codes, 105.0% with chapter 99). None
is short after chapter 99, so the download is complete; what stays flagged is the two publications counting
differently, and a reader can see that from the note without opening the data. Why they count differently is the
next section.

**What the run gave.** `TRADE_TOP_N=40 docker compose up -d`, then the DAG triggered once, ran from 13:03 to 14:28
(UTC) on 11 December 2026: 1 hour 24 minutes. The partners whose answers were already in the cache (the nine, and
Turkey from an earlier attempt) cost no call. The throttle allowed the 18 other partners among the first 27,
about a minute and a half each, and answered 403 at the 28th (Austria, 13:30). Twelve of the last 13 met the
refusal; each failed four tries, waiting 2, 4, 8 and 16 minutes in between, and all twelve came in at their fifth
try, one after the other from 14:05 to 14:27.
Comtrade was asked 405 times: 357 answers kept in the cache volume and 48 refusals. All 40 came in; `gaps.csv`
lists the other 194 partners, 193 "not fetched yet" and the US Virgin Islands with no Comtrade code. The stored
trade by code went from 34,502 codes for nine partners to 100,922 for 40.

**The last run (12 December 2026).** The run over every partner and its retries had left 66 partners in `gaps.csv`.
Their answers had in fact come in during the long run started on 11 December at 22:04 UTC (between 00:36 and 11:15
UTC the next day, after many refusals) and were in the cache volume, but had not been merged. The DAG was triggered
at 13:52 UTC with `TRADE_PARTNERS` set to those 66: the 65 fetch tasks read their answers from the volume without a
call in about a minute, `chapter_99` asked for each partner's chapter 99 total in 8 minutes 51 seconds (57 new
calls, no refusal), and after a stop to fix the dbt step's memory (README), `history`, `shares` and `report` ran in
42 seconds. It ended at 14:11, 19 minutes after the trigger. `gaps.csv` now lists only the US Virgin Islands; 217
partners have trade by code (154,337 codes), and 16 answered with none (Puerto Rico among them: it is inside the US
customs territory, so the US records no imports from it).

### Why Comtrade counts more than the IMF: CIF against customs value

The 57 partners still flagged are all above the IMF total, from 105.0% for Panama to 138.2% for Fiji. A reader who
sees Fiji at 138.2% cannot tell whether the trade data are wrong. They are not: the two figures put a different price
on the same goods.

**Two prices for one shipment.** A crate of bottled water leaves Suva. What the American buyer pays the Fijian seller
for it is its **customs value**: the price "actually paid or payable for merchandise when sold for exportation to the
United States, excluding U.S. import duties, freight, insurance, and other charges incurred in bringing the
merchandise to the United States" (Census's definition, stored in `data/imf/notes.json`). Customs charges duty on
that value. Then someone pays a ship to carry the crate across the Pacific and an insurer to cover it. Add those
**charges** and you have the **CIF value** (cost, insurance and freight): what the crate is worth on the dock in Los
Angeles, still before duty. CIF minus customs value is the cost of getting there.

For most goods the difference is small: a smartphone is worth a lot and weighs little, so its airfreight is a
fraction of a percent of its price. For heavy, cheap goods far away, it is large. Water is mostly weight, and Fiji is
about 9,000 km from California.

**Which price each source uses.** Every value Comtrade publishes for US imports, and so every code stored here, is
CIF: its `primaryValue` equals its `cifvalue` (US imports of bottled water from Fiji in 2023: 351,902 dollars in both,
and 242,854 in `fobvalue`). The IMF's US figure is the customs value, although the IMF labels its series "Imports of
goods, Cost insurance freight (CIF)" (its own codes for the series, stored beside Census's definitions). One call to
Comtrade for every partner's total over all goods (`data/comtrade/totals.csv`) gives both prices, and for 114 of the
203 partners the total at FOB (Comtrade's name for the customs value here) is the IMF's figure to the dollar. Panama
is one of them.

**From the IMF figure to the codes, in bridges.** The dbt mart `comtrade_imf_reconciliation` starts every partner at
its IMF figure and adds seven named steps, in whole dollars, until it reaches the dollars of its Comtrade codes. A
dbt test holds each partner to arrive exactly.

| Step | Bridge | What it is |
|---|---|---|
| 1 | Partner attribution | a place Comtrade counts inside the partner that the IMF counts on its own (the seed `partner_areas`) |
| 2 | Revision vintage | Comtrade's total at FOB less the IMF figure: the same US customs value, copied at different times |
| 3 | Valuation basis | Comtrade's total at CIF less at FOB: freight and insurance |
| 4 | HTS chapter 98 | minus the special provisions (US goods returned, repairs abroad), from Census's lines |
| 5 | HTS 9999.95 | minus Census's estimate of shipments below $2,000, not sorted into a code |
| 6 | Rest of chapter 99 | minus what is left of Comtrade's chapter 99 after steps 4 and 5 (Census has revised it since) |
| 7 | Unexplained remainder | the codes and chapter 99 less Comtrade's own total at CIF: what no stored figure explains |

Steps 4 to 6 add up to minus Comtrade's chapter 99, so steps 1, 2, 3 and 7 are the whole difference between the IMF
figure and Comtrade's count with chapter 99, which is what the flag measures. The largest of those four is the
partner's reason; the Airflow task `reconcile` builds the mart before `report`, which writes the reason, its dollars
and the remainder into `coverage_report.csv` (columns `reason`, `reason_usd`, `unexplained_usd`, and the note).

**Panama by hand** (105.0%), from the stored files. The IMF figure is $527,130,936, and Comtrade's total at FOB is
$527,130,936: no revision. At CIF it is $553,633,326, so freight and insurance are 553,633,326 - 527,130,936 =
$26,502,390, 5.0% of the goods' value. Comtrade's chapter 99 is $176,184,715. Census's lines for Panama in 2023 put
$168,661,141 in chapter 98 (mostly US goods sent back) and $6,783,013 in the low-value estimate, which leaves
176,184,715 - 168,661,141 - 6,783,013 = $740,561. So:

527,130,936 + 0 + 26,502,390 - 168,661,141 - 6,783,013 - 740,561 = 377,448,611

which is the codes to the dollar, and the remainder is 377,448,611 + 176,184,715 - 553,633,326 = 0. With chapter 99
Comtrade counts 553,633,326 / 527,130,936 = 1.050 of the IMF figure, and every cent of the extra 5.0% is freight and
insurance. Panama's codes alone were 71.6%, because almost a third of what the US bought from Panama was US goods
coming back, which have no product code.

**Fiji by hand** (138.2%). The IMF figure is $259,519,979; Comtrade's FOB is $259,299,981, $219,998 lower (a
revision between the copy the IMF holds and the one Comtrade holds). At CIF Comtrade has $358,778,631, so freight
and insurance are 358,778,631 - 259,299,981 = $99,478,650: 99,478,650 / 259,299,981 = 38.4% on top of the goods'
value. Census's own charges for Fiji in 2023, as it keeps the year today, are $99,481,358, $2,708 apart, so the
figure is not an artefact of Comtrade. Chapter 99, $2,238,554, is Census's chapter 98 ($1,033,814) and low-value
estimate ($1,204,740) exactly. So:

259,519,979 - 219,998 + 99,478,650 - 1,033,814 - 1,204,740 = 356,540,077

the codes, with nothing unexplained, and (356,540,077 + 2,238,554) / 259,519,979 = 1.382. Freight and insurance are
the whole 38.2%.

**What the 57 flagged partners come to.** For 56 the reason is valuation basis, from Fiji (38.4% of the goods'
value), the Palestinian territories (36.2%) and the Maldives (33.8%) to Panama (5.0%). Every one of them has an
unexplained remainder of $0. The 57th is Serbia (118.96%): Comtrade's Serbia at FOB is $833,968,362 against the IMF's
$731,262,705, and Census, which counts Kosovo apart, has $102,535,262 from Kosovo in 2023. Comtrade's area 688
(Serbia) takes Kosovo in, so its reason is partner attribution; what is left after it, $170,395, is a revision.
Across all 203 partners, only Canada has a remainder: its codes and chapter 99 are $81,700,422 below Comtrade's own
total at CIF, a gap of 0.02% between two answers of the same service.

**In Tableau.** The extract carries the bridges as a sixth fact, `reconciliation`, and the workbook has a waterfall
sheet, one partner a page: each bridge is a Gantt bar placed where its step ends and reaching back by its dollars to
where the step started, so the bars climb from the IMF figure to the top of the valuation step and step down through
chapters 98 and 99 to the codes; the reason has its own colour. A footnote under a chart of Fiji's imports can then
say "Comtrade values are CIF; $99.5 million of freight and insurance" instead of "the sources differ".

**What the bridges do not settle.**

- Partner attribution by country of origin: Census credits imports to "the country where the merchandise was grown,
  mined, or manufactured", and to the country of shipment only when that is unknown. Comtrade and the IMF take the
  US figures by the same rule, so origin does not move a dollar between them; it only shows as attribution where an
  area differs (Serbia).
- General imports against imports for consumption: general imports count goods when they arrive, including those
  put into a bonded warehouse or a foreign trade zone; imports for consumption count them when they clear into the
  US market. The IMF and Comtrade both use general imports, so this is not a bridge either; Census's imports for
  consumption are stored beside them (`data/census/country_totals.csv`, 2023 and 2025) for a reader who wants it.
- Census revises the last three years every June, so its 2023 figures today are not the ones the IMF and Comtrade
  copied. Census's customs value for 2023 equals the IMF figure for only 28 of 201 partners. That is why steps 2 and
  3 use Comtrade's own totals, of the same vintage as its codes, and Census only splits chapter 99 (step 6 holds the
  difference).
- Taken at FOB, so that both sides are customs value, three partners are still more than 5% from the IMF: Serbia
  (Kosovo), and Australia and Samoa, whose Comtrade FOB is 6.7% and 7.8% below the IMF. Their freight happens to
  cancel the gap at CIF. The next section is how the report now compares like with like.

### Like for like: CIF, FOB and customs value in the report and in the AVEs

Three words name the price of one shipment at three points on its way.

- **FOB** (free on board): the price of the goods loaded on the ship in the exporting country, before international
  freight and insurance.
- **Customs value**: what US law charges duty on, the price "actually paid or payable" for the goods when sold for
  export to the US (19 USC 1401a), leaving out international freight and insurance. For US imports it is, in
  practice, the FOB price, and Comtrade's figure at FOB for US imports is the US customs value.
- **CIF** (cost, insurance and freight): the FOB price plus the freight and insurance to the US port.

**Fiji's numbers** (2023, `data/comtrade/totals.csv`). Comtrade has US imports from Fiji at $358,778,631 CIF and
$259,299,981 FOB. So:

    freight and insurance     358,778,631 - 259,299,981   = $99,478,650
    as a share of FOB         99,478,650 / 259,299,981     = 38.4%
    FOB / CIF                 259,299,981 / 358,778,631    = 0.7227

For the world the same figures give FOB / CIF = 0.9721 and freight 2.9% of FOB. The dbt model
`int_valuation_basis` computes FOB / CIF (`fob_to_cif`) and the freight share for every partner from that file, and
`scripts/warehouse.py` writes it to `data/comtrade/valuation_basis.csv`.

**The coverage report at FOB.** Every Comtrade code is CIF and the IMF figure is customs value, so the old 5% test
set a price with freight against a price without. The report first multiplied each partner's codes and chapter 99
by its `fob_to_cif` before dividing by the IMF figure (`comtrade_fob_usd`, `chapter99_fob_usd`, `share_fob`,
`share_with_chapter99_fob`), and `flagged` is set on that; since freight by code (the next part) each code is
multiplied by its own ratio and only chapter 99 by the partner's. The CIF columns stay beside it (`share_cif`,
`share_with_chapter99_cif`, `flagged_cif`, `reason_cif`), so a reader sees both. At CIF 57 partners are flagged, 56
of them for freight; at FOB on one ratio per partner three were, and with each code at its own ratio five are:

| Partner | At CIF, with chapter 99 | At FOB, one ratio per partner | At FOB, each code its own | Reason at FOB |
|---|---|---|---|---|
| Serbia | 118.96% | 114.04% | 112.94% | partner attribution: Kosovo, $102,535,262 |
| Australia | 95.98% | 93.27% | 93.21% | revision vintage: -$1,074,137,022 |
| Samoa | 96.81% | 92.15% | 92.13% | revision vintage: -$524,717 |
| Solomon Islands | 104.62% | 95.16% | 94.60% | revision vintage: -$55,484 |
| Palau | 108.65% | 95.67% | 94.82% | revision vintage: -$21,678 |

The reason at FOB is the largest of the mart's bridges 1, 2 and 7 (partner attribution, revision vintage,
unexplained remainder), since the valuation bridge is what the scaling took out (`is_reason_fob` in
`comtrade_imf_reconciliation`).

**Australia by hand** (on one ratio per partner, the first step). Its codes are $14,061,321,262 and its chapter 99
$1,251,791,368: together $15,313,112,630, which is Comtrade's CIF total exactly. FOB / CIF is 14,881,013,075 /
15,313,112,630 = 0.97178, so at FOB they are $14,881,013,075, Comtrade's FOB total. The IMF has $15,955,150,097, so the share is 14,881,013,075 /
15,955,150,097 = 0.9327: 6.73% short, flagged. The gap is 14,881,013,075 - 15,955,150,097 = -$1,074,137,022, which
is the revision vintage: Comtrade's copy of the US customs value is lower than the IMF's. At CIF, $432,099,555 of
freight filled most of that hole, so the old report did not flag it.

**Samoa by hand.** Codes $6,361,932 and chapter 99 $112,557 make $6,474,489, Comtrade's CIF total; at FOB
$6,163,422; the IMF has $6,688,139, so 6,163,422 / 6,688,139 = 0.9215, 7.85% short, and the gap is again the
revision vintage, -$524,717.

**Fiji, no longer flagged.** At FOB on its one ratio its codes and chapter 99 are (356,540,077 + 2,238,554) x 0.7227
= $259,299,981, 0.08% below the IMF's $259,519,979 (with each code at its own ratio, $257,049,390 + $1,617,870 =
$258,667,260, 0.33% below). The note says "flagged at CIF only" and gives the $99,478,650 of freight.

**The AVEs at FOB.** An ad valorem equivalent divides a duty per unit by a price per unit. US duty is charged on the
customs value, so the price must be the customs value too. Comtrade's unit values are CIF, which made every AVE by
6-digit code too low by the freight share. `tariffatlas/spark/unit_values.py` (and its SQLite twin
`tariffatlas/sql/unit_values.sql`) now multiplies each unit value by the partner's `fob_to_cif` before dividing:

    unit value at FOB  = trade / quantity x FOB / CIF
    AVE                = duty per unit / unit value at FOB x 100 + the percentage part

Fiji's mineral water, 2201.10.00 at 0.26 cents a liter: Comtrade has $60,258 for 64,564 liters, $0.933306 a liter
at CIF, and the AVE was 0.0026 / 0.933306 x 100 = 0.2786%. At FOB the liter costs 0.933306 x 0.7227 = $0.674528 and
the AVE is 0.0026 / 0.674528 x 100 = **0.3855%**. 0.3855 / 0.2786 = 1.384: the duty was understated by exactly
Fiji's 38.4% freight share. Only the part per unit moves; a percentage part of a compound rate is already a share of
the customs value. `unit_values.csv` keeps `unit_value_cif_usd` and `ave_cif` beside the FOB columns, and
`ordinary_rates.csv` gives the ratio on every row, so the basis is never hidden. Over the 27,370 lines with an AVE
($80.3 billion of trade), the trade-weighted AVE went from 4.82% at CIF to 4.90% at FOB on one ratio per partner;
the largest change was a Fijian food preparation of 1901.90.36 at $1.128/kg, from 111.4% to 154.2%. (Both figures
are before freight by code, below: Fiji's mineral water is now 0.3038% and the trade-weighted AVE 4.94%.)

The 8-digit AVEs of `unit_values_hts8.py` need no change: Census's values are its customs value (imports for
consumption), so its unit values are already at FOB. The 6-digit AVE that file shows for comparison (`ave_hs6`) is
now at FOB too, so the two levels compare like for like.

What this left out: one ratio per partner. Freight per dollar is higher on heavy, cheap goods than on light, dear
ones, so a partner's ratio understates the scaling for water and overstates it for chips. Comtrade gives FOB only
for its totals, not by code; the next part takes the ratio code by code from Census instead.

### Freight by code: why water and sugar from one country carry different freight

A ship or a truck charges by the ton and by the cubic meter, not by the price of what it carries. A container of
bottled water and a container of computer chips cost about the same to move from Suva to Los Angeles, but the chips
are worth a thousand times more. So per dollar of goods, freight is large on heavy, cheap goods (water, gravel,
furniture, cement) and small on light, dear ones (chips, watches, medicines). One country's ratio over all its goods
is an average of the two, and it is wrong for both.

**What Census publishes.** For every 10-digit line and every country, the monthly import file gives three values of
general imports: the customs value, the **import charges** ("freight, insurance, and other charges (excluding U.S.
import duties)" from the foreign port to the first US port) and the CIF value, which is the two added. The December
file's year to date is the year. `scripts/refresh.py census_charges` reads the December 2023 and 2025 files
(`data/census/charges_hts10.csv`, 688,078 lines). For each code the FOB / CIF is

    fob_to_cif of a code = customs value of its lines / CIF value of its lines      (from that country, that year)

**Fiji by hand** (2023; `tests/test_freight_by_code.py` works these from the stored lines):

| Code | Goods | Customs value | Charges | CIF | Freight as a share of customs value | FOB / CIF |
|---|---|---|---|---|---|---|
| 2201.10 | mineral waters | $55,254 | $5,004 | $60,258 | 9.1% | 0.9170 |
| 2201.90 | other waters (Fiji Water) | $149,821,259 | $87,748,964 | $237,570,223 | 58.6% | 0.6306 |
| 1701.14 | raw cane sugar | $9,707,358 | $196,074 | $9,903,432 | 2.0% | 0.9802 |
| all goods | (Comtrade's totals) | $259,299,981 | $99,478,650 | $358,778,631 | 38.4% | 0.7227 |

The bottled water carries more than half its own price in freight; the raw sugar, shipped in bulk, 2%. The small
mineral-water line came in at 9.1% (most of its value through one port, the rest by air at $2 of charges each). One
ratio for Fiji gave each of them 38.4%.

**Where Census has no line.** The dbt mart `freight_by_code` (and the Spark job `freight_by_code.py`, which writes
`data/comtrade/freight_by_code.csv`) gives each partner and 6-digit code in Comtrade's trade its own ratio when
Census has a line of that code from that partner in the same year (`basis` = census), and otherwise the partner's
ratio over all goods from `int_valuation_basis` (`basis` = partner), with the reason. 153,683 of 154,337 codes have
their own; 654 ($883,800,807 of $3.04 trillion) take the partner's, because Census has no line of the code from the
partner in 2023 (Census and Comtrade differ in small lines and in revisions). dbt tests hold each country's codes to
its Census total within a dollar (they match to the dollar for all 436 country-years), check that CIF is customs
value plus charges on every line, and that every ratio is between 0 and 1.

**What it does to an AVE.** The AVE divides a duty per unit by the customs value of one unit, so a larger freight
share means a smaller customs value and a larger AVE:

    unit value at FOB = Comtrade's trade / quantity x the code's FOB / CIF
    AVE               = duty per unit / unit value at FOB x 100 + the percentage part

Fiji's mineral water, 2201.10.00 at 0.26 cents a liter, $0.933306 a liter at CIF:

    on Fiji's one ratio      0.933306 x 0.722730 = $0.674528 a liter     AVE 0.0026 / 0.674528 x 100 = 0.3855%
    on its own line          0.933306 x 0.916957 = $0.855802 a liter     AVE 0.0026 / 0.855802 x 100 = 0.3038%
    at CIF (no scaling)                                                   AVE 0.0026 / 0.933306 x 100 = 0.2786%

Its own freight adds 0.0252 points to the CIF figure, where Fiji's one ratio added 0.1069: 0.0816 points too many. Fiji's raw
cane sugar (1701.14.50, 33.87 cents a kilogram, $0.719752 a kilogram at CIF) moves the most of any line by
percentage points: 65.11% on the one ratio, **48.01%** on its own (47.06% at CIF). The other way, Panama's leaf
tobacco (2401.20.05, $5.48 a kilogram) came in with 44.0% freight against Panama's 5.0%, and its AVE goes from
609.8% to 835.9%. Over all 27,370 AVEs, 14,436 go up and 6,488 down by more than half a hundredth of a point; the
trade-weighted AVE goes from 4.90% on one ratio per partner to **4.94%**. Spark and SQLite (`unit_values.sql` reads
the same charges, added up by code, in the table `census_charge`) agree within 0.01 points on every AVE.

`ordinary_rates.csv`'s `fob_to_cif` is now each group's codes at FOB over the same at CIF (Fiji's Food Products
0.7044, its Animal group 0.6985), and the coverage report multiplies each code by its own ratio and chapter 99 by
the partner's (`codes_fob_to_cif` beside `fob_to_cif`). The averages of ordinary rates stay on Comtrade's CIF trade.

What is still left out: the charges are Census's figures as Census keeps them today, while Comtrade's copy may be
an older vintage (the Solomon Islands and Palau are flagged because their codes' ratios sit a little below their
ratios over all goods, and what is left is that vintage); and a code's ratio is the average over its 10-digit lines,
so within one code dear and cheap lines still share one ratio.

### Own goods against all origins: why the two averages differ

The country page of each of the 40 now shows the ordinary US rate on that partner's own goods beside the US
average over goods from all origins. They are both trade-weighted averages of the same schedule, but they rarely
agree, for two reasons that can be seen one at a time.

1. **A different mix of product groups.** The all-origin average weights each group by what the US buys from the
   whole world. A country that sells mostly cheap-to-enter groups gets a lower average from the same rates.
   Ireland sells the US mostly chemicals (80.8% of its trade by code; within them, vaccines and antibodies under
   heading 3002, medicaments 3004, hormones 2937 and heterocyclic compounds 2933, the stuff of medicines, are 83%
   of the dollars). Keep the all-origin
   rate of each group but weight the groups as Ireland's trade is weighted, and 2.59% falls to 1.36%.
2. **Different goods inside each group.** Within "Chemicals" the world sells the US much besides medicines;
   Ireland sells medicines and their ingredients, most of them free of ordinary duty. Its own chemicals pay 1.07%
   against 1.35% for chemicals from all origins. With every group at Ireland's own rates, 1.36% becomes **1.01%**.

So of the 1.58 points between 2.59% and 1.01%, 1.23 come from which groups Ireland sells and 0.35 from which goods
inside them. Cambodia goes the other way: clothing, bags and shoes are 51% of its trade and carry some of the
highest ordinary rates, so 2.59% rises to 6.23% at its group mix and to 7.08% at its own goods.

Two cautions. These are ordinary (MFN) rates. A partner with a US trade agreement pays less: WITS gives the US
rate actually applied to Chile's goods in 2023 as 0.00%, against 1.51% at the ordinary rates of its own goods. That
is why the scenario of a partner with a WITS table keeps the WITS applied rates and shows the own-goods average
beside them, while Taiwan, with no WITS table and no agreement, starts from its own-goods average. And a
trade-weighted average leaves out what a high rate stops: goods priced out of the US market have no trade to
count. Every figure here is in `scripts/results.py`, section 7.

What it gave here: a run with ten partners took 15 minutes and met no refusal. US imports in 2023 by code are now
stored for nine: Canada ($409.6 billion), Mexico ($469.1 billion), China ($438.0 billion), Germany ($152.7
billion), Japan ($147.6 billion), Korea ($117.9 billion), Vietnam ($117.7 billion), Taiwan ($87.6 billion) and
India ($85.9 billion); the run of the 40 largest below added 31 more. It changes results: Vietnam's scenario on its
country page used to guess the covered share and now reads it from the lists, and its exporters' lost sales go from
about $22.3 billion (5% to 95% range $15.3 to $28.6 billion) to about $19.0 billion ($13.9 to $23.0 billion). The
range is narrower because one guess (coverage from 50% to 100%) is replaced by data.

### Running it overnight in Docker

- **Why the run takes hours.** The throttle sets the pace, not the computer. The free address is asked politely: a
  pause of 5 seconds after every call, one partner at a time. The ten-partner run above made 78 calls in 15
  minutes, about 11.5 seconds a call; the run of the 40 largest made 405 in 84 minutes, retries included. The 224 partners still missing need at least 13 calls each (5,612 codes, 450
  to a call), so 224 x 13 = 2,912 calls, and 2,912 x 11.5 seconds is about 9.3 hours, before a single refusal and
  its waits of up to 90 minutes per partner. Asking faster only meets the refusal sooner.
- **Why Docker.** A run of a night needs a machine that stays on and a setup that does not depend on what is
  installed on it. Docker packs a program with everything it needs into an "image"; a running copy of an image is
  a "container". There are two images: one for the web app, and one for Airflow with Spark and the Java runtime
  Spark needs, so the same container fetches the trade and then works out the covered shares. Started together
  (`docker compose up`), they need nothing else on the machine but Docker.
- **Why the cache makes it safe to stop.** Every answer from Comtrade is written to a file the moment it arrives,
  and those files live in a "volume", a folder Docker keeps outside the container. If the machine sleeps, the power
  goes or someone stops the container at 3 a.m., nothing already received is lost. Started again, each partner task
  first looks in the volume: a partner whose answers are all there costs no call at all, and a partner stopped
  halfway asks only for its missing batches. By hand, as the test checks it: run 1 asks for Canada once (answered)
  and for Mexico seven times (refused each time, 1 try + 6 retries), 8 calls; run 2 over the same volume asks for
  Mexico once, 1 call, because Canada is already there.
- **How to see where it is.** Airflow's web page (http://127.0.0.1:8080) shows one square per partner: green done,
  orange waiting to retry, red given up. The partners that never came in are written to `data/comtrade/gaps.csv`
  with the reason of their last try, so a gap is a line someone can read, not a silent hole.
- **Settings without editing code.** The pause and the retry waits are read from the environment
  (`TRADE_PAUSE`, `TRADE_RETRIES`, `TRADE_RETRY_DELAY`, `TRADE_MAX_RETRY_DELAY`); left blank they are 5 seconds, 6
  retries, 120 seconds doubling to 1,800. A slower pause on a day the throttle is strict is one line, not a change
  to the DAG.

What it gave here: both containers start and answer, and a short run for Canada with its answers already in the
volume finished in 25 seconds without calling Comtrade. The run of the 40 largest partners took 1 hour 24 minutes
with a stretch of refusals in the middle (part 13, "What the run gave"). The other 194 partners, all smaller than
Ecuador's $9.0 billion of 2025, are still to be fetched.

## 14. What changed between two dates: snapshots

A broker asks "what was the duty on this good on 1 March?" and a student asks "what changed since then?". Each
refresh downloads the schedule again and writes over the stored copy, so without a record the earlier answer would
be gone. The record is kept in `data/history/`.

- **Snapshot.** After each refresh the program compares every chapter 99 heading and every ordinary line with what
  it had recorded before. Where nothing changed, nothing is written. Where something did, the old record is closed
  and a new one is opened. For a heading, "something" is its rate text, its rate in points, the countries it names
  or its status; for an ordinary line, its general, special or column 2 rate text. So each row of the history is one
  *period*: a heading's state from one date until another.
- **Effective date.** The date a period starts (`valid_from`) is the day the data behind it was downloaded, as
  `data/manifest.json` records it; the day it ends (`valid_to`) is the download that first showed something else.
  A blank `valid_to` means the period still holds. This is the date *the program saw* the change. The date the
  *law* changed is usually different: a duty can start on a date written in the heading ("on or after July 22,
  2026") and only be downloaded a week later. The page says "seen on" for that reason.
- **The state on a date** is, for each heading, the one period that covers it: started on or before the date and
  not yet ended. Two periods of one heading never overlap, and a test checks it.

A worked example, from the test with two refreshes made by hand. On 5 January heading 9903.05.20 is +10%; the
refresh of 10 February reads +15%. The history then holds two rows for it:

| htsno | valid_from | valid_to | points |
|---|---|---|---|
| 9903.05.20 | 2026-01-05 | 2026-02-10 | 10 |
| 9903.05.20 | 2026-02-10 | (blank) | 15 |

On 1 February the first row holds, so the duty was 10 points; on 1 March the second, so 15. Comparing 5 January
with 10 February gives "re-rated, 10 to 15 points, seen on 2026-02-10". A heading present on the first date and
gone on the second is "ended" (it left the schedule); one that appears is "added". A heading still printed but
whose tariff action ended has a *new status* instead, and the page links the Federal Register document that status
quotes.

Two rules keep the comparison honest. A change made and undone between the two dates does not show, because only
the two dates are compared. And data first recorded after the first date is left out, not listed as all new: the
ordinary lines here were first recorded on 2026-12-09, so a comparison from 2026-12-01 has nothing to compare them
with. The history starts with the stored data (headings on 2026-12-01, ordinary lines on 2026-12-09), so today the
page has no change to show; each refresh adds to it.

How it is built: a dbt project (`warehouse/`, run on DuckDB on this computer) reads the stored files, cleans them,
and uses dbt's *snapshot* feature, which does exactly the opening and closing of periods described above. The
result is written back to CSV so that git keeps the history as text, and the web page reads the CSV directly.

### The history in Tableau: a star schema

Analysts who follow tariffs over time often work in Tableau, a program for drawing charts from tables. They could
load the CSV files, but they would have to redo the work above: turn periods into dates and decide when a bound
rate leaves room. So each refresh also writes a Tableau **extract** (`data/tableau/tariff_history.hyper`), a file
Tableau opens directly, with that work already done.

The extract is a **star schema**: one big table of numbers in the middle (the *fact* table), and small tables
around it that describe the things the numbers are about (the *dimension* tables). Picture a sales ledger: each line
records an amount, and points to a customer card, a product card and a calendar day. Here:

- **The fact table, `rates`**, has one row per country, partner, product group and refresh date: the applied and
  bound averages that held that day, the binding flag and the overhang. A period of the history that ran from
  1 December to 10 December gives two rows, one for 1 December and one for 9 December, so a chart over time needs
  no date arithmetic.
- **`countries`** has one row per country code: its name (the code WLD is "World").
- **`product_groups`** has one row per group: whether it is a group of HS chapters (Metals is chapters 72 to 83),
  a stage of processing, all products, or one of the two groups with bound rates only.
- **`refreshes`** has one row per refresh date, with how many chapter 99 headings were in the schedule that day,
  how many were added and how many ended.

The fact table only stores codes (MEX, Metals, 2026-12-10); the names and descriptions live once in their
dimension. That keeps the big table small and lets a user slice it by any description without repeating it on
every row. Each code in the fact must find its row in the dimension, or a chart would silently drop that row; the
tests check that all 35,349 fact rows find all three.

**A row, by hand.** Mexico, manufactured products, partner the world, 10 December: bound average 34.97%, applied
MFN average of the same year (2022) 6.12%, every line bound. The overhang is 34.97 - 6.12 = **28.85 points**. Brazil,
all products: 31.47 - 13.50 = **17.97 points** (99.98% of lines bound, above the 99 needed). On 9 December the
same rows have no bound rate at all, because bound rates were first stored on 10 December; the extract leaves them
blank rather than carry today's figure back in time. The overhang follows exactly the rules of section 16: the
same piece of dbt code decides it for the mart and for the extract, and a test checks the two agree.

A **workbook** (`data/tableau/tariff_history.twb`) sits beside the extract with five sheets: the overhang of each
country by group, applied against bound averages over time for one country, headings added or ended per
refresh, the share of each partner's imports on each product list in force, and the USMCA claimed share by month.
The fourth sheet reads a second
fact table in the extract, `list_coverage` (dollars on each list by partner and group), joined to a dimension of the
29 lists, `lists` (note, legal basis, rate, status, number of codes, the note's condition if it has one, and
whether a scenario takes the list only on a stated condition). A fifth sheet draws Canada's and Mexico's USMCA
claimed share month by month (section 19) from a third fact, `usmca_claims`: one row per month, partner, product group
and trade measured (the whole group, or the part off note 52's lists), with the imports and the dollars entered free
under USMCA. The sheet divides the summed claimed dollars by the summed imports, so a country's share in a month is
its dollars over its dollars, not an average of sixteen groups' shares, in which tiny footwear would count as much as
machinery. A test adds the fact's December 2025 back up from the stored Census file (Canada 84.4%) and its months up
to the windows kept in the history. Because the dimension rows repeat on every fact row they join, the third sheet takes the smallest value of
each refresh's count (which is the count itself) rather than adding them up. Tableau Desktop was not available
here: the workbook is written by hand and a test checks that every field it names is in the extract, but it has
never been opened in Tableau.

### The same star in Power BI, and why a share of a group is weighted by dollars

Many compliance and finance teams use Power BI rather than Tableau. `powerbi/` is a Power BI project saved as text
(a PBIP folder; the model is in TMDL, one file per table), over the same four tables plus three more: the share of
each partner's trade on each product list (section 18), the trade on two lists at once, and a table of the 31
product lists themselves (`tableau_lists`, one row per list and heading whose rate a partner pays on it, keyed on
`rate_key`; section 18), which the Tableau extract holds too. Power BI reads them from
CSV files that `scripts/warehouse.py` writes on every refresh (`data/powerbi/` and `data/history/`), or from
Snowflake when its `DataSource` setting says so. It is the same star: one set of figures for both programs.

In Power BI a figure is a **measure**, a short formula (in a language called DAX) that Power BI works out again for
whatever the user has picked: one country, one group, all groups. That is where a careless formula goes wrong, so
the rule for a share matters.

**The rule: add up the dollars first, divide once.** Suppose a user picks China and the section 301 list 3
(heading 9903.88.03) and asks for the share of all of China's trade that is on the list. The mart has 16 rows, one
per product group, each with its imports, its dollars on the list and its share. Two ways to get one figure:

| | How | China, heading 9903.88.03 |
|---|---|---|
| Dollars over dollars | add the dollars on the list ($105.88 billion), add the imports ($437.96 billion), divide | **24.17%** |
| Average of the 16 shares | add the 16 shares, divide by 16 | 41.66% |

Only the first is the share of China's trade on the list. The average counts every group alike: Fuels, where
$0.24 billion is imported and 69% of it is listed, weighs as much as Machinery and electrical, where $212.57 billion
is imported and 16% is listed. Small groups with high shares pull the average up to a figure no dollar of trade
has. The measure `Covered share (%)` is therefore `DIVIDE ( [Covered (USD)], [Imports (USD)] ) * 100`, two sums
divided, for one group or for all of them; a test reads the model and checks no measure averages a share.

**One group by hand.** Mexico, Metals, heading 9903.82.02 (articles of aluminum, steel and copper, 50 points):
$10,843,900,974.04 of $18,698,720,738.00 is on the list, so the covered share is 57.99%, and the duty spread
over the whole group (`Listed duty (points)`) is 0.5799 x 50 = **29.00 points**. Mexico's other 15 groups have no
dollar on this list. Over all 16 groups the share is the same $10.84 billion over all $469.14 billion of Mexico's
imports in the 16 groups, **2.31%**, not the average of 57.99% and fifteen zeros, 3.62%, which would overstate it by
more than half.

The other measures follow the same habits:

- **`Overhang (points)`**: bound average minus applied average for one country and group, on the latest refresh in
  view, and blank where the dbt mart's binding flag is not "fully bound". Canada's primary products are bound at
  2.73% against an applied 5.17%; a negative "room" would be wrong (section 16), so the measure shows nothing, as
  the app does.
- **`Listed duty change (points)`** and **`Heading behind the change`**: the listed duty on the coverage of one
  refresh minus the one of an earlier refresh, and, among the headings in view, the one that moved most. The mart
  has been recorded on one date so far (10 December), so today there is no change to show and the measure is blank;
  a test makes up an earlier record (heading 9903.88.15 at 15 points instead of 7.5) to check that the rule finds
  the heading and the size of the fall.
- **`Overlap share of imports (%)`**: dollars on both of two lists over the imports, again summed before dividing.
  Which two lists? The user picks them on a slicer of the list table: tick one list and the coverage measures show
  it; tick two and the overlap measures read the two headings ticked (the lower number is list A) and look up that
  pair in the mart. So the same measures serve any of the 300 pairs, and there is no measure per list. A test
  follows this rule in Python for China's truck parts and metals, ticked in either order, and gets the app's
  figures to 0.01 points. A third, `Duty on two lists (points)`, charges the trade on A only at A's points, on B
  only at B's and on both at the pair's rule (`on_both_points`, the larger rate where it is blank), summed in dollars
  and divided by the dollars on either list; for the truck and car parts lists it gives 25.00 points on Malta's
  transportation goods (43.75 if the two had added), and it matches the app for every group of Canada, Mexico and
  Malta within 0.01 points.
- A **What-if slicer**, `Scenario duty`, from 0 to 100 points: the duty the listed dollars would pay at that rate,
  and that duty spread over the group. It is before any change in what is bought; the app's scenario pages add that.

Power BI Desktop runs only on Windows with Microsoft's licence terms, and it was not available here. So the tests do
what can be done without it: read the TMDL and check that every column a measure names exists in its table and
that every link between tables runs many to one onto a key dbt tests unique; work each measure's rule out again in
Python on the same CSV files; and hold the results to the app's own figures for Canada, Mexico and China, group by
group, to 0.01 points (720 list-and-group pairs, 1,877 overlap rows and 9 overhangs). The project has never been
opened in Power BI, nor read from Snowflake.

## 15. Covered shares for every partner: a Spark job

The **covered share** of a product group is the part of a partner's US imports in that group that its country-wide
duty still reaches once the goods on the exemption lists of US notes 50 and 52 are taken out:

    covered share = 1 - (imports on a list the code alone decides) / (all imports of the group)

**One worked line.** Taiwan, heading 9903.05.76, machinery and electronics (HS chapters 84 and 85): US imports in 2023
of $61,521,518,693, of which $46,508,170,189 are on a list the code alone decides (semiconductors and computers,
mostly). Covered share = 1 - 46,508,170,189 / 61,521,518,693 = 1 - 0.756 = 24.4%. Another $4,992,559,777 is on a
list with a condition; if every condition were met the share would be 24.4% - 8.1% = 16.3%, and the pages count
half, 20.3%.

How the dollars on a list are found is the rule of the covered share by hand in section 4: a 6-digit code's trade is
split evenly over its 8-digit lines, and a line is listed when a list entry for the partner's heading is the start
of its code ('' for every code, or its first 2, 4, 6 or 8 digits).

For Canada and Mexico a second step, `tariffatlas/spark/covered_shares_hts10.py`, then measures the codes of the 13
chapters where Census gives their 10-digit lines by the dollars of each line instead of the even split, and rewrites
those two partners' rows, each marked by its basis (section 19, "The covered share line by line").

**Why Spark.** The rule is a join of every partner's trade by code against 10,877 list entries by the start of the
code. For the nine partners stored now that is 34,502 rows of trade (2,601 to 4,647 codes a partner); with all
234 partners it will be many times that.
SQLite (`tariffatlas/sql/exempt_trade.sql`) does it one partner at a time inside the app. The Spark job
(`tariffatlas/spark/covered_shares.py`) does all partners at once, as one table operation: it writes out the five
possible starts of each 8-digit line and joins them to the list entries on equality, which Spark can spread over
all the processor's cores. It runs in Spark's local mode, inside the Python process on this computer: no cluster
and no account. The result, about 16 rows per partner, goes to `data/comtrade/covered_shares.csv`, and the app reads
that file.

Two tests hold it to account: one on a hand-built table of a few codes and two partners whose shares are worked in
the test's comments, and one that checks the Spark result equals the SQLite query for Canada, Mexico and China to
the dollar.

**Partners without a WITS table.** WITS has US trade with Taiwan but no tariff average, so the models used to pool
Taiwan with "the rest" at no extra duty. Its covered-shares rows also hold its imports by product group, so it now
joins the every-origin scenario, has a diversion page and a country scenario. Its old rate in each group is the
ordinary rate of its own goods, worked out from the same trade by code (section 17). Its imports by code (2023, $87.6 billion; $80.3 billion without the metals left
to section 232) are close to the WITS total for Taiwan ($89.9 billion), so in three groups the origins listed now add
up to a little more than the world total of the group, and the pooled rest is set to zero there.

**A partner with no row** keeps the coverage assumption (75% of goods, 50% to 100% in the range), and its country
and diversion pages say so.

## 16. Bound and applied rates: room to raise tariffs

Every WTO member has a schedule of promises: for each tariff line, a **bound rate**, the most it will ever charge
members. What it really charges members without an agreement is the **applied MFN rate**, and that is often well
below the bound one. The distance between the two is the **binding overhang**: how far a country can raise its
tariffs, for example to answer US duties, without breaking any promise. A country with a large overhang can
retaliate quickly and lawfully; a country whose applied rates already sit at their bindings would have to break a
commitment or find another tool. That is the first thing an analyst asks about a likely retaliator.

Some lines are **unbound**: the country made no promise on them, so there is no ceiling at all. The **share of
bound lines** (binding coverage) says how much of the schedule has a ceiling.

**Duty-free lines.** The share of a group's tariff lines whose rate is zero, for the MFN rate and for the applied
rate (which adds agreements and preferences). It is the other side of the same question: a line at zero is the
easiest to raise and the most visible when it is. The country page shows both shares by product group, from the
same WITS tables as the averages. The United States in 2023, all products: 37.72% of its lines are
duty-free at the MFN rate and 55.32% at the applied rate. Mexico: 46.9% and 79.61%, because its many agreements
free most lines for the partners they cover.

**The overhang, by hand.** From `data/wits/bound.csv`, Mexico, all products, 2022: bound rates average 34.99%,
applied MFN rates 7.24%, and 99.98% of lines are bound. Overhang = 34.99 - 7.24 = **27.75 points**: on average
Mexico could raise its tariffs to almost five times today's (34.99 / 7.24 = 4.8) and stay within its promises. China, 2021: 10.01 - 7.49 = 2.52 points. The
United States, 2021: 3.62 - 3.59 = 0.03 points, almost none.

**When no overhang is given**, and why:

- **Partly bound** (fewer than 99 lines in 100 bound). India, all products, 2021: 74.39% of lines are bound, so
  25.61% have no ceiling at all. The bound average (51.96%) is over the bound lines only, while the applied average
  (14.85%) is over every line, so 51.96 - 14.85 = 37.11 is not the room on any real set of goods. The page shows
  both averages and the unbound share instead of one figure.
- **Not comparable.** The EU (Germany's row), manufactured products, 2021: 100% bound, bound average 4.0%, applied
  4.1%. Applied rates above bound ones would break the promises, so this is not negative room: the two averages are not
  measured alike. The most likely reason is duties written per unit ("2.5 cents per kg") or bound that way, which
  the two averages handle differently; Switzerland, whose tariff is almost all per-kilo duties, shows a bound
  average of 0.0%. The source does not say which lines cause it, so the app only says the two cannot be compared.
- **No bound rate at all**: the place is not a WTO member, or the source has no schedule for it (Taiwan, for
  example, is a member, but the World Bank's series leave it out).

Across the 160 reporters with bound rates, all products: 64 are fully bound with an overhang (median 18.32 points;
Kuwait's 93.37 is the largest, the United States' 0.03 the smallest), 65 are partly bound and 31 not comparable.

**Where the numbers come from, and the limits.** WITS computes bound averages from the WTO's databases of bindings
(IDB and CTS), and the World Bank publishes them, with the binding coverage and the MFN average of the same lines and
year, as development indicators for three groups: all products, manufactured products and primary products. The
program takes, for each country and group, the latest year with a bound average and the coverage and MFN average
*of that same year*, so the two are never compared across years. These averages are simple (every line counts once)
and cover three groups only; the next part works out all 16 groups, simple and trade-weighted, from the bound rate
of every tariff line. The ceiling is on the MFN rate: retaliation aimed at the US alone is also
limited by WTO rules on treating members alike, which this figure does not judge.

**How it is built.** `scripts/refresh.py bound` stores the indicators in `data/wits/bound.csv`. In the dbt project
a staging model (`stg_wits_bound`) cleans them, the mart `binding_overhang` applies the rules above, and dbt tests
check that shares lie between 0 and 100, that every overhang is 0 or more, and (a test written for this project)
that no group with unbound lines or incomparable averages has an overhang. The bound columns and the duty-free
shares also join the WITS snapshot (section 14), so a change in a binding or a share is dated like any other. The
app applies the same rules in `tariffatlas/binding.py`, and a test checks that it agrees with the dbt mart on every
stored row. One of the map's measures colours countries by the all-products overhang.

### Every group, from the bound rate of every line: simple and trade-weighted

The three groups above are averages someone else computed. For twelve WTO Schedules (the EU's, which binds its 27
members, and those of Japan, China, India, Canada, Mexico, Korea, Brazil, Switzerland, Australia, Viet Nam and the
Separate Customs Territory of Taiwan, Penghu, Kinmen and Matsu: 38 places on the map) the program reads
the bound rate of **every tariff line** and averages them itself, by the 16 WITS product groups, in two ways.

- The **simple average** counts every line once. A line nobody trades counts as much as the busiest.
- The **trade-weighted average** counts each line by what the country really buys from the US under it (US exports
  by 6-digit code, UN Comtrade, 2025). It answers the question a negotiator asks: on the goods this country buys
  from us, how high could its duties go?

Lines come in three kinds. A line bound **ad valorem** has a rate ("12.5%", "Free" is 0). A line bound **per unit**
("3,033 yen/kl", or a compound duty) has a ceiling but no rate to average. An **unbound** line has no ceiling. Only
the first kind enters the averages; the other two are counted, and the dollars on them are shown beside the averages.
Where a 6-digit code has several lines, its dollars are shared evenly among them, because the trade is not known
line by line. The Schedules are printed in older editions of the HS codes than the 2025 trade; how the codes are
matched across editions is the subject of the part "Old code books" below.

**Four lines by hand** (the test `test_a_group_of_four_lines_one_unbound_worked_by_hand`). A group has four lines:
A at 10%, B at 20%, C at 30% and D unbound. The country buys $100 under A, $300 under B, $600 under C and $1,000
under D from the US.

| Line | Bound | US goods | Rate x dollars |
|---|---|---|---|
| A | 10% | $100 | 1,000 |
| B | 20% | $300 | 6,000 |
| C | 30% | $600 | 18,000 |
| D | unbound | $1,000 | (no rate) |

- Simple: (10 + 20 + 30) / 3 = **20%**. D is left out: it has no rate.
- Trade-weighted: (1,000 + 6,000 + 18,000) / (100 + 300 + 600) = 25,000 / 1,000 = **25%**. C, the line the country
  buys most of, pulls the average up. D's $1,000 is left out of both the top and the bottom and shown as "on
  unbound lines".
- If WITS gives the group an MFN simple average of 12% and an MFN average on US goods of 18%, the overhangs are
  20 - 12 = **8 points** simple and 25 - 18 = **7 points** trade-weighted. One line in four is unbound, more than 1 in
  100, so the group is "partly bound": the 8 and 7 points are the room on its bound lines, and the page says that
  $1,000 of US goods have no ceiling at all.

The test runs the same four lines through the PySpark job and a scratch build of the dbt mart and gets 20, 25, 8 and
7 from both.

**One real group: India, Fuels** (HS chapter 27; `test_indias_fuels_worked_by_hand_from_the_stored_lines_and_exports`).
India's Schedule has 44 lines in the chapter. 40 are unbound, crude oil, natural gas and propane among them; 4 are
bound at a rate.

| Line | What | Bound | US goods, 2025 |
|---|---|---|---|
| 2701.12.00.01 | Coking coal, ash below 12% | 20% | $1,260,650,784.50 (half of 2701.12's $2,521,301,569) |
| 2701.12.00.02 | Other bituminous coal | 55% | $1,260,650,784.50 (the other half) |
| 2701.19.00.01 | Other coal: coking coal, ash below 12% | 25% | $0 |
| 2704.00.00 | Coke and semi-coke | 25% | $19,129 |

- Simple: (20 + 55 + 25 + 25) / 4 = **31.25%**.
- Trade-weighted: (1,260,650,784.50 x 20 + 1,260,650,784.50 x 55 + 19,129 x 25) / 2,521,320,698 = **37.50%**. The 25%
  coal line nobody bought from the US weighs nothing; the 55% line weighs as much as the 20% one, because the two
  share one 6-digit code evenly.
- WITS's MFN averages for India's fuels (2023): 4.57% simple, 1.56% on US goods. Overhangs: 31.25 - 4.57 = **26.68
  points** simple and 37.50 - 1.56 = **35.94 points** trade-weighted.
- But the group is partly bound, and the page says how much: of the $14.14 billion India bought from the US in the
  group, $11.62 billion was on unbound lines: $11.51 billion under codes the Schedule prints and $0.11 billion under
  2710.12, a code it does not print (India's Schedule uses the HS of 2007) but which the WCO's correlation leads back
  to 2710.11, printed unbound. The 35.94 points are room on $2.52 billion of coal and coke; on the oil and gas India
  could charge anything.

**Why the two averages can differ a lot.** Over all products, India's bound rates average 48.89% simple and 37.38%
trade-weighted: the US sells India goods whose bindings are lower than the typical line. Korea goes the other way:
16.30% simple, **28.29%** trade-weighted, because $1.86 billion of US maize (1005.90) meets bindings of 328% and 630%,
and beef (0201.30, 0202.20) is bound at 40%. Those bindings are the out-of-quota rates; quantities inside Korea's
tariff quotas pay less, which no average of bound rates shows.

**When an overhang is left out.** The gap between the two averages is always shown. It counts as room only when:

- the group has lines bound at a rate and WITS has an MFN average for it;
- the gap is not negative. Bindings forbid an applied rate above the bound one line by line, so a negative gap means
  the two averages were not taken alike: WITS counts duties per unit at ad valorem equivalents, over its own lines,
  and weights the rate on US goods by the country's own imports by national line;
- at most 1 line in 10 (for the simple average) or 1 dollar in 10 (for the trade-weighted one) is bound per unit,
  because those lines are in WITS's average and not in the bound one.

Germany over all products shows why the two are judged apart. 1,063 of the EU's 10,324 lines (10.3%) are bound per
unit, mostly farm goods, so the simple gap (4.48 - 5.27 = -0.79) is no room. But only 0.5% of the dollars Germany
spends on US goods is on those lines, so the trade-weighted gap stands: 3.14 - 2.03 = **1.11 points**. Japan has
neither: its bound rates on what it buys from the US average 2.32%, below WITS's 4.53%, so the page says the
averages are not taken alike.

### Four more Schedules: Switzerland, Australia, Viet Nam and Taiwan

**In plain words.** A bound rate is a ceiling a country has signed at the WTO: "on this product we will never charge
more than 15%". The rate it really charges (the applied rate) is usually lower. The gap, the **binding overhang**, is
the room it has to raise the duty tomorrow without breaking its word. For an American exporter that is the risk on
the goods it sells: a country with 30 points of room can answer a US duty overnight and lawfully; one with no room
would have to break a promise first. Reading every line of a Schedule, and weighting each by what the country
really buys from the US, gives that room on the exporter's own goods instead of on an average line nobody trades.

**A real average from three lines, worked on paper** (`test_three_lines_of_viet_nam_worked_on_paper_from_the_stored_lines_and_exports`).
Three lines of Viet Nam's Schedule, each the only line of its 6-digit code, all in the Vegetable group, with what
the US sold Viet Nam under each in 2025:

| Line | Goods | Bound | US goods, 2025 | Bound x dollars |
|---|---|---|---|---|
| 1201.90.00 | Soya beans, other | 5% | $580,684,606 | 2,903,423,030 |
| 0802.51.00 | Pistachios in shell | 15% | $392,072,969 | 5,881,094,535 |
| 0808.10.00 | Apples | 10% | $52,884,912 | 528,849,120 |
| | | | **$1,025,642,487** | **9,313,366,685** |

- Simple: (5 + 15 + 10) / 3 = **10%**.
- Trade-weighted: 9,313,366,685 / 1,025,642,487 = **9.08%**. Soya beans, the cheapest binding, is what the US sells
  most of, so the weighted figure is below the simple one. The PySpark job gives the same on these three lines.

**What the four show.** Over all products, weighted by what each buys from the US in 2025:

- **Australia**: bound 6.08% against an applied 2.30% on US goods: **3.78 points** of room ($30.2 billion of US goods;
  216 lines unbound, so the group is partly bound and the room is on its bound lines).
- **Viet Nam**: bound 5.53% against 3.05%: **2.48 points** (simple averages 14.11% and 9.68%, 4.43 points). Its
  Schedule is printed in the codes of 2017; 4.62% of the dollars are matched through the WCO's tables.
- **Switzerland**: no figure, and the page says why. Its Schedule binds 6,963 of 8,476 lines in francs per 100 kg
  (semi-manufactured gold at "320.00 Fr./100 kg brut", $6.35 billion of US goods); its 1,432 lines with a rate are
  all 0%, unwrought gold among them ($38.93 billion). 36% of the dollars are on lines with no rate to average, more
  than the 1 in 10 the rule allows, so a bound average of 0% says nothing about the room on them. The next section
turns those duties into percentages.
- **Taiwan** (the WTO's "Separate Customs Territory of Taiwan, Penghu, Kinmen and Matsu"): bound 6.67% simple and
  1.95% trade-weighted, but no overhang, because WITS, where the applied rates come from, has none for Taiwan.

The UK has its own Schedule since leaving the EU, but its pages in the WTO's Consolidated Tariff Schedules list no
lines yet ("No results found"), so there is nothing to read; its country page and the map say so.

**How it is built.** `scripts/refresh.py bound_lines` reads the Schedules from the WTO's public Consolidated Tariff
Schedules pages (ttd.wto.org; no account), 25 lines a page, keeping every page in `.cache/cts`, and fetches the US
exports to the places not stored yet from UN Comtrade's public preview. In Airflow each Schedule is a task of its
own (`bound_schedule`, mapped over the twelve), paced and retried with a doubling wait; a Schedule already read is
not asked for again, and `bound_merge` writes `data/wto/bound_lines.csv` only when all twelve came in. If one failed,
the stored file is kept as it was and `data/wto/bound_gaps.csv` names the Schedule and the reason, so the averages
are never taken over some Schedules of today and some of last month. The PySpark job
`tariffatlas/spark/bound_rates.py` (the ninth task of the Databricks bundle) writes `data/wto/bound_groups.csv`. The
dbt mart `bound_rates_by_group` computes the same columns in SQL, adds WITS's MFN averages, the gaps and the
overhangs, and a dbt test holds it to the Spark file within 0.01 on all 646 rows. The country page has a table "By
product group, from the bound rate of every tariff line" and, below it, the codes matched through the correlation; the map's last measure is the trade-weighted overhang over
all products; the Tableau workbook and the Power BI model divide summed rate x dollars by summed dollars, so the EU's
27 members together are weighted by their dollars, never averaged.

### Switzerland's duties per 100 kg turned into percentages

**In plain words.** Most of Switzerland's bindings are not a percentage but a sum of money per weight: "35.00
Fr./100 kg brut" means at most 35 Swiss francs on every 100 kg of gross weight. Such a duty cannot be averaged with
percentages until it is turned into one: how many percent of the goods' price do 35 francs make? That percentage is
the **ad valorem equivalent** (AVE). The WTO's own guide for it, the draft guidelines in document TN/MA/20 (16 January
2007), divides the duty by the price of the same 100 kg, both in one currency (paragraph 6):

AVE = francs per 100 kg / (dollars per 100 kg x francs per dollar) x 100

The price per 100 kg is the **unit value**: what the US sold Switzerland under the code in 2025 (UN Comtrade's
dollars) divided by the weight Comtrade records for it, times 100. The francs per dollar are the IMF's average for
2025, 0.8313558 (its Exchange Rates dataset, the market rate averaged over the year, as paragraph 19 asks).

**Three lines worked on paper** (`tests/test_bound_unit_aves.py`):

| Line | Goods | Bound | US goods to Switzerland, 2025 | Dollars per 100 kg | Francs per 100 kg | AVE |
|---|---|---|---|---|---|---|
| 2207.1000 | Undenatured ethyl alcohol | 35.00 Fr. | $13,654,068 for 22,277,386 kg | $61.2912 | 50.95 | 35 / 50.95 = **68.69%** |
| 3304.9900 | Beauty or make-up preparations | 88.00 Fr. | $72,639,991 for 1,179,068 kg | $6,160.7974 | 5,121.81 | 88 / 5,121.81 = **1.72%** |
| 2710.1995 | Other petroleum oils | 8.00 Fr. | $59,216,298, weight estimated by Comtrade | $61.1221 (heading) | 50.81 | 8 / 50.81 = **15.74%** |

The same duty weighs very differently: a fixed sum per kilo is heavy on cheap, heavy goods (alcohol at 61 cents a
kilo) and light on dear ones (make-up at $61.61 a kilo).

**When the weight is missing or doubtful.** Comtrade flags a weight it estimated itself, and some codes have none.
The guidelines say not to trust thin or missing data (paragraph 12: no data, under US$7,500, unreliable) and to take
the unit value of a related line one level up instead (paragraph 13(b)). Each line therefore gets one of four bases,
and the file and every page say which:

1. **reported**: the code's own weight, reported (not estimated) and on at least $7,500 of goods (637 lines);
2. **heading**: the unit value of its 4-digit heading over the codes of that heading with a reported weight (642
   lines). 2710.19's own weight is Comtrade's estimate, so it takes 2710.12's $23,352,878 for 38,206,905 kg;
3. **estimated**: the code's own estimated (or small) weight when its heading has no reported one, a last step of
   this project, not of the guidelines (1,768 lines);
4. **none**: no weight at all, so no AVE, and the line keeps the reason "no weight" (255 lines).

Of the 6,889 Swiss lines bound in francs per 100 kg, 3,302 are under a code the US sold Switzerland in 2025 (247 of
them reached through the HS correlation); a code merged from several printed codes gets none, as before.

**What it changes.** Over all products, 31.01% of US goods to Switzerland now have an equivalent (3.84% on their
own reported weight, 27.17% on a heading's or an estimated one), of the 35.85% on lines bound per unit. With them the
trade-weighted bound rate is 0.22%, against WITS's MFN rate on US goods of 0.58%: the bound average sits 0.36 points
**below** the applied one, so Switzerland has no room over all, and the map says so in its note with the share
converted instead of a figure. A bound average below the applied one is not a ceiling under the duty charged: it
says these equivalents, on US export prices and net weights, come out low (see the limits below), and the most
valuable US goods to Switzerland, unwrought gold, are bound at 0% in any case. By group there is room: Fuels 15.61 points
(resting on 2710.19 at the heading's unit value; at its own estimated weight the line would be 5.38%), Food Products
3.85, Transportation 1.05, Vegetable 0.27 and Stone and Glass 0.10. The rule of the other Schedules still holds: a
group gets an overhang only when the dollars left without a percentage are at most 1 in 10.

**The limits, stated where the figures are shown.**
- Switzerland's duty is on the *gross* weight (with packing); Comtrade records the *net* weight, so the dollars per
  100 kg are too high for the duty's kilos and the AVE comes out **too low** for packed goods.
- Comtrade's US export values are FOB (at the US border); the guidelines ask for CIF prices (paragraph 18), which
  include freight and insurance, so on that count the AVE comes out **too high**.
- The unit value is that of US goods only, not of all Swiss imports; dear US varieties give a low AVE.
- TN/MA/20 is written for non-agricultural goods; it is used here for the agricultural lines too (the alcohol of
  2207.1000 among them).
- A code's dollars are split evenly over its lines, including a line in and out of a tariff quota.
- A heading mixes goods (light oils and lubricants under 2710), so a heading's unit value can be far from the line's.
- The equivalents on a heading's or an estimated weight are counted apart (`ave_fallback_share`) and shown beside the
  ones on a reported weight, never folded in silently.

**How it is built.** `tariffatlas/bound_unit_aves.py` holds the rules and the plain-Python walk; `scripts/refresh.py
bound_unit_aves` stores the weights (`data/wto/us_exports_bound_weights.csv`, from the same Comtrade answers as the
dollars) and the IMF rate (`data/wto/bound_exchange_rates.csv`) and runs the PySpark job
`tariffatlas/spark/bound_unit_aves.py`, which writes `data/wto/bound_unit_aves.csv` (the eleventh task of the
Databricks bundle and of its Terraform twin, never deployed). The dbt model `int_bound_unit_aves` computes the same
in SQL; one dbt test holds the Spark file to it within a cent (and 0.01 point), another holds every converted line to
its row of the stored Schedule, and the mart `bound_rates_by_group` adds the AVE columns. On Snowflake the Spark file
loads into `RAW.BOUND_UNIT_AVES_SPARK`, a table Terraform creates with its grants (written and planned, never
applied). In Airflow `bound_unit_aves` runs after `bound_merge`. The country page has a section "Duties per 100 kg
turned into percentages" with the group table and the largest lines; the Tableau extract and the Power BI model carry
the share converted and the room with equivalents.

### Old code books: matching a Schedule printed in an older HS edition

Every product traded has a 6-digit code of the Harmonized System (HS), the customs code book the whole world shares.
The World Customs Organization (WCO) revises the book every five years or so: a code is split when a product grows
important enough to count apart, codes are merged when their trade dwindles, and a code is renumbered when its
heading moves. The editions in force since 2002 are HS2002, HS2007, HS2012, HS2017 and HS2022.

A WTO Schedule is printed in the edition its country last converted to, and the CTS page of each says which: the
EU's, Japan's and China's are in HS2002, India's, Mexico's and Brazil's in HS2007, Canada's and Korea's in HS2012
(`data/wto/bound_editions.csv`, each with the sentence quoted). The US trade of 2025 is in HS2022. Matching the two
code for code left a sixth of the dollars on no line: 11.28% of what Mexico buys from the US, 34.13% of what China
buys, under codes the Schedule does not print.

With each revision the WCO publishes a **correlation table** (Table II): for every code that changed, the old code(s)
and the new code(s). The program stores the four tables from 2002 to 2022 as text, reads them into one row per pair
of old and new codes (`warehouse/seeds/hs_correlations.csv`, 3,244 rows, each with the page it is printed on; a dbt
test checks that both codes of every row are on that page or, for the old code, an earlier one), and walks each code
of a Schedule one edition at a time to HS2022. A code the table does not name keeps its number. Four rules then
decide the bound of a 2022 code:

- **Direct.** The Schedule prints the 2022 code itself: its own lines, as before.
- **Split (1:n).** One old code became several new ones. Each new code takes the old code's bound: the binding
  covered the whole old product, so it covers each part.
- **Renumbered (1:1).** The same product under a new number takes its bound unchanged.
- **Merge (n:1).** Several old codes became one new code. If their bounds agree, that bound; if they differ, the new
  code is taken at the **highest** bound and flagged "merged, bounds differ", with the lowest kept beside it.

**Three codes of Mexico's Schedule (HS2007) by hand** (`test_the_spark_job_converts_the_three_codes_worked_by_hand`
and `test_the_app_puts_mexicos_three_codes_on_its_lines_as_worked_by_hand`):

| 2022 code | US goods, 2025 | Old code(s) in Mexico's Schedule | What happened | Bound taken |
|---|---|---|---|---|
| 2710.12 light oils | $15,762,492,205 | 2710.11 (35%) | split into 2710.12 and 2710.20 in HS2012 (Table II 2007-2012, p. 13) | 35% |
| 4011.90 other tyres | $145,207,491 | 4011.69 (35%), 4011.99 (three lines: 20%, 35%, 35%) | merged into 4011.90 in HS2017 (Table II 2012-2017, p. 12) | 35%, flagged; range 20% to 35% |
| 8807.30 aircraft parts | $46,340,130 | 8803.30 (35%) | renumbered 8807.30 in HS2022 (Table II 2017-2022, p. 22) | 35% |

Why the highest bound for the merge? Mexico promised that no tyre under 4011.69 would pay more than 35%, and that
some tyres under 4011.99 would pay no more than 20%. The 2025 trade does not say which kind of tyre the $145 million
was. Sharing it evenly over the four old lines would give (35 + 20 + 35 + 35) / 4 = 31.25%, a figure no line
carries. Taking 35% says what Mexico could charge on most of those tyres and is honest about it: the flag tells the
reader that the true ceiling for some of them is lower, and the page shows the range. Over all three codes the
trade-weighted bound is (15,762,492,205 + 145,207,491 + 46,340,130) x 35 / 15,954,039,826 = **35%**.

**What it changes.** After the walk at most 0.11% of any Schedule's US dollars is unmatched (Japan's), against 5.26%
(India) to 34.13% (China) before. Mexico's trade-weighted bound moves from 35.10% (direct matches only) to 35.25%, so
its room over WITS's 5.51% is 29.74 points; India's moves to 37.38% (31.28 points of room) and Korea's to 28.29%
(14.69 points). A handful of codes reach no 2022 code, and the walk does not guess one: 8541.50 (other semiconductor devices) is
gone from HS2022, and the 2017-2022 table sends its goods to 8541.51 and 8541.59 only in words ("Applicable
subheadings, in particular in headings 84.22, ..."), not by naming 8541.50; HS2017's 3002.19 was deleted as empty. A
dbt test lists the only codes allowed to end this way.

The walk is written three times and held together: in SQL for the dbt model `stg_hs_chains` (a recursive query, run
on DuckDB and compiled for Snowflake), in SQL for the app's in-memory SQLite (`tariffatlas/sql/bound_chain_walk.sql`)
and in PySpark (`tariffatlas/spark/bound_rates.py`). A test holds SQLite and Spark within 0.01 points on every
place's and group's trade-weighted bound; the dbt mart is held to the Spark file by a dbt test.

### Answers already notified: rebalancing notices against US goods

The map's "rate on US goods" is the applied rate WITS publishes, a year or more old. It leaves out the duties
partners have prepared since 2025 in answer to the US ones. Those are announced at the WTO first, so the program
reads them there.

**What a rebalancing notice is.** The Agreement on Safeguards lets a member whose exports are hit by a safeguard
(an emergency duty on imports) "rebalance": suspend concessions of about the same trade, that is, raise its own
duties on the other member's goods by as much (Article 8.2). Before it does, it must tell the Council for Trade in
Goods what it proposes and on which goods (Article 12.5). The EU, the UK, India and Japan have treated the US metal
and car duties as safeguards and sent such notices; the WTO circulates them as G/L documents (the same text as
G/SG/N/12/...). A notice is a proposal. It reserves a right ("hereby reserves its right to apply the proposed
suspension from ..."); the duty is due only once the member enacts it in its own law. So every figure below is
what US goods would pay if the member applied what it notified, and the status, quoted from the notice, is printed
beside it.

**What is stored.** `scripts/refresh.py wto_notifications` reads the WTO's public search for Article 12.5 notices
from 1 January 2025 and downloads each one as a PDF from docs.wto.org (no sign-in). Of the 23 found, 18 are against
the US: the UK 10, India 4, the EU 3 and Japan 1. The other five answer someone else (the UK on Türkiye and Canada,
Brazil on the EU) or report consultations (India with the EU). For each notice the program keeps its symbol, date,
member, its status with the sentence that states it word for word (all 18 say "reserves its right", so all are
`proposed`; the reader also knows the words of a measure in force, suspended or withdrawn), the sentence giving
its form, and its list of products with the extra rate of each line. Only the EU's three lists products: G/L/1237/
Suppl.1 (108 lines, 25%), G/L/1237/Suppl.2 (1,221 lines, 25%) and G/L/1574 (4,931 lines with no rate: the EU may
choose "from among those specified in Annex I"). The UK, India and Japan reserve the right without a list, so
nothing can be added for them, and the page says so with their notice's own words.

**How a notice's rate reaches the map.** The EU lists 8-digit CN codes; the world's HS agrees with the CN to 6
digits, and US exports to the partner are known only by 6-digit code (UN Comtrade, 2025, FOB). So each list is first
matched to them by 6-digit code, and then, for the EU's members, each listed code is cut down to the part of it the
printed 8-digit lines really hold (the next part but one explains how). In each WITS product group:

- covered share = US exports the list reaches / all US exports in the group
- extra points = sum of (listed exports x the extra rate) / all US exports in the group

The extra points are the notice's duty spread over all the group's US goods, which is what a trade-weighted average
rate rises by. They are added to WITS's applied rate on US goods. The EU is one customs territory, so its notices
apply to each of its 27 members, weighted by that member's own imports from the US.

**By hand: Germany, minerals (HS chapters 25 and 26).** In 2025 the US sold Germany $375,055,496 of goods under 51
codes in these chapters. Suppl.1 lists copper ores (2603.00) at 25%: $111,876,214, a covered share of 29.83% and
25 x 0.2983 = 7.46 points. Suppl.2 lists silica sands (2505.10) at 25%: $38,555,519, 10.28% and 2.57 points.
G/L/1574 lists more minerals but names no rate, so it adds nothing. WITS's applied rate on US minerals is 0.07%; with
the two rated notices it would be about 0.07 + 7.46 + 2.57 = 10.10%. `tests/test_partner_measures.py` repeats this
from the stored files.

**Line by line for the EU: why the 6-digit match overstates, and by how much.** A 6-digit code is often split into
several 8-digit CN lines, and the EU's lists sometimes print only one of them. Matched at 6 digits, the whole code
counts as listed as soon as one line is printed, so the covered share and the points are an upper bound: they count
goods the EU did not list. US exports cannot be split below 6 digits, but the other side of the same trade can: each
EU member reports its imports from the US by CN line to Eurostat. `scripts/refresh.py eurostat_cn8` (and the Airflow
task `eurostat_cn8`) asks Eurostat's public Comext database (dataset DS-045409, no key, one call a member) for each
member's imports from the US in 2025 by 8-digit line and keeps them with the link and date in
`data/eurostat/imports_from_us_cn8.csv`: 112,285 lines with trade for the 27 members. Within each listed code the
program takes the share of the member's euros that fall on the printed lines and applies that share to the code's US
export dollars:

- listed dollars of a code = US exports under the code x (euros of its printed lines / euros of all its lines)

The currency and the valuation (euros at the EU border against dollars at the US port) cancel out, because only the
split within one code is used. Where Eurostat has no line of a listed code with trade, or keeps it confidential
(lines such as 90XXXXXX, given only by chapter: EUR 200 million of Germany's EUR 70 billion), the whole code still
counts, and the row says how many of its listed codes were measured by lines (`codes_on_lines`).

**By hand: Germany, optical fibres (9001.10).** The code has two CN lines. Suppl.2 prints only 9001 10 10, image
conductor cables, at 25%; it does not print 9001 10 90, the other optical fibres and cables. In 2025 Germany imported
from the US EUR 297,170 under the first and EUR 24,095,484 under the second, EUR 24,392,654 in all, and the US
exported $27,097,360 to Germany under the code.

| | Share of the code listed | Listed US exports |
|---|---:|---:|
| 6-digit match (upper bound): one line printed, so the whole code | 100% | $27,097,360 |
| 8-digit lines (exact): 297,170 / 24,392,654 | 1.2183% | $330,120.80 |

So $26,767,239.20 of fibres were counted as listed that the EU did not list. That is the whole difference in
Germany's Miscellaneous group under Suppl.2: the listed exports fall from $550,579,259 to $523,812,019.80 of
$7,998,337,276, the covered share from 6.88% to 6.55%, and the points the notice would add from 25 x 6.88% = 1.72 to
25 x 6.55% = 1.64. The same code is most of Romania's change. `tests/test_eu_listed_lines.py` repeats the table from
the stored files.

**The EU's new figure.** Over all products, Germany's two rated notices now add 1.71 points to WITS's 2.03% (Suppl.1
0.12, Suppl.2 1.59), 3.74% if applied, where the 6-digit match gave 1.74 points and 3.77%. Across the 27 members the
US exported $360.2 billion in 2025; Suppl.2 reaches $20.45 billion of it, not $20.73 billion, and the unrated
G/L/1574 35.27%, not 37.77% (Germany 47.11%, not 49.79%). The change is largest for Romania (2.05 to 1.65 points),
Portugal (2.30 to 2.09) and Luxembourg (7.79 to 7.60, still the most). The 6-digit figures stay beside the exact ones
on every row (`listed_usd_upper`, `covered_share_upper`, `extra_points_upper`), and the country page shows them in
brackets where they differ.

**Limits.** The split within a code comes from the member's own imports of 2025 at its border, not from US exports, so
where the US sells a member a different mix of a code's lines than the member records (goods routed through another
member, say) the split is the member's. A partner without Eurostat's lines would keep the 6-digit match, marked
`6-digit upper bound`; today every partner with a product list is an EU member. WITS weights its rate by the
partner's own imports of an earlier year and the notified points by US exports of 2025, so the sum is a guide rather
than one consistent average.

**Mirror statistics: the same split read from the US side.** Every shipment from the US to Germany is counted twice:
once by the US Census Bureau as an export, when it leaves, and once by Germany as an import, when it arrives. Trade
statisticians call the two records *mirror statistics*. They should match and rarely do: the export is valued at the
US port (FOB) and the import at the German border with freight and insurance (CIF); a ship that leaves in December
lands in January; goods can be declared for one EU country and end up in another; and, above all here, each side
classifies the goods in its own nomenclature. HS codes are the same everywhere to six digits. The next two digits are
national: the EU sets the CN's, the Census Bureau sets Schedule B's, each for its own purposes.

So the share of a code the EU's list reaches can also be read off US exports by 8-digit Schedule B line.
`scripts/refresh.py census_exports_sb8` (and the Airflow task of the same name) reads Census's December 2025 export
file, whose year to date is the whole year, free from census.gov with no key: US exports to each of the 27 members by
10-digit Schedule B number, goods made in the US and re-exports together, summed to 8-digit lines (60,974 lines, data/
census/exports_sb8.csv) and to 6-digit codes (50,346, exports_hs6.csv); a dbt test holds the lines to the code totals
to the dollar. Schedule B is also the number a US exporter files with every shipment, so this is the figure an
exporter can check against their own declarations.

To use it, each Schedule B line has to be put on the CN lines its goods can fall in. Equal digits do not mean equal
goods: CN 8518 30 10 is headphones for telephones, Schedule B 8518.30.10 telephone handsets; CN 3824 99 75 is undoped
lithium niobate wafers, Schedule B 3824.99.75 naphthenic acids. So the dbt seed `schedule_b_cn_lines` matches them by
what the two descriptions say, read by hand, and gives the reason on every row. Only codes some notice lists in part
matter (where a notice prints every CN line of a code, every Schedule B line of it is listed): 89 codes, 557 pairs.
Each Schedule B line gets one of four rules: the national digits agree (same digits, same goods: Schedule B
7307.22.10 and CN 7307 22 10 are both stainless sleeves), same goods with other digits (Schedule B 0713.33.30, navy
beans not for sowing, is CN 0713 33 90), the line spans several CN lines (Schedule B's "whiskies except bourbon" take
in the CN's other whisky), or Schedule B does not split the code at all (9001.10.00 is all of 9001.10). A CN line only
a place can make, Scotch whisky, Calvados, wine produced in the EU, is left out of the US lines it would otherwise
fall in, since a good made in the US cannot be one; the seed says so and states the line's re-exports, which could
be (of Schedule B 2208.30.90 to the EU, $50,979,550 of $409,057,385).

Then, for each notice, a Schedule B line is listed when every CN line its goods can fall in is printed, not listed
when none is, and undecided when it spans printed and unprinted lines. An undecided line counts whole, as the 6-digit
match counts a code, and the mart says how many dollars that is (`undecided_usd_us`). The US side's share of a code is
(listed + undecided dollars) / all its Census dollars, and, like the partner side's, it is applied to Comtrade's
dollars for the code, so the two shares are weighted alike.

**By hand: two of Germany's codes on both sides.** Optical fibres (9001.10), Suppl.2:

| | Lines | Share of the code listed |
|---|---|---:|
| Partner side (Eurostat, euros) | 9001 10 10 image conductor cables EUR 297,170 printed; 9001 10 90 other EUR 24,095,484 not | 1.22% |
| US side (Census, dollars) | one line, 9001.10.00, $27,091,385: it spans both CN lines | 100% (counted whole) |
| Gap | | 98.78 points |

Schedule B simply does not split optical fibres, so the US side cannot see what the EU listed and falls back to the
whole code. Threaded stainless steel fittings (7307.22), Suppl.1, where both sides split the same way:

| | Sleeves (listed) | Elbows and bends (not listed) | Share of the code listed |
|---|---:|---:|---:|
| Partner side: Germany's imports, CN 7307 22 10 / 90 | EUR 1,959,622 | EUR 9,437,724 | 17.19% |
| US side: US exports, Schedule B 7307.22.10 / 50 | $15,434,509 | $3,657,267 | 80.84% |
| Gap | | | 63.65 points |

The same trade, recorded at the two borders, is mostly elbows in Germany's books and mostly sleeves in the US's. On
Germany's $19,091,776 of these fittings that is $3,282,576.86 listed on one side and $15,434,509 on the other. Neither
record is the true one, and nothing in the data says which; the page shows both and the gap, so an analyst sees the
disagreement instead of trusting one figure. `tests/test_mirror_shares.py` repeats both tables from the stored files.

**What the US side shows over all.** Schedule B rarely splits a code the way the CN does. Of the US exports to the
27 in codes G/L/1574 lists only in part, $19.40 billion sit in Schedule B lines that span listed and unlisted CN
lines, $1.11 billion in lines decided as listed and $0.16 billion in lines decided as not listed. So the US side lands
close to the 6-digit upper bound: across the 27, G/L/1574 reaches 35.27% of US exports on the partner side, 37.73% on
the US side and 37.77% at 6 digits; Suppl.2 5.68%, 5.76% and 5.76%; Suppl.1 0.30%, 0.31% and 0.32%. For Germany the US
side is 0.50% (Suppl.1), 6.46% (Suppl.2) and 49.74% (G/L/1574) against 0.48%, 6.37% and 47.11%. The points the map
adds stay those of the partner side, which can split every listed code; the US side is the check beside them.

**How it is built.** The notices and lines are stored in `data/wto/` and the CN lines in `data/eurostat/`; the dbt
staging models `stg_wto_notices`, `stg_wto_notice_lines`, `stg_us_exports_hs6` and `stg_eurostat_cn8` read them,
`int_eu_listed_codes` gives each listed code's share under its printed lines, `int_eu_listed_codes_us_side` the same
on the US side (from `stg_census_exports_sb8` through the seed `schedule_b_cn_lines`), and the mart
`partner_measures_on_us` does the matching, each row marked `CN lines, partner side` (rows kept from before 17
December 2026 say `8-digit lines`) or `6-digit upper bound`, with `basis_us` `Schedule B lines, US side`. dbt tests hold every listed code to a
real 6-digit code of the HTS, the covered share between 0 and 100%, the listed dollars to at most the exports and
never above the 6-digit match, and the groups to add up to all products. The PySpark job `eu_listed_lines` sums the
printed lines' euros by code and by product group beside the 6-digit match (`data/eurostat/listed_codes.csv` and
`listed_groups.csv`: Germany's Suppl.2 reaches EUR 3.71 billion of its imports from the US line by line, EUR 3.77
billion by 6-digit code), and a test holds the mart to it within a cent for every member and notice. On Snowflake
the notices' lines and the CN lines land in typed RAW tables that Terraform creates (written, never applied); the
Spark job is the eighth task of the Databricks job (written, never deployed); and Airflow runs the refreshes as the
tasks `wto_notifications`, `eurostat_cn8` and `census_exports_sb8`; Census's lines land in `RAW.CENSUS_EXPORTS_SB8`
and `RAW.CENSUS_EXPORTS_HS6` (written, never applied). The map's measure "rate on US goods plus the extra duty notified to the WTO" and the country page
show the sum with its notices; Tableau and Power BI carry the notice as a dimension, and a Python test follows the
Power BI measure to the app's figure within 0.01 points for every partner and group.

## 17. Taiwan's own ordinary rate: simple and trade-weighted averages

Taiwan has no US trade agreement, so its goods pay the US **ordinary rate** (column 1 general, the MFN rate), set
line by line in the schedule. WITS publishes no average of it for Taiwan. Until now the scenarios borrowed the US
average over goods from all origins, but Taiwan does not sell what the world sells: in 2023, $61.5 billion of its
$87.6 billion sold to the US by code was machinery and electronics, mostly computers and chips at 0%. So the
Spark job (`tariffatlas/spark/ordinary_rates.py`) now also works out the ordinary rate of each partner's own goods,
and a plain SQL query over SQLite (`tariffatlas/sql/ordinary_rates.sql`) works out the same figure; a test checks
that the two agree to a hundredth of a point in every group of every partner.

**Two kinds of average.**

- The **simple average** counts every 8-digit subheading the partner sells once, whatever it is worth. It describes
  the schedule the partner meets.
- The **trade-weighted average** counts each subheading by the dollars sold under it. It is the duty on what is
  really bought, so it is the one the scenarios start from. Its weakness: a very high rate chokes off trade, so the
  goods it stops barely count.

**By hand: three subheadings, two groups** (the test `tests/test_ordinary_rates.py` uses these numbers).

| Subheading | Group | Trade | Ordinary rate |
|---|---|---|---|
| 0709.99.10 (vegetables) | Vegetable | $1,000 | 11.3% |
| 0805.10.00 (oranges) | Vegetable | $3,000 | Free = 0% |
| 8504.40.95 (power converters) | Machinery and electronics | $2,000 | 1.5% |

- Vegetable, simple: (11.3 + 0) / 2 = **5.65%**.
- Vegetable, trade-weighted: (1,000 x 11.3 + 3,000 x 0) / (1,000 + 3,000) = 11,300 / 4,000 = **2.825%**. The free
  oranges are three quarters of the trade, so the weighted average is half the simple one.
- Machinery and electronics: one subheading, so both averages are **1.5%**.

**From 6 digits to 8.** Trade is known by 6-digit code and the rate is set on 8-digit subheadings, so a code's trade
is split evenly over its subheadings, as for the covered shares. $600 of code 0709.99 with three subheadings is
$200 under each.

**Rates that are not a percentage.** About one rate in ten in chapters 1 to 97 is per unit (1.9 cents per kilogram
of honey), compound (30.9 cents per kilogram plus 14.9%) or a sentence. A rate per kilogram becomes a percentage
only with the price per kilogram, so `ordinary_rates.py` counts its trade apart and leaves it out of the first pair of
averages, and the country page lists each such subheading with its rate, its trade and its share of the group. The
next subsection turns most of them into percentages from the quantities Comtrade reports, and gives a second pair of
averages that includes them. In the example above with those $600 of 0709.99: .05 at 30.9 cents per kilogram plus 14.9% is
left out ($200, a third of the group), and the average is over .10 (11.3%) and .14 (Free): 5.65% either way. Only
"Free" and a plain percentage such as "6.8%" count as ad valorem; "2.5% on the value of the lead content" does not,
since it is not a share of the goods' value.

**What it gives for Taiwan** (2023, `.venv/bin/python scripts/results.py`, section 6):

| Group | Trade by code | Simple | Trade-weighted | US MFN, all origins (WITS 2023) | Trade not averaged |
|---|---|---|---|---|---|
| Machinery and electronics | $61.5 billion | 1.43% | 0.29% | 0.94% | 0.0% |
| Metals | $7.3 billion | 1.87% | 3.20% | 1.79% | 2.4% |
| Footwear | $0.1 billion | 11.57% | 4.59% | 11.95% | 13.5% |
| Fuels | $0.6 billion | 2.20% | 4.14% | 1.54% | 71.2% |
| All groups | $87.6 billion | 3.99% | 0.98% | 2.59% | 1.12% |

Over all groups, the rate on what Taiwan really sells is 0.98%, under half the 2.59% of US imports from everywhere.
Footwear shows why the weights matter: the 166 footwear subheadings Taiwan sells at a percentage rate average 11.57%, but its sales lean to the
cheaper-taxed ones, so the duty it pays is 4.59%. Heading 9903.05.76 sets 10% *in total*, absorbing the ordinary
rate, so at the all-origin 11.95% it added nothing to footwear; at 4.59% it adds 5.41 points. Fuels is the warning:
71.2% of that trade is at rates per barrel or litre, so its 4.14% describes under a third of the group.

Taiwan's country scenario (heading 9903.05.76, $80.3 billion in the scenario once metals are left to section 232)
starts from the trade-weighted average *with* the ad valorem equivalents of the next subsection. It gives lost sales
of $5.32 billion (5% to 95%: $3.81 to $6.60 billion), against $4.92 billion at the all-origin rates (and $5.34 billion
on the ad valorem lines alone, before the equivalents). Of the $0.40 billion difference, $0.20 billion is machinery
and electronics (a total duty of 10% adds 9.70 points on a 0.30% rate and only 9.06 on a 0.94% one) and $0.18
billion transport equipment (2.28% against 4.51%); textiles and footwear, where the all-origin average was above 10%
and the duty added nothing, now add $0.04 and $0.01 billion. Food products go the other way (-$0.02 billion): with
its rates per unit counted, Taiwan's food pays 7.54%, above the 5.86% from all origins, so the duty adds less.

The same file has the averages for the eight partners that have WITS tables; their scenarios keep WITS, which gives
applied rates with their agreements, and the page shows the averages from trade by code beside them.

### Ad valorem equivalents: rates per unit as percentages

A rate of 1.9 cents per kilogram of honey cannot be added to a rate of 6% on something else until it is written as a
percentage of the price. The standard way, used by the WTO and the World Bank's WITS, is the **ad valorem equivalent**
(AVE): the duty per unit divided by the value of one unit.

    unit value  = trade / quantity x FOB / CIF   (dollars per kilogram, per item, per dozen or per liter)
    AVE         = duty per unit / unit value x 100  +  the percentage part of a compound rate

(FOB / CIF puts Comtrade's CIF price on the customs value duty is charged on, code by code; see "Like for like" and
"Freight by code" in section 13.)

The quantity comes from UN Comtrade, which gives with each 6-digit code its **net weight** in kilograms and a
**quantity** in one unit, named by a code (5 = items, 7 = liters, 8 = kilograms, 11 = dozens). The reader keeps both
(`net_wgt_kg`, `qty`, `qty_unit_code` in `data/comtrade/partners/*.csv`). The Spark job
`tariffatlas/spark/unit_values.py` then takes each subheading of `non_ad_valorem.csv`:

1. It reads the rate (`tariffatlas/unit_rates.py`): an amount in cents or dollars per kg, each, doz. or liter,
   with or without "+ N%". "$1.035/kg + 17%" is $1.035 a kilogram and 17%.
2. It takes the quantity of the code **in the rate's unit**, and only from a figure really in that unit: the net
   weight for kg; Comtrade's quantity for items and liters only when its unit code is items or liters; for dozens,
   dozens, or items divided by 12. A rate per item on a code Comtrade counts in kilograms gets **no AVE**: turning
   kilograms into items would need a weight per item, which would be a guess.
3. Unit value and AVE as above, with the unit value scaled from CIF to FOB by the code's own FOB / CIF from
   Census's import charges (the partner's where Census has no line; "Freight by code" in section 13).

Anything it cannot convert stays apart, with its reason, in `data/comtrade/unit_values.csv` and on the country page:
a rate in another form (per kilogram of sugar or metal content, per pair, per barrel, per proof liter, a watch's
case and battery rated separately) or a code counted in another unit.

**One line by hand** (Canada, 2023; the test `test_a_worked_line_of_the_stored_data` checks it against the stored file).
Subheading 0403.20.50, yogurt over the quota, has the ordinary rate **$1.035/kg + 17%**. Comtrade gives code 0403.20:
$62,388,453 for 4,765,209 kg.

- Unit value at CIF: 62,388,453 / 4,765,209 = $13.0925 a kilogram. Census's lines of 0403.20 from Canada carry
  $260,166 of charges on $62,128,287 of customs value, so the code's FOB / CIF is 62,128,287 / 62,388,453 =
  0.995830 (it crosses the border by truck; Canada's over all goods is 0.976493), and at FOB: 13.0925 x 0.995830 =
  **$13.0379 a kilogram**.
- Specific part: 1.035 / 13.0379 x 100 = **7.938%** (7.905% at CIF, 8.096% on Canada's one ratio).
- AVE: 7.938 + 17 = **24.938%** (24.905% at CIF, 25.096% on Canada's one ratio).
- Code 0403.20 has four subheadings (in-quota at 20%, two at 20% and 17%, and this one), so its $62.4 million is
  split $15,597,113.25 each, and the $13.09 is the price of all yogurt from Canada, in and over the quota. The line is
  marked **spread**: a 6-digit unit value used for an 8-digit line. If over-quota yogurt is dearer than the average,
  its true AVE is lower. (Canadian goods enter under USMCA; this is the MFN rate, shown for comparison.)

**A group average with AVEs, by hand** (`tests/test_unit_values.py`). A Vegetable group with 0709.99.05 at 30.9 cents
per kg + 14.9% ($200 of trade; its code sold $600 for 150 kg, so $4.00 a kg), 0709.99.10 at 11.3% ($200), 0709.99.14
Free ($200) and 0805.10.00 Free ($3,000):

- AVE of 0709.99.05: 0.309 / 4.00 x 100 + 14.9 = 7.725 + 14.9 = **22.625%**.
- Ad valorem only: simple (11.3 + 0 + 0) / 3 = 3.77%; weighted 200 x 11.3 / 3,400 = 0.66%.
- With the AVE: simple (11.3 + 0 + 0 + 22.625) / 4 = **8.48%**; weighted (2,260 + 200 x 22.625) / 3,600 = 6,785 /
  3,600 = **1.88%**. One line in four, and the weighted rate nearly triples.

The two averages with AVE sit in `ordinary_rates.csv` beside the ad-valorem-only ones (`simple_average_with_ave`,
`weighted_average_with_ave`), computed from the group totals:

    simple with AVE    = (simple x ad valorem lines + sum of AVEs) / (ad valorem lines + AVE lines)
    weighted with AVE  = (weighted x ad valorem trade + sum of trade x AVE) / (ad valorem trade + AVE trade)

**The same in SQL.** `tariffatlas/sql/unit_values.sql` computes every AVE again over SQLite, from the same rate parts
and Comtrade figures, and a test checks that Spark and SQLite give an AVE on the same lines and agree within 0.01
points; on the stored data they agree on all 6,708 lines.

**What it gives** (nine partners, 2023). Of the 6,708 subheadings at rates that are not a percentage ($190.5 billion
of trade), 4,446 get an AVE ($42.2 billion): 3,939 per kilogram, 341 per item and 166 per liter; 3,823 of them are
spread. 541 lines ($1.5 billion) are left out because Comtrade counts the code in another unit or gives no weight.
Most of the dollars left out are crude oil and other fuels at cents per barrel (164 lines, $139.4 billion): Comtrade
reports them in kilograms, and a barrel's weight depends on the oil. For Taiwan (`scripts/results.py`, section 6), 344
of its 587 subheadings at rates per unit ($0.39 of $0.98 billion) get an AVE; over all groups its simple average goes
from 3.99% to 4.16% and the weighted one from 0.98% to 1.01%. The change is in the groups the rates per unit sit in:

| Taiwan, 2023 (AVEs at FOB, Taiwan's FOB / CIF 0.9759) | Simple, ad valorem only | Weighted, ad valorem only | Simple with AVE | Weighted with AVE |
|---|---|---|---|---|
| Food products | 6.94% | 5.71% | 8.05% | 7.61% |
| Vegetable | 4.13% | 2.36% | 2.98% | 1.87% |
| Textiles and clothing | 8.88% | 7.32% | 9.18% | 7.56% |
| Footwear | 11.57% | 4.59% | 11.46% | 4.94% |

Rates per unit cut both ways: a fixed amount per kilogram is a high percentage on cheap goods (food) and a low one on
dear goods (seeds for sowing, at fractions of a cent per kilogram on seed worth thousands of dollars a kilogram).

**Limits.** The unit value is the code's average, before duty, brought to the US customs value by one ratio for
the whole partner; a code that mixes cheap and
dear goods gives each the same unit value. Comtrade estimates some net weights. An AVE describes 2023 prices: if
prices fall, the same cents per kilogram is a higher percentage.

### The same AVE from each subheading's own price (Census, 8 digits)

An ad valorem equivalent is only as good as the unit value under it. Comtrade gives one unit value per 6-digit code,
so every 8-digit subheading below the code is divided by the same price, even when the subheadings are cheap and dear
versions of the good (bulk and bottled spirits, table wine and fortified wine). The US Census Bureau publishes the
same imports at 10 digits, with the quantity in the unit the schedule names for each line (kilograms, number, dozens,
liters, **proof liters**, **barrels**, **pairs**, **square meters**, **gross**, **thousands**, **content kilograms**).
The fourth Spark job, `tariffatlas/spark/unit_values_hts8.py`, uses them:

1. `python scripts/refresh.py census_units` reads the December 2025 monthly file (`IMP_DETL.TXT` with each line's
   quantities 1 and 2, `CONCORD.TXT` for their units, `COUNTRY.TXT` for the country) and keeps, for every country,
   the 10-digit lines under the 1,236 subheadings whose rate is not a percentage, summed over districts and programs:
   21,431 rows for 179 partners, all of 2025 (`data/census/imports_hts10_units.csv`).
2. The job adds those lines up to the 8-digit subheading (the first 8 digits of the 10-digit number), but only the
   lines that have a quantity in the rate's unit. A barrel is 42 US gallons, so liters can become barrels by that
   definition; kilograms cannot (that needs the oil's density) and liters cannot become proof liters (that needs the
   alcohol strength). The stored files state neither, so such a line would be listed with that reason. The same
   rule covers the other units: pairs from Census's pairs (or dozen pairs x 12), square meters from square meters,
   gross from gross (or items / 144), thousands from thousands (or items / 1,000), and a kilogram of a metal content
   only from Census's content kilograms, never from the net weight of the ore.
3. Unit value and AVE as before, from the subheading's own value and quantity. A rate of two amounts, such as grape
   must at 4.4 cents per liter + 31.4 cents per proof liter, is charged on both of Census's quantities.

**One line by hand** (Mexico, `tests/test_unit_values_hts8.py`). Subheading 2204.21.80, wine over 14% alcohol in
containers of 2 liters or less, pays **16.9 cents per liter**. Census has two 10-digit lines under it: 2204218030,
372,829 liters for $972,349, and 2204218060, 2,683 liters for $48,923.

- Value and quantity: $972,349 + $48,923 = $1,021,272 for 372,829 + 2,683 = 375,512 liters.
- Unit value: 1,021,272 / 375,512 = **$2.7197 a liter**.
- AVE: 0.169 / 2.7197 x 100 = **6.21%**: the duty is about 6 cents on every dollar of this wine.
- From the whole 6-digit code 2204.21 (all wine in small containers, $5,980,002 for 574,679 liters in Comtrade, so
  $10.41 a liter) the same 16.9 cents was **1.62%**. The dearer table wines of the code hid how heavy the duty is on
  the cheap fortified wine of this subheading.

The same test works a rate per kilogram (Mexican men's shirts of 6205.30.15 at 49.6 cents/kg + 19.7%: 4,530 kg for
$218,863, so $48.31 a kg and an AVE of 1.03 + 19.7 = 20.73%) and one per proof liter (Mexican ethyl alcohol under
80% of 2208.90.80 at 21.1 cents per proof liter: 842,092 proof liters for $7,664,090, so $9.10 a proof liter and an
AVE of 2.32%). Crude oil now has one too: Mexico's 2709.00.10 at 5.25 cents a barrel, 92,832,201 barrels for
$5,714,116,157, is $61.55 a barrel and an AVE of **0.085%**.

### A shoe, a square meter of glass and a kilogram of molybdenum

Some of the highest ordinary US rates are written per pair, per square meter, per gross, per thousand or per kilogram
of what the goods contain. Footwear with rubber or plastic uppers pays 90 cents a pair **plus** 20% or 37.5% of the
value. Comtrade counts shoes in kilograms, so the AVE by code could not convert them and the averages left them out,
exactly where the duty is largest. Census counts them in pairs, so the AVE by subheading can.

**A shoe, worked to the cent** (Brazil, 6402.99.80, other footwear with outer soles and uppers of rubber or plastics,
**90¢/pr. + 20%**; `tests/test_unit_values_hts8.py`). Census has two 10-digit lines from Brazil in 2025: 6402998061,
4,596 pairs for $43,846, and 6402998091, 2,315 pairs for $23,466.

- Value and quantity: $43,846 + $23,466 = $67,312 for 4,596 + 2,315 = 6,911 pairs.
- Unit value: 67,312 / 6,911 = **$9.7398 a pair**, call it $9.74.
- Duty on one pair: the specific part is **$0.90**; the ad valorem part is 20% of $9.7398 = **$1.9480**, about $1.95.
  Together **$2.85** a pair (0.90 + 1.9480 = 2.8480).
- AVE: duty / value = 2.8480 / 9.7398 = **29.24%**, or with the formula 0.90 / 9.7398 x 100 + 20 = 9.24 + 20.
  The 90 cents alone adds more than 9 points on top of the 20% for a pair at this price; on a $40 pair it would add
  2.25 points. A fixed amount per unit weighs most on cheap goods.
- On the whole line: 0.90 x 6,911 + 0.20 x 67,312 = $6,219.90 + $13,462.40 = $19,682.30 of duty on $67,312, the
  same 29.24%.

**A square meter** (China, 7005.21.10, colored float glass under 10 mm, **14.5¢/m2 + 0.4%**): 837,844 + 28,688 =
866,532 m2 for $3,585,905 + $154,976 = $3,740,881, so $4.3171 a square meter and an AVE of 0.145 / 4.3171 x 100 +
0.4 = 3.36 + 0.4 = **3.76%**. On the stored data every subheading per square meter that Census reports is float glass
(7005); none of the carpets and textiles in the schedule is written per square meter on the lines these partners sold.

**A kilogram of content** (Canada, 2613.10.00, roasted molybdenum ores, **12.8¢/kg on molybdenum content + 1.8%**).
Census reports 65,318 kg of ore holding **40,498 content kilograms** of molybdenum, for $1,339,188. The duty is on
the molybdenum, so the unit value is per kilogram of it: 1,339,188 / 40,498 = $33.07, and the AVE 0.128 / 33.07 x 100
+ 1.8 = 0.39 + 1.8 = **2.19%**. Dividing by the net weight instead ($20.50 a kg of ore) would give 2.42%, a duty
charged on ore that is not molybdenum. Where Census gives only the net weight of such a line, the line gets no AVE
and says why. Raw cane sugar of 1703 is converted from Census's kilograms of total sugars, and wool of 5101 and 5102
from its clean yield kilograms. No rate per kilogram of butterfat is among the lines these partners sold.

### A watch, a ton of barytes, canned beans and two metals

**What an ad valorem equivalent is, with a watch.** "Ad valorem" means "by value": a 5% duty takes 5 cents of every
dollar. Many US rates are not written that way. A cheap wrist watch of 9102.11.30 pays **44 cents each, plus 6% of
the value of its case, 2.8% of its strap and 5.3% of its battery**. To compare that with a plain percentage, add up
what a year's imports really paid and divide it by what they were worth. That share is the ad valorem equivalent.

Importers of watches declare each part on its own 10-digit line, so Census reports them apart: suffix 10 the
movement (one per watch, so its count is the number of watches), 20 the case, 30 the strap, band or bracelet, and then
the battery. China, 2025 (`tests/test_unit_values_hts8.py`):

| Line | What it is | Quantity | Value | Duty |
|---|---|---|---|---|
| 9102113010 | movements | 707,615 | $1,330,451 | 44¢ x 707,615 = $311,350.60 |
| 9102113020 | cases | 10,676 | $96,238 | 6% = $5,774.28 |
| 9102113030 | straps, bands, bracelets | 1,286,241 | $2,825,497 | 2.8% = $79,113.92 |
| 9102113040 | batteries | 1,375 | $13,033 | 5.3% = $690.75 |
| | all four | | **$4,265,219** | **$396,929.55** |

- AVE: 396,929.55 / 4,265,219 x 100 = **9.31%**. The watches average $6.03 each (4,265,219 / 707,615), so the 44
  cents alone is 0.44 / 6.03 = 7.30 points of it. On a Swiss watch of the same subheading (103,978 watches for
  $6,850,399, $65.88 each) the same rate comes to **1.42%**: a fixed amount per watch weighs most on cheap watches.
- Before, these lines were listed apart, as "a rate on the case of a watch", and left out of the averages. 517
  watch lines now have an AVE ($5.19 billion of trade at Comtrade's split), 2.65% weighted by trade.
- The stored schedule prints no 10-digit lines under the watch subheadings, so the order of the parts is the one the
  stored Census file shows; a test checks that every watch line it holds (headings 9101, 9102 and 9108) has a suffix
  the subheading's rate names. Clocks and clock movements (9103 to 9106, 9109, 9110) number their lines another way,
  so their 429 lines keep the reason.

**A ton** (China, 2511.10.50, natural barium sulfate, **$1.25 a metric ton**). Census counts it in tons (or in kilograms,
divided by 1,000): 151,125 tons for $23,187,636, so $153.43 a ton and an AVE of 1.25 / 153.43 x 100 = **0.81%**.
21 lines per ton (sugar beet and cane, barytes, vegetable materials of 1404.90.20) now have one.

**Canned beans** (China, 2005.51.20, shelled black-eye cowpeas, **1.5 cents a kg on the entire contents of the
container**). The entire contents are the beans with their liquid, without the can: what Census's net kilograms weigh.
44,137 kg for $68,143 is $1.54 a kg and an AVE of 0.015 / 1.54 x 100 = **0.97%**. 139 such lines have one now. Two
other forms stay apart, each with its reason: a rate **on drained weight** (canned mushrooms, olives) is charged on
the solids without the liquid, which the net weight overstates (643 lines), and a rate **on contents and container**
(olive oil in small containers) on the weight with the container, which the net weight leaves out (126 lines).
Neither weight is in the stored files, and guessing a share would invent data.

**Two metals** (Canada, 2620.19.60, ash and residues, **0.7 cents a kg on copper content + 0.7 cents a kg on lead
content**). The schedule gives the subheading one 10-digit line per metal (.10 copper kg, .20 lead kg, .30 zinc kg),
so each metal's content is reported on its own line. Canada's only line is lead: 91,634 kg of lead for $6,350. Duty
0.007 x 91,634 = $641.44, and the AVE 641.44 / 6,350 x 100 = **10.10%**: the ash is cheap for the lead it holds. A
partner whose only line is zinc (Mexico, Saudi Arabia) gets no AVE, with the reason that neither charged metal is
reported.

**What it gives** (217 partners, the subheadings of `non_ad_valorem.csv`). Of 39,354 lines ($328.7 billion of trade
at Comtrade's split), 11,784 get an AVE by subheading ($277.2 billion): 7,797 per kilogram, 1,260 per liter, 937 per
item, 517 watches by their parts ($5.19 billion) and 6 watch movements charged only by percentages, 368 per barrel
($198.0 billion of fuels), 232 per pair ($2.03 billion), 139 per kilogram of the entire contents of a can, 123 per
dozen, 96 per proof liter, 84 per gross, 55 per square meter, 50 per kilogram of a metal content, 34 per thousand,
28 per kilogram of sugars, 25 per line per gross, 21 per ton, 10 per clean kilogram, one on two metals and one of
two amounts. Weighted by trade, the AVE of the 232 footwear lines per pair is **41.46%**. The AVE by code reached
more lines (27,370) but fewer dollars ($80.3 billion), because it had no barrels. 24,227 lines ($42.6 billion) have
no Census imports from that partner in 2025: Comtrade's even split gives every subheading of a code a share, but many
were not bought at all. The other 3,343 keep a reason: 1,986 are rates of another form (on the jewels of a clock, a
rifle and its telescopic sight, "the rate applicable to" another article, sugar by degree), 643 are per kg on
drained weight, 429 charge the parts of a clock, 126 are per kg on contents and container, 90 are counted in pieces
instead of items, 47 watch lines have no movement line to count the watches, 19 are sugars Census counts only in
kilograms, 2 report neither metal a two-metal rate charges and 1 has no quantity. Where both levels give an AVE
(9,016 lines), they differ by more than a point on 2,045 and by more than five on 630. On the stored data every
barrel and proof-liter line Census counts is in barrels or proof liters, so no line needed a density or a strength;
the rule is tested on a small schedule.

The averages go into `ordinary_rates.csv` as four more columns (`ave_hts8_usd`, `ave_hts8_lines`,
`simple_average_with_ave_hts8`, `weighted_average_with_ave_hts8`) by the same formulas, with the same Comtrade trade
weights, so the two sets differ only by the AVEs and the lines that have one. Footwear shows the difference: China's
weighted average with AVE is 10.93% by code and **13.35%** by subheading, Vietnam's 12.01% and **14.40%**, because the
per-pair lines now count. Watches do the same for Switzerland: its miscellaneous group (chapters 90 to 99) was
covered 58.0% by subheading with a weighted average of 0.63%; with the watch lines it is covered 99.8% and averages
**1.37%**. `tariffatlas/sql/unit_values_hts8.sql` computes the same AVEs in SQLite (the watches and the two metals
line by line, from a table of what each 10-digit suffix owes), and a test holds Spark and SQLite to 0.01 points on
every line (they agree on all 11,784).

**Which averages a scenario starts from.** A finer unit value is better, but only if it covers about as much of the
trade. Three more columns say how much each covers and which one is used:

    covered_share_with_ave       = (ad valorem trade + trade with an AVE by code) / imports x 100
    covered_share_with_ave_hts8  = (ad valorem trade + trade with an AVE by subheading) / imports x 100
    scenario_basis               = subheading, when the averages by subheading exist and cover at least
                                   covered_share_with_ave - 1 point; otherwise code

The tolerance is one percentage point of the group's trade (`unit_rates.SCENARIO_TOLERANCE`). Of 2,802 partner and
group rows, 2,319 start from the averages by subheading, 480 keep those by code and 3 have neither. For Taiwan, the one
partner whose country scenario runs on its trade by code, food products keep the code averages (7.54%: the
subheading ones cover 78.3% of the group's trade against 92.7%) and so do vegetable products (90.0% covered
against 100.0%); footwear takes the subheading average, **5.22%** instead of 4.94% (97.1% covered against 96.0%), and fuels
2.22% instead of 4.33% (63.4% covered against 30.7%: Census counts Taiwan's fuels in barrels, Comtrade only in
kilograms). Taiwan's lost sales in the scenario barely move, $5.3169 billion against $5.3169 billion by code
($0.06 million less): fuels owe no country-wide duty, footwear is a small group for Taiwan, and the groups that weigh
most (machinery, transport) have no rate per unit worth counting. The country page shows both coverages and, in the
column "Scenario starts from", which average it used and why.

**Limits.** Census's year is 2025 and Comtrade's trade weights are 2023, so a subheading's AVE describes 2025 prices.
Census values are customs values; lines with value but no quantity (Census estimates low-value shipments without
one) are left out of the unit value.

**Running it on Databricks.** The five Spark jobs (covered shares, ordinary rates, unit values by code, unit values
by subheading, and the exclusive parts of each set of lists of section 18) each take `--base`, a folder laid out like `data/`; locally it is `data/` and
`python -m tariffatlas.spark` runs the five in one Spark session in local mode. `databricks.yml` and
`resources/trade_by_code_job.yml` are a Databricks asset bundle: one job of five tasks on one job
cluster (the list sets wait only for the covered shares), each a small file of `spark/jobs/` that takes the
cluster's Spark session and points `--base` at a Unity Catalog volume. The bundle was written and is checked by
tests (its tasks, their order, that each entry point exists and runs in local mode), but it has never been deployed
to a Databricks workspace.

## 18. Product-list duties: a duty on part of a group

Most US duties in force today are not on a country's goods in general but on **lists of products**: section 232
puts 50 points on steel, aluminium and copper articles from every origin (heading 9903.82.02), 25 on passenger
vehicles and their parts (9903.94.01 and 9903.94.05), 10 on softwood timber and lumber and 25 on upholstered
wooden furniture and kitchen cabinets (9903.76.01 to .03), 25 on medium- and heavy-duty trucks and their parts and
10 on buses (9903.74.01, .08 and .02), 25 on certain advanced chips (9903.79.01) and a total of 100% on patented
medicines (9903.04.60); section 301 puts 25 or 7.5 points on four lists of Chinese goods (9903.88.01, .02, .03 and
.15) and, since the 2024 review, 25, 50 or 100 points on eight more (9903.91.01 to .08 and .11: steel, aluminium and
critical minerals, solar cells, electric vehicles and syringes, semiconductors, graphite, magnets and batteries,
respirators and masks, medical gloves, tungsten); and section 232 puts 100 points on drones, their docking stations
and the parts of drones over 25 kg, 25 on drones without thermal imaging (9903.08.21 and .22, note 43). The heading
says only "as provided for in U.S. note 16"; the codes are in the note. The refresh reads 31 such lists from the
chapter 99 PDF, 11,366 codes in all (the last two, 9903.08.23 and .24 of note 43(d), are the drones of the UK and of
the EU, Japan, Korea, Switzerland, Liechtenstein and Taiwan whose parts are certified to come from those countries or
the US; note 43(d) prints no code of its own, so they take the 16 codes of subdivision (c))
(`tariffatlas/sources/list_notes.py`; one more, 9903.91.04 on disposable face masks, ended on 1 January 2026), and a dbt model on DuckDB matches them to each partner's US imports by code
(`warehouse/models/marts/scenario_list_coverage.sql`). The result, kept with its date in
`data/history/scenario_list_coverage.csv`, says for each heading, partner and product group how many dollars the list
really names.

**Finding the dollars on a list, by hand** (the test `tests/test_list_coverage.py` builds exactly this with dbt). One
heading, 9903.82.02, with three codes on its list: heading 7208 (4 digits, so everything under it), subheading
7306.30.10 (8 digits) and statistical line 7326.90.8688 (10 digits). Trade is known by 6-digit code, so each code's
trade is split evenly over its 8-digit subheadings, and a subheading named only by 10-digit lines counts for the share
of its lines named:

| 6-digit code | Its subheadings | Share on the list |
|---|---|---|
| 7208.10 | 7208.10.15 and .30, both under 7208 | 1 |
| 7306.30 | 7306.30.10 (named) and 7306.30.50 (not) | (1 + 0) / 2 = 1/2 |
| 7326.90 | 7326.90.10 (not) and 7326.90.86, one of whose four lines is named | (0 + 1/4) / 2 = 1/8 |
| 7208.99 | none in the schedule: named by its prefix 7208 | 1 |

- Canada sells $1,000 of 7208.10, $2,000 of 7306.30, $800 of 7326.90 (and $5,000 of car parts, not on this list).
  Metals: $3,800, of which 1,000 + 2,000 x 1/2 + 800 x 1/8 = **$2,100** are on the list, a share of **55.3%**.
- Mexico sells $300 of 7208.10, $1,600 of 7326.90 and $100 of 7208.99. Metals: $2,000, of which
  300 + 200 + 100 = **$600**, a share of **30%**.

dbt tests check that each code appears once under its heading (7614.10.10 is printed both as a derivative aluminium
and as a derivative steel article and counts once), that every share lies between 0 and 1, and that the dollars on a
list never exceed the group's imports. With the stored data, 65.6% of Germany's US imports of metals are on the
metals list, and 65.1% of China's transport equipment is on section 301 list 3.

**A subheading printed as its only line.** The schedule prints many subheadings with a single statistical line as
that line alone: there is a row "8101.94.00.00" (unwrought tungsten) and no row "8101.94.00". Until December 2026 the
split above took subheadings only from rows of 8 digits, so it missed 8,052 of them, and a list that names
8101.94.00 found no trade under it. The split now takes the first 8 digits of every 8- or 10-digit row, as the
covered shares of notes 50 and 52 always did (section 15). That fix raised China's dollars on list 3 from $89.59
billion to $105.88 billion. The rows dated 2026-12-10 in `data/history/` were built before it and are kept as they
were.

**Why a list duty on 20% of a group is not a 20% duty on the group, nor a 5-point duty on it.** Take $100 of a
group, 20% of it on a list that pays 25 points, nothing else, full pass-through and an elasticity of 1.

- *Kept apart* (what the scenario does): the $20 on the list costs buyers 1.25 times as much, so they buy
  1 / 1.25 = 0.8 as much: $16, and $4 of sales are lost. The duty is 25% of $16 = $4. The other $80 does not move.
- *Spread over the group* as 20% x 25 = 5 points: everything costs 1.05 times as much, buyers buy $100 / 1.05 =
  $95.24, $4.76 is lost and the duty is 5% of $95.24 = $4.76.
- *A 25% duty on the whole group* would lose $20 and collect $20: five times too much.

The spread version is wrong twice over. It tells the buyer of a listed steel pipe that the price rose 5%, when it
rose 25%, and the buyer of an unlisted good that its price rose too, when it did not. And the totals differ, because
buyers do not cut back in a straight line: the quantity is the price raised to the power minus the elasticity, so
each further point of price loses fewer sales than the one before. A large rise on a small slice loses fewer sales,
and collects less duty, than a small rise on everything. The test works this case out by hand.

With the stored data, for Germany's metals (50 points on 65.6% of $7.78 billion, old rate 1.89%, central
elasticity 2.53 and pass-through 0.95): the listed goods cost 46.6% more and buyers take 38% as much of them; the
scenario loses **$3.19 billion** of sales and the list collects **$0.95 billion**. Spread over the group as 32.8
points, it would lose $3.86 billion. For China with list 3 (25 points), the 16 groups lose $106.2 billion kept apart
and $115.1 billion spread.

**Which duties add up.** The section 232 goods (metals, vehicles, wood, trucks, chips, medicines) do not also pay the country-wide duty (heading 9903.05.90, 9903.05.07 for
Brazil, keeps them out of it), so on the listed slice only the list duty counts, and the group Metals, otherwise left out, comes back with
the list duty on its listed share. The section 301 lists on China add to China's country-wide duty.

**A rate that is a total, not an addition.** Heading 9903.04.60 does not add points: note 40(d) says the duty
on a patented medicine is the larger of its own column 1 rate and 100%. Most medicines are free under column 1, so
the scenario charges them 100 points; a good whose ordinary rate were above 100% would pay nothing more.

**What is not taken off, so the share on a list is an upper bound.** Exclusions USTR grants product by product; the
vehicles of a listed code that are not passenger vehicles or light trucks (heading 9903.94.02) and the US content of
USMCA vehicles (9903.94.03); parts on the parts list that are not for passenger vehicles (the list names all of
heading 8471, computers); goods under 15% metal by weight outside chapters 72 to 76; list 3's products described in
words. The new lists add their own conditions, each quoted from its note on the country page and kept in the
`condition` column of `data/hts/lists.csv`: a chip pays 9903.79.01 only if it is a logic chip within two narrow bands
of processing performance and memory bandwidth (note 39(b)), so the share of 8471.50, 8471.80 and 8473.30 on that
list counts every computer of those codes; a medicine pays 9903.04.60 only if it is patented (note 40(c) and (d));
a cabinet only if it is wooden (note 37(g)); a truck code only if the good is a medium- or heavy-duty vehicle (38(e)),
a part only if it is a truck part (38(l)); a drone pays 9903.08.21 only with thermal imaging and 9903.08.22 only
without (note 43(c)(3) and (4) print the same six codes), so each counts every drone of its codes.

**Lists given by a condition, which you have to state.** Three notes name goods by a fact no code can show. Note
38(j): "Heading 9903.74.09 applies to parts of medium- and heavy-duty vehicles when certified by the importer of
record that such parts will be used for medium- or heavy-duty vehicle production or repair activity in the United
States", except goods of chapters 72, 73 and 76 and the codes already on the truck parts and car parts lists. Note
31(k): intermodal chassis of China under three codes; note 31(l): ship-to-shore cranes of 8426.19.00, of China or
with Chinese parts or owners (both from 10 January 2027, so not yet offered). The reader stores each with the
sentence to state (`statement` in `data/hts/lists.csv`); for 38(j) its "codes" are every chapter but 72, 73 and 76,
and the unit split leaves out the units the two other lists name. On the country page such a list is marked "on a
stated condition" and is charged only when you tick that the goods meet it; it then reaches every good the
condition could reach (for Mexico, 74.6% of Transportation and all of Food Products), which is a ceiling, not an
estimate. It is never paired with a second list. Several partners (Japan, the EU, Korea, Taiwan, the UK) have their
own heading for the same list at another rate, which the scenario charges them (below). On the country page choose the
list under "Add a product-list duty"; the table by product group then shows the share on the list, the list's points
and the duty it collects in each group.

### Two lists at once: the overlap, code by code

A good can be on two lists. A Chinese steel pipe can be on the metals list (50 points) and on section 301 list 3
(25 points); a steel part of a car can be on the metals list and on the auto parts list (25 points). Taking one list
at a time then goes wrong either way: counting both lists' shares counts the pipe twice, and taking one leaves the
other duty out. A customs broker needs three amounts: the dollars on list A only, on list B only and on both.

The dbt mart `list_pair_overlap` (`warehouse/models/marts/list_pair_overlap.sql`) gives them for each partner, product
group and pair of live lists, from the same split as one list alone. Each 6-digit code's trade is cut into **units**
(`warehouse/models/intermediate/int_list_units.sql`): the 10-digit statistical lines of each 8-digit subheading, or the
subheading itself when it has none. A unit weighs 1 / (subheadings of the code x lines of its subheading). A list
names a unit when it names the unit's subheading (or a 4- or 6-digit prefix of it) or the 10-digit line itself. Then
a code's share on a list is the weight of the units the list names, and its share **on both** the weight of the units
both lists name. Comparing unit by unit is what makes the overlap right when one list names a whole subheading and
the other only some of its lines: they overlap on exactly those lines.

**By hand, five codes** (the test `tests/test_list_pair_overlap.py` builds exactly this with dbt). List A is the
metals heading 9903.82.02, list B the auto parts heading 9903.94.05. Mexico sells:

| Code | Trade | Its lines | List A names | List B names | Share A | Share B | Both |
|---|---|---|---|---|---|---|---|
| 7208.10 | $1,000 | 7208.10.15, 7208.10.30 | 7208 (both lines) | nothing | 1 | 0 | 0 |
| 7306.30 | $2,000 | 7306.30.10, 7306.30.50 | 7306.30.10 | 7306.30.50 | 1/2 | 1/2 | 0 |
| 7326.90 | $800 | 7326.90.10; 7326.90.86 with four lines | line 7326.90.8688 | 7326.90.86 (whole) | 1/8 | 1/2 | 1/8 |
| 8708.99 | $5,000 | 8708.99.68, 8708.99.81 | 8708.99.68 | 8708 (both lines) | 1/2 | 1 | 1/2 |
| 4011.10 | $600 | 4011.10.10, 4011.10.50 | nothing | 4011.10.10 | 0 | 1/2 | 0 |

In 7326.90 the line 7326.90.8688 weighs 1/2 x 1/4 = 1/8; A names it, and B names all of 7326.90.86, so it is on both.

- **Metals** ($3,800: the first three codes). On A: 1,000 + 1,000 + 100 = $2,100. On B: 0 + 1,000 + 400 = $1,400.
  On both: **$100**. So on A only **$2,000**, on B only **$1,300**, and on either 2,000 + 1,300 + 100 = $3,400,
  not the $3,500 that adding the two lists would give.
- **Transportation** ($5,000). On A $2,500, on B $5,000, on both **$2,500**: on A only **$0**, on B only **$2,500**.
- **Plastic or Rubber** ($600). On A only **$0**, on B only **$300**, on both **$0**.

The mart sums the dollars on either list on its own, from the units either list names, and a dbt test checks that
A only + B only + both equals it to the cent. Other dbt tests check that the dollars on both never exceed either
list's, that every share lies between 0 and 1, and that each list's dollars in a pair are the dollars the one-list
mart `scenario_list_coverage` gives it.

**What a good on both pays, and why it is not always both.** The mart first looks for a rule a proclamation sets
(next section); where there is none, it reads two kinds of words in the schedule.
First, the headings: a heading that begins "Except as provided for in headings ..." does not apply to the goods of
the headings it names, so the other heading's duty is the only one. Second, the notes: several notes end a
paragraph with "... except that entries of [these goods] shall not be subject to:" and a numbered list of other
headings. The reader keeps those headings for each list (`not_subject_to` in `data/hts/lists.csv`): note 33(a) for
cars, 33(f) for car parts, 38(a) for trucks and buses, 38(h) for truck parts, 39(a) for chips. If either kind of
words takes one duty off, the good on both lists pays only the other; if neither does, both add their points to
the good's own duty, since both headings say "The duty provided in the applicable subheading + ...".

*An example a test checks.* Mexico sells the US steel springs for vehicles: $463,641,396 of leaf springs (7320.10)
and $201,124,464 of coil springs (7320.20). The metals list (9903.82.02, 50 points) names all three subheadings of
7320.10 and both of 7320.20; the car parts list (9903.94.05, 25 points) names all of 7320.10 but only 7320.20.10, one
of 7320.20's two subheadings. So the springs on both lists are $463,641,396 + $201,124,464 / 2 = **$564,203,628**.
Read the headings alone and nothing stops the duties adding up: 50 + 25 = 75 points, $423,152,721 of duty on those
springs. But note 33(f) says car parts "shall not be subject to: (1) the additional duties imposed on entries of
articles of aluminum, of steel, or of copper ... provided for in headings 9903.82.02 and 9903.82.04–9903.82.26". So
a spring that is both a steel article and a car part pays the car-parts duty only: 25 points, **$141,050,907**. The
mart says `B only`, with the reason "the note of heading 9903.94.05 says its goods are not subject to heading
9903.82.02". Trucks are treated the same way (note 38(h): truck parts pay neither the metals duty nor the wood
duties), and chips pay none of the car, car-parts, truck or truck-parts duties (note 39(a)).

Where neither a proclamation nor the schedule says anything, the mart adds both. Patented medicines (a total rate,
not an addition) are "not settled" with every other list; the scenario then uses the larger rate. A note can also
make two headings "mutually exclusive" (note 43(a) for the drone headings): a good on both pays one of the two,
`one of the two`, and since the code cannot say which, the scenario takes the larger.

**On the stored data.** Of the 300 pairs of the 25 live lists a scenario can pair (the lists on a stated condition
are not paired, except where a proclamation's rule settles the pair: the certified drones of the UK and of the EU
and others against the car parts list, below), 40 share trade with at least one partner, in 550 cases of a pair and
a partner. The four 2018 and 2019 section 301 lists share no traded unit with each other, and none with
the 2024 increases of note 31. China's metals: $4.97 billion, 20.3% of $24.5 billion, is on both the metals list and
list 3 (both add, 75 points), and $14.54 billion of its goods is on both list 3 and the auto parts list. With the
metals list and list 3 in China's scenario, $110.87 billion of trade is on either list; counting each list alone
would have counted $115.83 billion.

On the country page choose a first list, then a second under "And a second list"; a table gives each group's
dollars on the first only, the second only and both, citing both headings, and the scenario runs each group as four
slices: the rest at the country-wide rate, each list only at its rate, and the goods on both at the two rates added
(plus the country-wide rate only where both lists pay it).

### Stacking: what a good on two lists owes, and why the order matters

"Stacking" is the word customs uses for how several extra duties on one good combine. A good can be caught by two
actions at once: a brake from Mexico can be both a part of a truck (25 points, heading 9903.74.08) and a part of a
car (25 points, heading 9903.94.05). There are three possible answers, and they give very different bills. Take
$10,000 of such brakes (subheading 8708.30.50, ordinary rate 2.5%):

| How the two duties combine | Rate | Duty on $10,000 |
|---|---|---|
| both add | 2.5 + 25 + 25 = 52.5% | $5,250 |
| only one of them | 2.5 + 25 = 27.5% | $2,750 |
| neither (an exception takes the good out of both) | 2.5% | $250 |

**Why the order of two duties changes what is owed.** Most extra duties are additions ("the duty provided in the
applicable subheading + 25%"): added in any order, 25 + 25 is 50. But some are totals or caps. A drone of the EU pays
under 9903.08.24 a rate "no higher than 15 percent ad valorem, including any duty rate under Column 1", and a patented
medicine pays 9903.04.60's 100% including its ordinary rate. Suppose a good has an ordinary rate of 2.5%, a
15% cap and another 25-point addition. Put the addition first and then the cap over everything: the good pays 15%.
Put the cap first (2.5 + 12.5 = 15) and then add the 25 points: it pays 40%. On $10,000 that is $1,500 against
$4,000, from the same two rules taken in a different order. The schedule's text rarely says which comes first, so
where nothing else settles it the mart calls a pair with such a heading `not settled`, and the scenario takes the
larger rate rather than guess. For the EU's drones a proclamation does settle it (below): the cap comes first.

**Rules a proclamation sets beyond the schedule.** The schedule's text is not the whole law: the proclamation that
creates a duty can say how it stacks. Those rules are kept in a dbt seed, `warehouse/seeds/stacking_rules.csv`, one row
per pair of headings, each with the Federal Register document, the clause and the sentence quoted word for word; a dbt
test fails if a quote is not found in the stored text of its document, and another if the document is not stored. The
mart reads the seed **before** the headings' exceptions, so a proclamation's rule wins. Eight rows today:

- Truck parts against car parts, Proclamation 10984 (90 FR 48451), clause (12): "An importer of record may declare an
  automobile part or MHDVP as subject to the automobile parts tariff pursuant to Proclamation 10908, as amended, or to
  the MHDVP tariff pursuant to this proclamation." One duty or the other, not both (`one of the two`); clause (9) also
  has the truck duties follow the stacking rules of the car duties. The clause's conditions are written for parts not
  yet on either list, and the project reads its "or" as the rule for a part on both; read from the notes alone, the
  two would have added. Both are 25 points, so the amount is settled: 25.
- Passenger vehicles against trucks (9903.94.01 and 9903.74.01), Proclamation 10984, clause (9): "The application
  of multiple tariffs (stacking) for imports of MHDVs, MHDVPs, and buses subject to this proclamation shall follow
  the same rules for stacking for imports subject to Proclamation 10908, as amended." Proclamation 10908 charges
  passenger vehicles and light trucks, this one medium- and heavy-duty vehicles, and only one code is on both notes:
  8704.60.00, electric goods vehicles, which holds light and heavy ones alike. A vehicle is one kind or the other by
  its weight, which the code does not show, so it pays the duty of its kind: `one of the two`, 25 points, where the
  notes alone gave 50. Canada sold the US $164,171,497 of 8704.60 in 2023, all of it on both lists; the extra duty on
  it falls by $41,042,874.25. Over every partner, $225,425,426 is on both lists.
- Drones against section 301 lists 1 and 3 and the car parts list, Proclamation 11055 (91 FR 53699), clause (3):
  "These duties shall apply in addition to any other duties ... except as otherwise specified in this proclamation."
  Both add, now with the proclamation as the stated reason. The certified drones of the United Kingdom
  (9903.08.23, + 10%) add to the car parts duty the same way: clause (4) holds the British rate at "no higher than
  10 percent ad valorem" without counting the column 1 rate.
- The EU's certified drones against the car parts list (9903.08.24 and 9903.94.05), Proclamation 11055, clauses (3)
  and (4): "For products of Japan, the Republic of Korea, Taiwan, Switzerland, Liechtenstein, or a member nation of
  the European Union, the duty rate shall be no higher than 15 percent ad valorem, including any duty rate under
  Column 1 of the HTSUS (Column 1 Duty Rate)." The outcome is a fifth one, `cap, then add`, explained next.

**The cap rule applied.** Which order does the proclamation set? Two sentences decide it. Note 43(d) says what the
cap counts: "the sum of the column 1 rate of duty and the additional ad valorem rate of duty pursuant to heading
9903.08.24 will total 15 percent ad valorem". Only two things are inside the 15%: the ordinary (column 1) duty and
the drone duty. And clause (3) says the drone duties "shall apply in addition to any other duties". So the cap is
worked out first, on the column 1 rate and the drone duty, and any other addition is put on top afterwards. The cap
does not swallow the car parts duty.

Two more facts make the cap line. Heading 9903.08.24 applies only when the importer certifies that "substantially all
the critical components and technology" come from the US or the partners note 43(d) names; without that, the same
part would pay 9903.08.21 (100%) or 9903.08.22 (25%), which clause (1) charges "unless a lower rate of duty applies
pursuant to clause (4)". So the cap is a minimum of two numbers: the drone duty without the cap, and what the cap
leaves above the column 1 rate.

*By hand, an EU drone part.* A German docking-station part, HTS 8537.10.91.70 (one of the codes of note 43(c)(1), and
inside 8537.10, which the car parts list names whole), worth $10,000 FOB, column 1 rate 2.7%:

| Line | How | US dollars |
|---|---|---|
| Ordinary duty | 2.7% x $10,000 | 270.00 |
| Heading 9903.08.24, cap of 15% with column 1 | MIN(100 points of 9903.08.21, 15 - 2.7 = 12.3) = 12.3% x $10,000 | 1,230.00 |
| Heading 9903.94.05, car parts | 25% x $10,000, added after the cap | 2,500.00 |
| Heading 9903.05.39, the EU's section 301 heading | kept off car parts by 9903.05.90 | 0.00 |
| Duty | | **4,000.00** (40%) |
| Processing fee | 0.3464% x $10,000 = $34.64, inside $34.58 to $670.86 | 34.64 |
| Harbor maintenance fee | 0.125% x $10,000 | 12.50 |
| Duty and fees owed | | **4,047.14** |

Column 1 and the drone duty together are 2.7 + 12.3 = 15%, the cap; the car parts duty comes on top. Taken the other
way round, the duty would have been $1,500. A column 1 rate of 15% or more leaves the cap nothing to add (at 20%:
$2,000 + $0 + $2,500 = $4,500).

The same line appears everywhere the shipment goes. The worksheet shows the cap as a line of its own, with the rule
and the quoted clause; if the broker also entered 9903.08.21, that heading is listed but not counted (note 43(a): one
drone heading per article), where before both were charged ($14,047.14 for this shipment instead of $4,047.14). The
Excel workbook computes the line as `ROUND(MAX(0, MIN(uncapped / 100 x value, cap / 100 x value - ordinary duty)), 2)`
over named inputs (`Heading_9903_08_24`, `Heading_9903_08_24_uncapped`, `Customs_value`), so changing the column 1
rate moves it. The PowerPoint brief draws it as the bar "Heading 9903.08.24, cap of 15% with column 1" and quotes
clause (4) on its sources slide. A kept version in the SharePoint library whose total the cap changes (the one above
with 9903.08.21, kept at $14,047.14) is marked "Changed" when the library is read back, with "Total 14047.14 when
kept, 4047.14 on today's stored data (-10000.00)".

In the mart, the 180 rows of 9903.08.24 against the car parts list (the 27 EU members, Switzerland, Japan, Korea and
Taiwan; a heading that names "EU" reaches each member) say `cap, then add`, with `cap_points` 15 and
`after_cap_points` 25 and no single `on_both_points`, because the answer depends on the good's column 1 rate:
max(0, 15 - column 1) + 25 points above it. Germany's machinery shows why the line is small but real: 8537.10 has four
subheadings and 8537.10.91 five lines, so the drone line 8537.10.91.70 is 1/20 of Germany's $1,101,687,282 of
8537.10, **$55,084,364.10** on both lists. The Power BI measure "Duty on two lists (points)" takes the column 1 rate
from a slicer ("Column 1 rate", 0 to 30 in steps of 0.1): at 2.7%, Germany's machinery on either list pays
(12,004,546.00 x 12.3 + 6,308,189,040.78 x 25 + 55,084,364.10 x 37.3) / 6,375,277,950.88 = 25.08 points. The
country page still offers a list taken on a stated condition, as 9903.08.24 is, only as the scenario's one list.

*By hand, one pair that moved.* Malta sold the US $6,962,786 of brakes (8708.30) in 2023. The schedule splits 8708.30
into 8708.30.10 (two lines) and 8708.30.50 (four lines), each half the code. The car parts list names all of 8708.30;
the truck parts list names 8708.30.50 (1/2) and the line 8708.30.10.10 (1/4). So 3/4 is on both lists:
3/4 x $6,962,786 = **$5,222,089.50**, and $1,740,696.50 on the car parts list only. Before the seed, the goods on both
paid 25 + 25 points, $2,611,044.75; now one 25, **$1,305,522.38**. Across Mexico's trade, $52.21 billion is on both
lists, and the extra duty on it falls from $26.11 billion to $13.05 billion. `tests/test_stacking_rules.py` checks the
split against the stored schedule, lists and trade, and the mart's row to the cent.

**The same models on Snowflake.** A compliance team's trade data often sits in Snowflake already, so the dbt project
has a second target. The SQL that DuckDB and Snowflake write differently (reading a CSV or JSON file, sorting a list,
a regular expression, a date written in words, a sum in a fixed order) goes through small dbt macros with one version
for each (`warehouse/macros/portable.sql`); a model calls the macro, and dbt picks the version of the target. CI
compiles every model for Snowflake with dummy credentials and checks that no DuckDB-only function is left; the files
are loaded into Snowflake from a stage with COPY INTO (`warehouse/macros/snowflake_stage.sql`). None of this has run
against a Snowflake account.

**Setting up the same Snowflake and Databricks every time: Terraform.** Before dbt can build anything on Snowflake,
someone has to create a database, a warehouse (the computer that runs the queries, paid by the hour it runs), a place
to upload the files, and the accounts' permissions. Clicked together by hand, two teams end up with two different
setups, and the easy shortcut is to give everyone every right, so a dashboard user could delete a table. `infra/`
writes the setup down as Terraform, a file that a tool reads to create exactly those objects, and creates them again
the same way anywhere.

Think of three keys. `LOADER` may only put the stored files into the first room (`RAW`). `TRANSFORMER`, the key dbt
uses, may read that room and build tables in the next two (`STAGING` for cleaned data, `MARTS` for the finished
tables). `READER`, the key Tableau and Power BI use, may only look at `MARTS`: it can select and nothing else. The
warehouse is the smallest size (XSMALL, 1 credit per hour of running), switches itself off after 60 idle seconds, and a
"resource monitor" switches it off for the rest of the month once 10 credits are used, so a forgotten query cannot run
up a bill. The same file sets up the Databricks job: the five Spark steps in order on a small cluster (one worker by
default; a variable changes it).

A test reads the Terraform files and compares them with the dbt project: the rooms must be dbt's layers, the key and
database names must be the ones dbt's profile uses, `READER` must have no right but select and usage, and the job's
four steps must be the bundle's. CI also asks Terraform to check the files and to plan them against pretend
providers, which needs no account. Nothing was ever created on a real Snowflake account or Databricks workspace.

### The same list, a different price for each partner

A car part is a car part, but since the 2025 agreements the US does not charge every country the same for it. The
car parts list of note 33(g) has the general heading 9903.94.05, "the duty provided in the applicable subheading +
25%", and the same sentence of the note names eight more: "the rates of duty set forth in heading 9903.94.05,
9903.94.42, 9903.94.43, 9903.94.52, 9903.94.53, 9903.94.62, 9903.94.63, 9903.94.66 and 9903.94.67 applies to parts of
passenger vehicles". Each of those names one partner in the schedule's own text: 9903.94.43 is "Parts of passenger
vehicles and light trucks that are products of Japan ... with an ad valorem ... rate of duty under column 1 less than
15 percent", at a rate of "15%", and its twin 9903.94.42 adds nothing where column 1 is 15 or more. The general heading
says so too: it applies "Except for products described in headings ... 9903.94.43 ...".

**"On top" and "in all" are different prices.** Take a part whose column 1 rate is 2.5%:

| Origin | Heading | What it says | Duty in all | Points above column 1 |
|---|---|---|---|---|
| Mexico, Canada, China, Vietnam | 9903.94.05 | column 1 + 25% | 2.5 + 25 = 27.5% | 25 |
| Japan | 9903.94.43 | 15% in all | 15% | 15 - 2.5 = 12.5 |
| an EU member, Korea, Taiwan | 9903.94.53, .63, .67 | 15% in all | 15% | 12.5 |

So a Japanese part costs the buyer 12.5 points less than the same part from Mexico, and that gap, not the 25 printed
on the general heading, is what moves buyers between Japan, Korea, Germany and Mexico. The same holds for whole cars
(9903.94.41, .51, .61 for Japan, the EU and Korea under note 33(b)) and for upholstered furniture and kitchen cabinets
(note 37(d) and (f): 9903.76.21 to .24, 15% in all for Japan, the EU, Korea and Taiwan; 9903.76.20, 10 points on top for
the UK).

**How the data reads it** (`warehouse/models/staging/stg_partner_list_rates.sql`). For each list, the headings named
in its sentence "the rates of duty set forth in heading(s) ..." become a partner's own rate on the list when they name
countries, charge a rate ("additive" or "total"), are in force and are not themselves a list. That gives 17 pairs of a
list and a partner's heading (12 headings, the five of note 37 on both wood lists), reaching 31 partners (a heading naming
"EU" reaches each of the 27 members). Three things are left out on purpose:

- the twins of rate "none" (9903.94.42 and the like): a "total" of 15 already adds max(0, 15 - column 1), which is 0
  where column 1 is 15 or more, so the pair is one rate;
- the UK's cars (9903.94.31, + 7.5%): note 33(b) names only "certain entries under 9903.94.31", within a yearly quota
  whose size the stored text does not give, so British cars stay at the list's 25;
- headings a note names in another sentence: note 16(c) names 9903.82.04 (the UK's steel and aluminium) only to say
  where a weight condition applies, and that heading covers fewer subdivisions than the list.

The marts `scenario_list_coverage` and `list_pair_overlap` then carry, per heading and partner, the heading whose rate
the partner pays (`rate_heading`), its kind and points, beside the list heading's own (`list_points`). The dollars on
the list do not change, only the price. A dbt test (`warehouse/tests/one_rate_per_list_and_partner.sql`) holds one rate
per heading and partner across all 16 product groups, the partner's own heading's where there is one and the list's
elsewhere, and the same rate on each side of every pair. The rows kept from earlier dates say what the mart did then:
every partner at the list heading's rate.

**A Japanese car part on the country page, by hand** (`tests/test_partner_list_rates.py`). Japan, Transportation:
$52,521,628,400 of US imports at an old rate of 2.40%, of which 0.085207915 is on the car parts list:

    listed slice   52,521,628,400 x 0.085207915        = $4,475,258,448.37
    points         max(0, 15 - 2.40)                    = 12.60   (25 under the general heading)
    price          1 + 0.95 x 0.126 / 1.024             = 1.1169  (pass-through 0.95)
    quantity       1.1169 ^ -2.53                       = 0.7560
    sales after    $3,364,818,365.31, so $1,110,440,083.06 lost; the list collects 0.126 x 3,364,818,365.31 = $423,967,114.03

At 25 points the slice would lose $1,860,990,589.69. Japan's listed goods do not also pay its country-wide duty
(the section 232 exception, above).

**The same part on the diversion page.** The page cuts each group into the goods on the list and the rest, and runs
each as a market of its own, because a buyer replaces a Japanese car part with a Korean or Mexican car part, not with
Korean chemicals. In the listed market the other origins are every other partner's dollars on the list, as a share of
their imports in the group, each at its own rate on it, weighted by those dollars:

    others' imports    417,928,601,060 (world) - 52,521,628,400 (Japan)           = $365,406,972,660
    on the list        every other partner's dollars on it / their imports        = 0.174441472, so $63,742,130,286.75
    their old rate     (0.82% x 417,928,601,060 - 2.40% x 52,521,628,400) / 365,406,972,660 = 0.59%
    their points       Korea, Germany, Taiwan 15 - 0.59 = 14.41; Mexico, Canada, China 25; weighted = 22.78
    cost factors       Japan 1.150 / 1.024 = 1.1230; others (1.0059 + 0.2278) / 1.0059 = 1.2265
    Japan's change     -$408,492,396.65 (two-level CES, section 5)

Had Japan paid the list's 25 points like Mexico, its listed slice would have lost $1,313,962,466.16, three times as
much: the agreed rate leaves its parts about 10 points cheaper than its rivals' on average. The page shows each slice
with both sides' points; with two lists it cuts first only, second only and both, the goods on both at the pair's rule
(the stacking above). A list that reaches no one else (section 301 names China) gives the other origins China's own
mix of goods and no list duty, since it does not reach them.

**Every origin at once.** On the every-origin page the car parts list puts each origin's listed goods in one market
at its own rate: Japan's $13.49 billion lose 10.9%, Germany's $10.77 billion 11.0%, Taiwan's $18.05 billion 13.1% and
Korea's $13.63 billion 14.5%, while Mexico's $94.87 billion lose 30.7%, Canada's $16.85 billion 30.8% and China's
$69.92 billion 30.2%. All US imports fall by $246.49 billion with the list, against $185.29 billion without it (with the latest 12 months of USMCA claims). The
page takes only the lists whose heading names no country and needs no statement, so that every origin has a rate on
them. A group an origin's country-wide heading keeps out (Metals, under the section 232 exception) stays out with its
listed goods, as without a list.

**In Tableau and Power BI.** The list dimension has a row per list and heading whose rate a partner pays on it, 48 in
all (31 general rows and 17 partners' own), keyed on `rate_key` (`9903.94.05/9903.94.43`), and each row of the coverage
fact joins the row of its partner's rate; a slicer on the heading still picks one list with its partners' rows. The
Power BI measure "Listed duty (points)" charges a rate "in all" as max(0, points - column 1), with the column 1 rate
chosen on the What-if slicer (now in steps of 0.01, the precision of the WITS averages): Japan's Transportation at
2.40 gives 0.085207915 x 12.60 = 1.07 points over the group, 2.13 at 25. "Duty on two lists (points)" takes each
side's own rate the same way; Germany's machinery on the EU drones' list and the car parts list gives 12.41 points at a
column 1 rate of 2.7%, where it gave 25.08 when the German part paid 25 on top. Tests follow both measures in Python
to the app's figures within 0.01 points.

**What this does not settle.**

- Where a proclamation lets the importer declare one of two duties (truck parts against car parts, clause (12) of
  Proclamation 10984), the code cannot tell which was declared, so a good on both pays the larger. For an EU part
  that is the truck parts' 25, not the car parts' 15% in all an importer would rather declare: a ceiling.
- Two rates "in all" after a cap (a German drone part on the car parts list): the stored texts do not say how two
  totals combine, so each adds its points above column 1 (12.3 + 12.3 at 2.7%), the larger reading.
- A rate typed in on the country page keeps the kind of the partner's heading: 20 typed for Japan's cars is 20% in
  all, so 17.6 points on Transportation.
- Heading 9903.94.06 (note 33(h)) prints no extra duty for the parts it covers, and the mart does not take those out,
  so Mexico's and Canada's 25 on the car parts list is an upper bound. The shipment worksheet charges the headings the
  user enters, as before.

### Three lists at once: seven parts, each dollar counted once

A good can be on three lists. A steel leaf spring from China (subheading 7320.10) is on the metals list (9903.82.02,
50 points), on section 301 list 3 (9903.88.03, 25 points) and on the car parts list (9903.94.05, 25 points). With two
lists the scenario could take only two of the three duties: the third was either missed, or, if a user added it on top
by hand, the spring's dollars were counted again.

**Three circles.** Draw each list as a circle (here a box) over a product group's imports. Where they cross, the goods
are on more than one list. Three of them cut the group into seven parts, plus the goods on no list, outside all three:

    +---------------------------------+
    | A: metals list                  |
    |                                 |
    |   A only                        |
    |                   +-------------+-------------------+
    |                   | A+B only    | B: list 3         |
    |                   |             |                   |
    |         +---------+-------------+---------+         |
    |         |A+C      |   A+B+C     |         |         |
    |         |only     |             |         |         |
    +---------+---------+-------------+         |         |
              |         |                       |         |
              | C: car  |       B+C only        | B       |
              | parts   |                       |only     |
              | C only  |                       |         |
              +---------+-----------------------+         |
                        |                                 |
                        |                                 |
                        +---------------------------------+

- on one list: A only, B only, C only;
- on two lists and not the third: A+B only, A+C only, B+C only;
- on all three: A+B+C.

The dbt mart `list_triple_overlap` (`warehouse/models/marts/list_triple_overlap.sql`) gives the dollars of each part,
per partner, product group and set of three lists, on the same units as one list or two (`int_list_units`). It first
adds up, unit by unit, the dollars on each list, on each pair, and on all three; then it takes the overlaps out:

    A only  = on A - on A and B - on A and C + on all three
    A+B     = on A and B - on all three              (and the same for A+C and B+C)

The goods on all three are taken out twice in the first line (once with A and B, once with A and C), so they are
added back once. This is the counting rule called inclusion-exclusion; it is what makes every dollar land in exactly
one part. The mart also adds up the dollars on any of the three on its own, straight from the units any list names,
and a dbt test checks that the seven parts add up to it.

**Why a good on two or three lists is counted once.** A dollar of imports is one shipment that pays one bill, however
many lists name it. If each list's dollars were added up, a spring on all three lists would be counted three times and
the scenario would think China sells three times as many springs as it does. Each part pays one bill instead: the bill
of the lists it is on.

**What each part pays.**

- On one list: that list's duty.
- On two lists only: the pair's rule, the same as with two lists (stacking above): both add, one only, one of the two,
  or the cap first.
- On all three: a good on all three is still on each of the three pairs, so each pair's rule still holds. A heading
  that another of the three leaves out is not charged (car parts are "not subject to" the metals duty, note 33(f));
  the headings left are charged by the rules of their pairs: they add, or one of a mutually exclusive pair is charged,
  or a cap comes first and the others on top. Where a pair is not settled, all three are not settled, and the
  scenario takes the largest rate.

**By hand, five codes** (`tests/test_list_triple_overlap.py` builds exactly this with dbt). China sells $1,000 of
7208.10, $2,000 of 7306.30, $800 of 7326.90 (all Metals), $5,000 of 8708.99 and $600 of 4011.10. The three lists name
different lines of them, so in Metals:

| Part | Units | Dollars |
|---|---|---|
| A only | 7208.10.30, 7306.30.10 | 500 + 1,000 = $1,500 |
| B only | 7326.90.10 | $400 |
| C only | 7306.30.50 | $1,000 |
| A+B | 7208.10.15 | $500 |
| A+C | none | $0 |
| B+C | three lines of 7326.90.86, 1/8 each of $800 | $300 |
| A+B+C | 7326.90.86.88, 1/8 of $800 | $100 |
| any of the three | | $3,800 |

Added list by list it would have been $2,100 + $1,300 + $1,400 = $4,800 of listed trade in a group that imports $3,800.
With the note's rule (car parts not subject to the metals duty) and column 1 at zero:

    A only $1,500 x 50%  = $750      A+B  $500 x 75%    = $375
    B only   $400 x 25%  = $100      B+C  $300 x 50%    = $150
    C only $1,000 x 25%  = $250    A+B+C  $100 x 50%    =  $50    (car parts + list 3; the metals duty drops off)
                                                         ------
                                                         $1,675

Charging each list on its own dollars would give $2,100 x 50% + $1,300 x 25% + $1,400 x 25% = $1,725: the $50 more is
the metals duty on the goods also on the car parts list, which the note takes off.

**On the stored data.** Of the sets of three lists a scenario can take, 19 name at least one traded unit in common,
in 1,616 rows of a set, a partner and a group, over 200 partners. The mart keeps only those sets: where three lists
share no unit, the part on all three is empty and the other six parts are already in the two-list and one-list marts.
China's Metals, on the metals list, list 3 and the car parts list, from `data/history/list_triple_overlap.csv`:

| Part | Dollars |
|---|---|
| metals only | $3,040,734,139.33 |
| list 3 only | $7,790,993,819.52 |
| car parts only | $105,984,128.33 |
| metals and list 3 only | $4,932,707,962.13 |
| metals and car parts only | $21,828,107.50 |
| list 3 and car parts only | $498,915,648.00 |
| all three | $34,288,276.00 |
| any of the three | $16,425,452,080.81 of $24,522,508,063.00 |

The part on all three is one code, the leaf springs of 7320.10: all their $34,288,276 is on the three lists. They pay
car parts and list 3, 25 + 25 = 50 points, $17,144,138; adding all three duties would have charged 100 points. Over the
group, the duty on the three lists comes to 45.46 points of the listed trade at the headings' own rates and a column 1
rate of zero, against 45.63 if each list were charged on its own: the difference is the metals duty on the
$56,116,383.50 of goods also on the car parts list.

On the country page, after two lists, "And a third list" offers the lists that make a stored set with them; a table
gives each group's seven parts, and the scenario runs each group as eight slices (the rest and the seven parts). For
Canada and Mexico the USMCA claims are then read off the first two lists, the nearest trade the claims mart holds. The
Tableau extract carries the mart as a fourth fact with a sheet of the share on all three by set and country, and the
Power BI measure "Duty on three lists (points)" charges the seven parts the same way for the three lists picked on the
list slicer; a test follows it in Python to the app's figures within 0.01 points.

### Four lists or more: exclusive parts, written as bitmasks

The same Chinese leaf spring (7320.10) is on a fourth list too: the truck parts list (9903.74.08, 25 points). A good
on four lists cannot be priced by a mart of pairs or of triples, and writing a fifth mart for four lists, with fifteen
columns and its own adding and taking away, would only move the problem to five.

**Exclusive parts.** Draw the lists as circles again. Every region of the drawing is an *exclusive part*: the goods
on exactly those lists and on no other list of the set. Give each list a number that doubles, 1, 2, 4, 8, ..., and
name each region by adding up the numbers of the lists it is inside. With three lists:

    three circles: metals (1), list 3 (2), car parts (4)

    region 1  metals only                 region 3  metals and list 3        (1 + 2)
    region 2  list 3 only                 region 5  metals and car parts     (1 + 4)
    region 4  car parts only              region 6  list 3 and car parts     (2 + 4)
                                          region 7  all three                (1 + 2 + 4)

Region 3 is "on metals and list 3, not car parts" (1 + 2), region 6 "on list 3 and car parts, not metals" (2 + 4), and
region 7 is on all three (1 + 2 + 4). Each number from 1 to 7 is one region and each region one number, because a
number has only one way to be written as a sum of different powers of two. A fourth list gets the number 8 and cuts
every region in two (with or without truck parts): regions 1 to 15. Five lists give 31. In general n lists give
2^n - 1 regions (and the goods on none, outside them all). The number is called a bitmask: written in binary, each
digit says whether the good is on one list (15 is 1111, on all four; 9 is 1001, on lists 1 and 4).

**Why this makes any number of lists the same job.** The three-list mart found its seven parts by adding and taking
away overlaps (A only = A - AB - AC + ABC); with four lists that rule has fifteen lines, with five thirty-one. The
bitmask does not need it. For each unit of trade (a 10-digit line, a subheading or a code, with its weight in its
6-digit code, as for one list) the mart adds up the numbers of the lists that name it, and that sum *is* the part the
unit belongs to. Then it adds up dollars by part. Every unit lands in exactly one part, so the parts add up to the
trade on any list of the set, and a dbt test checks that they do.

**What a good in a part pays** is folded from the pair rules, as for three lists: a list that another list of the part
leaves out is not charged (car parts and truck parts are both "not subject to" the metals duty); the lists left add,
or one of a mutually exclusive pair is charged (truck parts against car parts, Proclamation 10984, clause (12)), or a
cap comes first and the others on top. Where any pair of the part is not settled, the part takes the largest rate.

**By hand, five codes** (`tests/test_list_set_overlap.py` builds exactly this with dbt). Four lists in number order:
truck parts T (bit 1, 25 points), metals M (bit 2, 50), list 3 L (bit 4, 25), car parts C (bit 8, 25). China sells
$1,000 of 7208.10, $800 of 7326.90, $5,000 of 8708.99, $2,000 of 8708.30 and $600 of 4011.10. Each line's part is the
sum of the bits of the lists naming it:

| Line | Lists | Part | Weight in its code | Dollars |
|---|---|---|---|---|
| 7208.10.15 | M L | 2 + 4 = 6 | 1/2 of $1,000 | 500 |
| 7208.10.30 | M | 2 | 1/2 of $1,000 | 500 |
| 7326.90.10 | L | 4 | 1/2 of $800 | 400 |
| 7326.90.86.10 | M L C | 14 | 1/8 of $800 | 100 |
| 7326.90.86.30 and .90 | M L | 6 | 2/8 of $800 | 200 |
| 7326.90.86.88 | T M L C | 15 | 1/8 of $800 | 100 |
| 8708.99.68 | T M C | 11 | 1/2 of $5,000 | 2,500 |
| 8708.99.81 | T L C | 13 | 1/2 of $5,000 | 2,500 |
| 8708.30.10 | T L | 5 | 1/2 of $2,000 | 1,000 |
| 8708.30.50 | T | 1 | 1/2 of $2,000 | 1,000 |
| 4011.10.10 | T C | 9 | 1/2 of $600 | 300 |

Ten of the fifteen parts have trade. What each pays, with column 1 at zero:

    part 1 T 25, 2 M 50, 4 L 25, 5 T L 25 + 25 = 50, 6 M L 50 + 25 = 75, 9 T C one of the two = 25,
    part 11 T M C: metals left out, T and C one of the two = 25
    part 13 T L C: T and C one of the two, L on top = 50
    part 14 M L C: metals left out by car parts, L and C add = 50
    part 15 all four: metals left out, T and C one of the two, L on top = 50

    Metals          $500 x 50% + $400 x 25% + $700 x 75% + $100 x 50% + $100 x 50%   =   $975
    Transportation  $1,000 x 25% + $1,000 x 50% + $2,500 x 25% + $2,500 x 50%        = $2,625
    Plastic/Rubber  $300 x 25%                                                       =    $75
                                                                                       ------
                                                                                       $3,675

Charging each list on its own dollars would give T $7,400 x 25% + M $3,900 x 50% + L $4,800 x 25% + C $5,500 x 25% =
$6,375: the goods on several lists counted again, and the metals duty on goods the parts notes keep out of it.

**On the stored data.** The dbt mart `list_set_overlap` holds every set of live lists that one traded unit is named
by, and every smaller set of those lists, whose pairs the stored rules all settle: 66 sets (43 of two lists, 19 of
three, 4 of four), 11,059 rows of a set, partner, group and part, over 205 partners. Seven units are named by five
lists, but those include the certified drones of note 43(d), which a scenario takes only on a stated condition and
the rules pair only where a proclamation settles it, so no set of five qualifies. For two and three lists the parts
are those of `list_pair_overlap` and `list_triple_overlap` within a cent, and a dbt test checks it.

All four sets of four reach China only (each holds a section 301 list). China's Metals on truck parts, metals, list 3
and car parts, from `data/history/list_set_overlap.csv`:

| Part | Lists | Dollars | What a good pays |
|---|---|---|---|
| 2 | metals | $3,040,734,139.33 | 50 |
| 4 | list 3 | $7,790,993,819.52 | 25 |
| 6 | metals, list 3 | $4,932,707,962.13 | 75 |
| 9 | truck parts, car parts | $105,984,128.33 | 25 (one of the two) |
| 11 | truck parts, metals, car parts | $21,828,107.50 | 25 |
| 13 | truck parts, list 3, car parts | $498,915,648.00 | 50 |
| 15 | all four | $34,288,276.00 | 50 |
| any of the four | | $16,425,452,080.81 of $24,522,508,063.00 | |

The leaf springs of 7320.10 are part 15: all four lists, $34,288,276. Every Chinese good in Metals on the truck parts
list is also on the car parts list, and the two are one of the two, so the fourth list adds no dollar and no duty in
Metals: the duty is 45.46 points of the listed trade, as with three lists, against 46.63 if each list were charged on
its own. In Transportation the fourth list does matter: $932,332,020.48 of China's trade there is on truck parts and
list 3 only, and pays 25 + 25.

**The same parts in Spark.** `tariffatlas/spark/list_sets.py` does the split as a PySpark job, from the files each dbt
build writes to `data/list_sets/` (the units with their weights, the pair rules, the partners' own rates): it collects
each unit's lists, makes the sets, gives each unit its mask with a join and a sum, and adds up dollars by part with two
aggregations; the rules are folded in Python (`tariffatlas/list_sets.py`), since a set of n lists has at most 2^n - 1
parts. On the stored data it writes the same 11,059 parts in about 15 seconds on a laptop, Spark's start included; 246
of the 33,177 dollar figures differ from dbt's by one cent, because the two add the same products in another order
before rounding. It is the fifth task of the Databricks job (it waits only for `covered_shares`, since it needs nothing
the other tasks write) and of its Terraform twin; neither has been deployed.

On the country page, after three lists, "And list 4" offers the lists that make a stored set with them, and so on; a
table gives each part with what a good in it pays, and the scenario runs each group as the rest plus its parts. The
Tableau extract carries the mart as a fifth fact with a sheet of the dollars in each part by set and country. In the
Power BI model the measure "Duty on chosen lists (points)" takes the lists picked on the list slicer, joins their
headings in number order into the set's name, and charges each part its folded rule at each list's own rate above the
column 1 rate, reading the lists of each part from a second table, `list_set_rates`; a test follows it in Python to the
app within 0.01 points for every set of two, three and four lists reaching Canada, Mexico, China, Japan or Germany.

### Why a car is not charged twice: passenger vehicles and wood products off the country-wide duty

A Japanese car pays one extra US duty, not two. Its own duty is the section 232 heading for cars of Japan, 9903.94.41
(15% in all). Japan's country-wide heading, 9903.05.49 (12.5% in all in the stored schedule), starts "Except for products described in
headings 9903.05.85-9903.05.92", and 9903.05.90 names "passenger vehicles (sedans, sport utility vehicles, crossover
utility vehicles, minivans and cargo vans) and light trucks; ... wood products". So a car pays the car duty, and the
country-wide duty does not reach it at all. The same exception sits in every country-wide heading stored (9903.05.07
for Brazil).

Until this change the country page charged Japan's country-wide duty on all of its transport equipment: about $40.9
billion of cars were charged a duty they do not pay. Choosing the car list as well charged the car duty on the cars
and left the country-wide duty off them (the list does not "stack"), but with no list chosen the cars still paid the
wrong duty.

**Why trade by 6-digit code was not enough.** The car list (US note 33(b)) names 17 codes of 8 digits, and the wood
lists name softwood lumber by 8 digits (note 37(b)) and upholstered wooden seats and kitchen cabinets by 10 (note
37(d) and (f)). Trade by partner is stored by 6-digit code. Two things could go wrong: a 6-digit code holding both cars
and trucks, or both upholstered wooden seats and metal ones, would be charged wrongly either way.

**What the 10-digit lines show.** Census's December 2025 import file gives every country's 2025 imports by 10-digit
number. `scripts/refresh.py census_hts10` keeps the lines of chapters 44, 87 and 94 (22,538 lines from 187 countries,
`data/census/imports_hts10_ch44_87_94.csv`) and, added up as they are read, their totals by 6-digit code (8,972 rows).
The dbt model `int_vehicles_wood_lines` marks each line on the car list, on a wood list or on neither. Two findings:

- **Cars split cleanly.** No partner has a 6-digit code that is part on the car list and part off it. The 8-digit
  entries happen to cover their whole 6-digit codes (8704.21.01 is all of 8704.21, light trucks up to 5 tonnes), and
  the heavier trucks of 8704.22 are on no line of the list. For Japan, 15 codes are wholly on the list.
- **Furniture does not.** 9401.61 (upholstered seats with wooden frames) is 99.2% on the list over all partners and
  90.25% for Japan. 9403.60 (other wooden furniture, which holds kitchen cabinets) is 85.3% on it, and 9403.40 (wooden
  kitchen furniture) 83.4%. The rest of those codes pays no section 232 duty, so the country-wide duty still applies
  to it.

**The rule** (`warehouse/models/marts/vehicles_wood_off_lists.sql`). For each partner and each of the groups that
hold those chapters (Wood, Transportation, Miscellaneous), the Census lines tell how each 6-digit code splits:

    share of a code on the car list  = Census dollars of its lines on the list / Census dollars of the code
    dollars on the car list          = sum over the group's codes of trade by code * that share   (wood alike)
    off the lists                    = the group's trade - on the car list - on the wood lists

The trade by code is Comtrade's (2023 for every partner), the same dollars the covered shares come from. Census's
2025 lines give only the split. A code the partner sold in 2023 but not in 2025 cannot be split, so it is counted
off the lists (`unsplit_usd`; $15,598,433 of Japan's transport equipment). The country-wide duty is then charged on
the covered share times the share off the lists (`impact.group_coverage`).

**Japan's transport equipment, by hand** (`tests/test_vehicles_wood.py`):

| Code | What | Japan's trade by code, 2023 | Census lines, 2025 |
|---|---|---|---|
| 8703.23 | cars, 1,500 to 3,000 cc | $17,323,071,936 | $14,193,873,638, all on the list |
| 8703.24 | cars, over 3,000 cc | $9,015,648,421 | $4,602,928,570, all on |
| 8703.40 | hybrids, not plug-in | $7,050,749,185 | $10,849,435,662, all on |
| 8703.22 | cars, 1,000 to 1,500 cc | $2,924,353,744 | $1,904,768,578, all on |
| 8703.60 | plug-in hybrids | $2,402,386,921 | $3,811,117,157, all on |
| 8703.80 | electric cars | $2,131,655,124 | $1,592,743,412, all on |
| nine more codes | | $48,085,362 | all on |
| on the car list | | $40,895,950,693 | |
| the whole group (chapters 86 to 89) | | $52,521,848,207 | |
| off the list | | $11,625,897,514, a share of 0.221353549 | |

The country-wide duty adds 12.5 - 2.4 = 10.1 points to a group whose ordinary rate is 2.4%. It is now charged on
22.1% of the group instead of all of it. The scenario's central lost sales from Japan fall from $26.27 billion to $18.24 billion,
and the extra duty from $9.78 billion to $6.91 billion. The cars have not become free: their own duty is the car list,
which the page offers as a product list. Chosen, it charges 9903.94.41 (15 - 2.4 = 12.6 points) on its 77.9% of the group, and the share off the
lists is not taken out a second time. The list's slice is already that 77.9%, so the rest of the group is charged the
country-wide duty in full. With the car list Japan's central lost sales are $28.08 billion.

**Checks.** A dbt test holds the 10-digit lines to the 6-digit totals, partner by partner and code by code, so a line
the join to the list entries drops or counts twice fails the build. The hand-made test refresh names one lumber line
under both 4407 and 4407.11.00, and it is still one row. Other dbt tests keep the dollars off the lists between zero
and the group's imports. The diversion and every-origin pages read the same share, because they get each group's
coverage the same way. On Snowflake the 10-digit file lands in its own RAW table, `CENSUS_HTS10`. Terraform creates
the table with a file format of its own; LOADER may only insert into it and TRANSFORMER may only select from it. One
COPY INTO appends the file (`dbt run-operation load_census_hts10`). That path is written and compiled, and has never
run against Snowflake.

What the codes cannot say: a line on the car list holds a few goods note 33(c) sends to 9903.94.02, which carries no
extra duty (vehicles that are "not passenger vehicles ... and light trucks"), and a line on the cabinet list holds goods
note 37(g) sends to 9903.76.04. Here those count as on the list, as they do in the list marts.

For Canada and Mexico a second share joins: the part of a group entered free under USMCA (section 19). A car that is
claimed and a car that is not both pay the car duty and not the country-wide one, so the share left for the
country-wide duty is the share not claimed times the share off the car list. That product assumes claims are spread
evenly over cars and the other goods of the group, because the claims are kept by 6-digit code and group, not by
list. Canada's transport equipment is 40.17% off the car list, so the duty reaches 0.5215 x 0.4017 = 20.9% of it
over the latest 12 months; its lost sales fall from $13.67 billion to $8.82 billion, Mexico's from $27.26 billion to
$18.65 billion. If cars are claimed more often than trucks and parts, this is too low a share for the duty to reach.

### A share that meets a condition, and the importer's choice of one of two headings

**A condition no code can show.** Five lists are not lists of codes but of goods that meet a condition: drones whose
"critical components and technology" are certified as American (US note 43(d): 9903.08.23 for the UK at + 10%,
9903.08.24 for the EU, Japan, Korea, Switzerland, Liechtenstein and Taiwan at 15% in all), truck parts the importer
certifies are for US truck production or repair (9903.74.09), intermodal chassis (9903.91.12) and ship-to-shore cranes
(9903.91.14) of China. The trade data shows a code, never a certificate. The page used to ask "do the goods meet it?"
and charge all of the trade or none. An analyst rarely knows that all or none of a partner's drones are certified, so
the page now asks for a share, from 0 to 100%, of the listed trade that meets the condition (the field "Share meeting
the condition"). That part pays the list's duty; the rest pays the heading the note pairs the list with (next
part). Left empty, or set below 0 or above 100, the page comes back with a message naming the field.

**Where the uncertified goods go: the paired heading.** A drone that fails the certification does not escape the
drone duties. US note 43(a) makes the drone headings 9903.08.21 to 9903.08.26 "mutually exclusive, such that an
imported article will be subject to no more than one of these headings", and each heading of note 43(c) begins
"Except as provided in headings 9903.08.23-9903.08.26". Read together: a UK drone whose parts are certified is under
9903.08.23 (+ 10%); one whose parts are not falls back to the heading of note 43(c) that names its code, 9903.08.21
(+ 100%) for docking stations, heavy-drone parts and drones with thermal imaging, or 9903.08.22 (+ 25%) for drones
without. The dbt model `int_condition_pairs` writes down this pair for each of the five conditional lists, with the
sentence of the stored note it rests on (a test finds each sentence in the stored chapter 99 text, word for word):

| Conditional list | Falls to when not met | Because |
|---|---|---|
| 9903.08.23, UK drones, certified | 9903.08.21 or 9903.08.22 | note 43(a): "mutually exclusive" |
| 9903.08.24, EU and four others' drones, certified | 9903.08.21 or 9903.08.22 | the same |
| 9903.74.09, truck parts, certified | 9903.74.08, but on none of its codes | note 38(j)(ii) |
| 9903.91.12, intermodal chassis of China | 9903.91.13 | 9903.91.13's "except as provided in heading 9903.91.12" |
| 9903.91.14, ship-to-shore cranes | 9903.91.15 | note 31(l)(i) |

The UK's certified drones reach $2,222,032,570 of its transport equipment (2023 trade by code) and $21,217,224.23 of
its machinery (1/60 of its $171,357,896 of 8504.40, since 8504.40 has five subheadings and the listed one twelve
lines, and 1/20 of its $367,225,186 of 8537.10). Every one of those lines is also on 9903.08.21's list. At 40%
certified:

| UK transport equipment, 40% certified | Dollars | Points | Duty |
|---|---|---|---|
| certified, under 9903.08.23 | 40% of $2,222,032,570 = $888,813,028 | 10 | $88,881,302.80 |
| not certified, under 9903.08.21 | 60% of $2,222,032,570 = $1,333,219,542 | 100 | $1,333,219,542.00 |
| total | | | $1,422,100,844.80 |

Before this change the uncertified 60% paid nothing on top of the country-wide duty, so the list's duty was the
first row alone, $88.9 million: sixteen times too little. At 0% certified all of it pays 100 points, at 100% all of it
pays 10. Six drone codes (8806.21, .22, .23, .91, .92 and .93) are printed under both 9903.08.21 (with thermal
imaging) and 9903.08.22 (without), and the code cannot tell which. The page charges the higher unless the importer
claims the lower: then the UK's $179,177 of those codes pays 25 instead of 100, and the total is $1,422,020,215.15.
Germany's drones work the same way: at 40% certified, its transport equipment pays 0.4 x $867,716,195.50 x 12.79%
(15% in all, less the group's ordinary 2.21%) + 0.6 x $867,716,195.50 x 100% = $565,022,077.86.

**When the pair names nothing: truck parts.** Certified truck parts (9903.74.09) pair with 9903.74.08, the ordinary
truck-parts list. But note 38(j)(ii) leaves "articles classifiable in the provisions of subdivision (i) of this note"
(9903.74.08's codes) out of 9903.74.09's list. So no code is on both lists, and an uncertified good of 9903.74.09's
list is on no list at all. For the UK's transport equipment, $10,806,229,549.67 on the list, at 50% certified:
0.5 x $10,806,229,549.67 x 25% = $1,350,778,693.71, and nothing more on the other half. One could have expected that
half to pay 9903.74.08's 25%; the note says it cannot, and the page puts it in the column "Of which off the lists".

The country page shows both parts in a table, "Both parts of the stated list" (certified dollars; uncertified
dollars; of those, the dollars the paired heading names, its points and duty; and the dollars off the lists), and the
country CSV carries the same columns (`paired_headings`, `uncertified_share`, `uncertified_paired_share`,
`uncertified_paired_duty_usd`).

**The UK's cars and their quota.** Note 33(i) gives the UK's passenger vehicles a tariff-rate quota: under heading
9903.94.31 they pay 7.5% on top instead of the car list's 25%, but only up to 100,000 vehicles a year (65,205 in
2025), and "Articles entered in excess of this quantity are subject to all applicable tariffs". A quota is a cheap
rate for the first so many units. The note also caps each quarter: no more than 25,000 vehicles in January to March,
April to June, July to September or October to December, "except to the extent of any unused quantity carried
forward from a prior quarter", and Customs carries the first quarter's unused vehicles to the third and the second's
to the fourth. So the quota fills in order of entry: once a quarter's 25,000 are in, every later car of that quarter
pays 25, even if the year as a whole stays under 100,000.

The trade data has dollars by code, not vehicles, so Census's monthly import files count them: each month's file
gives the year to date of every 10-digit line, and a month is its file less the one before. The limits are in force
for 2026, so the quota is filled with 2026's own cars, month by month, as Census publishes them
(`data/census/quota_monthly_hts10_2026.csv`: 168 lines, January to October 2026, 79,181 cars and $5,707,325,286; on
18 December 2026 Census had not yet published November). A month Census has not published yet takes the same month of
2025 as a stand-in (`data/census/quota_monthly_hts10.csv`, 2025's twelve months), and every month carries its mark,
actual or stand-in, with the date the actual figures run to.

To check the 10-digit lines were read right, the same pass through Census's files also adds up the UK's imports by
6-digit code and month on their own. Each of the quota's twelve subheadings is the only one of its 6-digit code
(8703.40.00 is all of 8703.40), so the lines must add up to those totals to the dollar, every month; a dbt test
(`quota_year_lines_add_up_to_census_hs6`) stops the build if a single line is dropped or a dollar is off.

The dbt mart `quota_fill_monthly` then fills the quota in order of entry, quarter by quarter:

| 2026 | Months | UK cars | Room in the quarter | Within | Beyond | Room used |
|---|---|---|---|---|---|---|
| Jan to Mar | actual | 5,558 + 5,441 + 11,116 = 22,115 | 25,000 | 22,115 | 0 | 88.46% |
| Apr to Jun | actual | 5,410 + 8,732 + 9,269 = 23,411 | 25,000 | 23,411 | 0 | 93.64% |
| Jul to Sep | actual | 10,527 + 7,571 + 5,864 = 23,962 | 25,000 + 2,885 unused from Jan to Mar = 27,885 | 23,962 | 0 | 85.93% |
| Oct to Dec | October actual, November and December 2025's | 9,693 + 4,880 + 10,061 = 24,634 | 25,000 + 1,589 unused from Apr to Jun = 26,589 | 24,634 | 0 | 92.65% |
| year | | 94,122 | 100,000 | 94,122 | 0 | 94.12% |

No quarter of 2026 has gone past its room, so no car has paid the list's 25 yet: all $6,895,152,709 of the year's
cars' dollars are within, a share of 100%. Of the year's 100,000, the ten published months used 79,181 (79.18%). The
tightest quarter is the second (23,411 of 25,000, 1,589 to spare); the fourth has 26,589 of room, and with October's
9,693 in, November and December could bring 16,896 more cars before the 25% bites (2025 brought 14,941 in those two
months). That is the figure a compliance team watches: the room left in the current quarter, not the year.

2025 was different. Filled with the same limits, 2025's first quarter brought 46,747 cars: January's 11,254 fit,
February's first 13,746 fit and its other 2,846 did not, and March's 18,901 were all beyond. Census does not say in
what order a month's cars came in, so the cars within a month are valued at that month's own average:
2,846 x $912,551,097 / 16,592 = $156,528,472.88 of February beyond. On 2025's months only $5,895,694,684.12 of
$7,211,473,115 (81.75%) were within, which is what the country page charged before 2026's months replaced them.

A small worked example shows the split when a quarter crosses 25,000 inside a month (tests/test_quota_fill.py, in
Python and in dbt): January 8,000 cars for $400,000,000, February 11,000 for $462,000,000, March 9,000 for
$585,000,000 ($65,000 a car). January and February take 19,000, so March's first 6,000 fit and 3,000 pay 25: 6,000 x
$65,000 = $390,000,000 within and $195,000,000 beyond. The quarter owes $1,252,000,000 x 7.5% + $195,000,000 x 25% =
$93,900,000 + $48,750,000 = $142,650,000.

The country page applies the year's share of dollars within to the twelve subheadings in the 2023 trade by code:

| UK transport equipment on the car list | Dollars | Points | Duty |
|---|---|---|---|
| cars within the quota | $6,573,183,504 x 100% = $6,573,183,504 | 7.5 | $492,988,762.80 |
| beyond it: 8704's light trucks, which the quota does not name | $6,574,280,137 - $6,573,183,504 = $1,096,633 | 25 | $274,158.25 |
| total | | | $493,262,921.05 |

against $703,143,657.52 when 2025's months stood in for the whole year and $1,643,570,034.25 if all paid 25. Over the
$11,314,039,162 the UK sold in transport equipment that is 4.36 points of duty. The page shows "Within and beyond the
tariff-rate quota" beside the list with a table of the four quarters, each marked actual, part actual or stand-in,
its room, cars within, room used and the month the limit was reached, and says the date the figures run to. The fill
by month is the Tableau fact `quota_fill` (its sheet colours each month by its mark) and the Power BI table
`tableau_quota_fill`, whose measures give the cars within, the share within, the duty, the share of the year's limit
used, the room used in one quarter, the cars of the actual months and the date the figures run to; tests follow the
measures and the workbook's formulas in Python to the country page's figures within 0.01 points.

**Paired with another list.** A certified drone part can also be a car part. The marts pair a list on a stated
condition only where a proclamation settles what a good on both pays, and Proclamation 11055 does for the drones and
the car parts list (both add for the UK, 10 + 25; the cap first for the EU, tests/test_drone_cap.py). So the page
takes the certified drones with the car parts list; certified truck parts, which no proclamation pairs, are still
taken alone, and the page says why. With a share, each part of the trade that holds the drone list splits in two, and
the uncertified drones pay 9903.08.21, which clause (3) of the same proclamation also adds to the car parts duty:

| UK machinery, 40% certified | Dollars | Points | Duty |
|---|---|---|---|
| on the drone list only, certified | 40% of $2,855,964.93 | 10 | $114,238.60 |
| on the drone list only, not certified | 60% of $2,855,964.93 | 100 (9903.08.21) | $1,713,578.96 |
| on the car parts list only | $1,577,281,814.52 | 25 | $394,320,453.63 |
| on both, certified | 40% of $18,361,259.30 | 10 + 25 | $2,570,576.30 |
| on both, not certified | 60% of $18,361,259.30 | 100 + 25 | $13,770,944.47 |
| total | | | $412,489,791.96 |

Before the pairing the two uncertified rows paid 0 and 25, and the total was $399,759,457.42. The share is a range to
try, not a count. On the shipment page, where the code is known, the uncertified part of the value already paid the
heading the certification replaces (below).

**One of the two: the importer's choice.** Some pairs of lists pay one duty, not two. Proclamation 10984 says so for
trucks against passenger vehicles (clause (9)) and for truck parts against car parts (clause (12): "An importer of
record may declare an automobile part ... as subject to the automobile parts tariff ... or to the MHDVP tariff"). The
law leaves the choice to the importer. Until now the page charged the larger of the two, which is the most the goods
could owe. Where the two rates are equal (25 and 25) that changes nothing. Where they differ, the larger overstates
what an importer who may choose would pay, so the page now asks which heading the importer claims: the higher, the
lower, or a named heading.

The case that matters is the electric goods vehicle, 8704.60. Its one subheading, 8704.60.00, is on the truck list
(9903.74.01, + 25%) and on the passenger-vehicle and light-truck list. Japan's and Germany's own rate on that second
list is 15% in all (9903.94.41, 9903.94.51). Japan sold the US $13,528,069 of 8704.60 in 2023:

| Claim | Points above an ordinary 25% (8704.60.00's own rate) | Duty | Points above Japan's transport average, 2.4% | Duty |
|---|---|---|---|---|
| the higher, or 9903.74.01 | 25 | $3,382,017.25 | 25 | $3,382,017.25 |
| the lower, or 9903.94.01 | 15 - 25 is below 0, so 0 | $0.00 | 15 - 2.4 = 12.6 | $1,704,536.69 |

A truck that already pays 25% of ordinary duty owes nothing more under a 15% rate in all. Charging the larger would
add $3.4 million that a Japanese importer need not pay. The choice reaches sets of three and more lists the same way:
a part with a "one of the two" pair charges the claimed heading of the pair and adds the others.

**On a shipment.** The worksheet charged both truck headings until now: a $10,000 truck of 8704.60.00 entered
under 9903.74.01 and 9903.94.01 owed 25 + 25 + 25 = $7,500 of duty. It now owes $5,000. The heading not claimed
is shown at $0.00 with clause (9) quoted. The shipment form also takes the share of the value that meets a stated
condition. For the German docking-station part ($10,000, 2.7% ordinary), 40% certified pays the cap's 12.3 points on
40% and the uncertified heading 9903.08.21's 100 points on the other 60%: 0.4 x 12.3 + 0.6 x 100 = 64.92 points,
$6,492.00, so $9,262.00 of duty with the car parts duty. The workbook keeps the share as an input its formula reads,
and the brief's table states the share and the heading claimed.

**In Power BI.** Two What-if tables feed the list measures: `Condition share` (0 to 100 in steps of 1, 100 when none
is chosen) and `Claimed heading` ("higher", "lower" or any list heading, "higher" when none is chosen). `Listed duty
(points)` is now the sum of two measures: `Listed duty, certified (points)` charges a list marked `needs_statement` on
the chosen share of its trade at its own rate (and a list with a quota its dollars within the quota at the quota's
rate), and `Listed duty, uncertified (points)` charges the rest of a conditional list's dollars that its paired
heading names at that heading's points (the lower of two when "lower" is claimed). For the UK's drones in transport
equipment at 40%: 0.79 points certified and 11.78 uncertified, 12.57 in all, which is $1,422,100,844.80 over the
group's $11,314,039,162 of imports. `Duty on two lists (points)` and `Duty on chosen lists (points)` charge the
paired heading and the quota part by part, as the app does. `Duty on two`, `three` and `chosen lists (points)` charge
the claimed heading of a "one of the two" pair. Tests follow each measure in Python and hold it to the app within
0.01 points: the drone lists alone and the drone pairs at 0, 40 and 100% under both claims, the truck pair under each
claim, the UK's cars with their quota alone and in pairs, and every set of lists with the lower heading claimed.

## 19. USMCA claims: how much of Canada's and Mexico's trade the condition frees

**What a USMCA claim is.** USMCA, the trade agreement between the United States, Mexico and Canada, lets a good
made in the region enter the US free of duty, but only if the importer asks for it and the good really qualifies
under the agreement's rules of origin (section 8 shows how a good is tested). Asking is called claiming: on the
customs entry the importer writes the letter "S" (or "S+") next to the good, the special program indicator for USMCA,
and keeps the proof of origin in case Customs asks. A Canadian good that does not qualify, or whose importer does
not bother to claim, enters at the ordinary rate instead. In plain words, a claim is the importer saying "this good
was made in North America under the agreement's rules, so let it in free", on the form, good by good. Since 2025 a
claim saves more than the ordinary duty: it also lifts Canada's or Mexico's extra country-wide duty from the good.
Nothing about the good itself changes; only the paperwork decides whether it pays.

**Why the share matters.** Canada's country-wide duty (heading 9903.05.29, 10 points; Mexico's is 9903.05.55)
does not apply to "any products of Canada entered free of duty under the United States-Mexico-Canada Agreement"
(US note 52(g), heading 9903.05.93; 52(h) and 9903.05.94 for Mexico). That is a condition, not a list (section 8,
"three kinds of gate"), so no HTS code can say whether a good escapes the duty. Before, the scenario could only
say that somewhere between none and all of that trade escapes it: the assumption `condition_met`, drawn from 0 to
1 with 0.5 in the middle. It was the widest range left: one end of it lost Canada $49 billion more sales than the
other. Whether a claim was made is recorded at the border, so the share can be counted instead of assumed.

**Where the share comes from.** The US Census Bureau publishes every import line by 10-digit code, country and two
more codes (`tariffatlas/sources/census.py`):

- the **program indicator** the importer claimed (S or S+ for USMCA, C for civil aircraft, 0 for none);
- the **rate provision**, on what terms the good entered: 10 free at the ordinary rate, 18 "articles claiming free
  entry under special programs", 19 free under a free rate of chapter 99, 61 dutiable at the ordinary rate, 69
  dutiable at a chapter 99 rate, and so on ([docs/DATA.md](DATA.md) quotes the whole list).

A dollar counts as **entered free under USMCA** when it carries S or S+ and a free rate provision. In January and
February 2025 no Canadian or Mexican line had rate provision 19. From March 2025, when a USMCA claim also freed a
good from the new chapter 99 duty, Canada's lines at 19 came to $22.6 billion in that month alone and those at 18
fell from $25.1 billion in two months to $2.5 billion: the claims moved to 19. So the share is counted from April
2025, the first whole month under the duty, to the latest month Census has published: October 2026 when this was
written, 19 months. Each month is stored as its own file (`data/census/usmca_monthly/2026-10.csv`): that month's
file's year-to-date figures less the file before it (January stands alone, since its year to date is the month).
Added up, the nine months of 2025 give exactly the April-to-December figures stored before, all 28,829 lines of
partner, code, program and rate provision to the dollar. A dbt model, `warehouse/models/marts/usmca_claimed_share.sql`,
adds the dollars up by WITS product group.

The months do not all look alike. Of Canada's imports in chapters 1 to 97, 81.8% was claimed in April 2025 and 84.4%
in December 2025, then 80.3% in January 2026, 70.4% in June and 69.4% in October; Mexico went from 78.9% to 81.8% and
back down to 71.0%. Over all 19 months together the share sits between the two: 76.9% for Canada and 76.3% for
Mexico over every group. The country page now uses the latest 12 months instead (below, "Why recent months
matter"); every page says which months it counted.

**One group by hand: Canada, machinery and electrical goods (HS chapters 84 and 85).** The test
`tests/test_usmca_scenario.py` checks these figures.

| April 2025 to October 2026 (Census, imports for consumption) | Dollars | Share |
|---|---|---|
| All US imports of the group from Canada | $66,816,682,889 | 100% |
| Entered free with a USMCA claim | $50,341,089,022 | **75.34%** |
| Claimed under USMCA but dutiable all the same | $4,049,689,163 | 6.06% |
| Dutiable, claimed or not | $9,828,255,691 | 14.71% |
| Free without a claim (free at the ordinary rate, goods returned and the like) | $6,647,338,176 | 9.95% |

The table is the whole group over every month. The country page reads the share on the trade off note 52's
unconditional lists (next section but one) and over the latest 12 months held, November 2025 to October 2026:
$30,350,829,337 claimed of $41,751,935,382, **72.69%** (over all 19 months the same trade was 75.35% claimed, the
whole group's figure being 75.34% too). The scenario then works as before (section 4), with 0.7269 in place of the
assumed 0.5. Of the group's US imports by code (2023), 95.06% are on no unconditional list of note 52, so the 10
points could reach at most that share:

    share the duty reaches = 0.9506 - 0.7269 x (0.9506 - 0) = 0.9506 x 0.2731 = 0.2596
    extra rate on the group = 10 points x 0.2596 = 2.60 points

On $41.72 billion of the group's trade (WITS, 2023, old rate 0%), at the central elasticity 2.53 and pass-through
0.95, Canada loses **$2.54 billion** of sales in this group. With half the trade taken to meet the condition it was
$4.50 billion, and the range ran from $0 (all claimed) to $8.34 billion (none claimed). For the whole of Canada's
scenario the lost sales go from $20.99 billion ($6.99 to $34.50 billion) under the assumption to **$6.55 billion
($4.72 to $8.04 billion)**; Mexico's from $35.23 billion ($11.70 to $58.03 billion) to **$16.41 billion ($11.83 to
$20.11 billion)**. What is left of the range comes from the elasticity and pass-through. (Until the covered share of
every chapter was measured by 10-digit line, below, they were $6.60 and $16.43 billion, against $21.26 and $35.36
billion half met; until that of the 13 claim chapters was, $6.58 and $16.41 billion; until the steel, aluminum
and truck chapters were read by line too, they were $6.56 and $16.43 billion; until the claims were read by 10-digit
number off the car and wood lists, next subsection, $8.82 and $18.65 billion. Before passenger vehicles
left the country-wide duty, the figures off the lists were $13.67 and $27.26 billion; with each group's whole share
over all 19 months, as the page did before that, $13.08 and $24.16 billion; with April to December 2025 alone, $11.25
and $21.14 billion.)

**Close, not exact.** The issue that asked for this took a free entry under a special program (rate provision 18 or
19) to be a USMCA claim. For these two partners that is close, since USMCA is the only trade agreement open to them:
over chapters 1 to 97 and April 2025 to October 2026, 78.14% of Canada's imports were free under 18 or 19 and 76.89%
were free with a USMCA claim (Mexico 79.40% and 76.31%). It is not exact, because 18 and 19 also hold civil aircraft
(indicator C) and free chapter 99 entries with no claim. In some groups the gap is wider: Canada's vegetables are
96.9% against 88.9%, its stone and glass 91.5% against 87.9%. So the scenario uses the claim indicator, and the page
shows both. Four things still keep the figure from being exact:

- The months run from April 2025 to October 2026. In 2025 the claim freed goods from heading 9903.01.10, under a
  condition in nearly the same words as today's heading 9903.05.93; the share fell through 2026 (above).
- The share is of the trade off note 52's lists, and outside the 13 chapters where a section 232 list names lines
  of 8 or 10 digits that trade is measured by splitting each 6-digit code evenly over its 8-digit subheadings, as
  the covered share is; there the claims are stored by code, not by subheading. In those 13 chapters both the claims
  and the covered share are read by 10-digit number (the subsections below).
- The trade the scenario scales is of 2023, the claims of 2025 and 2026.
- Census counts claims as filed; a claim Customs later denies is still counted.

Chapters 98 and 99 (US goods returned, repairs abroad) are left out: they are not goods by HS chapter, and $11.5
billion of free entries without a claim there would otherwise pull down Canada's share for miscellaneous goods.

**With a product list.** When the scenario adds a section 232 list (section 18), the country-wide duty, and so the
USMCA condition, reaches only the goods off the list. The mart also gives the share on that trade, each code's
dollars counted for the part of it the list does not name (the same split over 8-digit subheadings as the list
itself). Off the passenger-vehicle list, 74.1% of Canada's transport equipment was claimed, against 48.3% of the
whole group, because cars and light trucks that pay the vehicle duty are claimed but dutiable (every month held;
the page reads the latest 12, 71.1%). With two lists the duty reaches only the goods on neither, so the share is read
on that trade: the scope `9903.82.02+9903.94.05` (steel and car parts) counts each code's dollars for the part of
it that neither list names, unit by unit on the split `list_pair_overlap` uses, so a good on both lists is taken
out once. Each of the 78 pairs of lists in force that reach Canada and Mexico has its scope.

### Why the split matters: a car claimed but dutiable

The country-wide duty never reaches passenger cars and light trucks (heading 9903.05.90 leaves them to their own
section 232 duty, section 18), so the scenario charges it only on the share of a group off the car list. Until
December 2026 it then took the share of that trade meeting the USMCA condition to be the claimed share of the whole
group, cars included: the claims were known by 6-digit code, so the claimed share and the share off the car list had
to be taken as independent, as if a car were as likely to be claimed free as anything else. It is not, and in a way
that is easy to miss: Canada's cars are nearly all claimed under USMCA, but a claim does not lift their own section
232 duty, so they enter **claimed but dutiable** and do not count as "entered free of duty under" the agreement.

**By hand, from one stored month.** Census's monthly files are also kept by 10-digit number in chapters 44, 87 and
94 (`data/census/usmca_monthly_hts10/2026-10.csv`), where the car list (note 33(b), heading 9903.94.01: 17
subheadings of 8703 and 8704) and the wood lists name their lines. Take Canada's lines of chapter 87 in October
2026, put each on the car list when an entry of the list is the start of its number, and add up:

| Canada, chapter 87, October 2026 | Imports | Claimed, entered free | Claimed, but dutiable |
|---|---|---|---|
| Passenger cars and light trucks (on the car list) | $2,403,424,997 | $143,164,821 (5.96%) | $2,237,823,102 (93.11%) |
| Everything else in chapter 87 (parts, trucks, trailers ...) | $1,429,710,947 | $994,677,758 (69.57%) | |
| The chapter as one | $3,833,135,944 | $1,137,842,579 (29.68%) | |

Read by code, the scenario would set 29.68% against the parts and trucks the country-wide duty reaches; they are
69.57% claimed free. Over the latest 12 months the whole of Canada's transport equipment (HS 86 to 89) was 47.85%
claimed free, the part off the car list **71.09%** ($17,802,067,575 of $25,042,157,076). In the scenario the share the
10 points reach in the group is 1 x (1 - 0.7109) x 0.4017 (the part off the car list) = 11.6% instead of 1 x
(1 - 0.4785) x 0.4017 = 20.9%. Over all of Canada's groups the claimed share goes from 75.55% to 85.15% and the
central lost sales from $8.82 billion to **$6.56 billion**; Mexico's from 69.20% to 77.57% and $18.65 billion to
**$16.43 billion**. On the diversion page Canada's loss (CES) goes from $8.62 to $6.50 billion; with every origin
under its own duty at once Canada gains $4.63 billion instead of $2.58 billion and Mexico $1.38 billion instead of
losing $0.49 billion.

**How the warehouse does it.** The dbt model `usmca_claims_monthly_hts10` loads the 10-digit files month by month,
like `usmca_claims_monthly` (incremental: a new month's file adds that month and nothing else). Each line is marked
on or off the car and wood lists by the same rule as the vehicles mart (`int_usmca_hts10_lines`), and in a month that
has the lines, the three chapters are read line by line instead of by code (`int_usmca_claims_parts`). A line is
wholly on a list or wholly off it, and every scope but the whole group leaves the car and wood lines out. A dbt test
holds each month's lines to the 6-digit file of the same month to the dollar, partner by partner, code by code,
program by program, so nothing is lost or counted twice in the swap. The same reading fixes a code split between a
list and the goods off it, where the old rule took the code's share for both parts: in the latest 12 months only 8
codes are split, the largest Mexico's upholstered wooden seats (9401.61), 10.4% claimed free on the wood list and
99.1% off it.

### Steel derivatives and truck parts, line by line

The car and wood lists are not the only ones that name lines finer than a 6-digit code. The steel and aluminum
derivatives of US note 16(c) (heading 9903.82.02) name 224 subheadings of 8 digits and 21 lines of 10, and the parts
of medium- and heavy-duty vehicles of note 38(i) (heading 9903.74.08) 145 subheadings and 37 lines, spread over
chapters 40 (tyres), 70 (glass), 72 to 76 (iron, steel, copper, aluminum), 83 (fittings), 84 (engines, pumps,
compressors), 85 (electrical parts), 87, 90 (instruments) and 94 (seats). Canada and Mexico ship most of what the US
buys of both, and claim USMCA on much of it. So the monthly files by 10-digit number now cover every chapter where
one of these lists, or the car and wood lists, names a line of 8 or 10 digits: 13 chapters (`census.CLAIM_CHAPTERS`),
about 15,000 lines a month instead of 2,500. A test works the 13 out of the stored lists again, so a list that comes
to name a line in a fourteenth chapter shows, and the refresh and the Airflow task stop until it is added.

**Why an even split misleads.** By code, a 6-digit code's claims had to be spread evenly over its subheadings. In
8414.59 (fans, blowers, turbochargers) the truck parts list names one of four subheadings (8414.59.30,
turbochargers) and one of the four lines of another (8414.59.65.40, fans for motor vehicles), so 5/16 of the code's
trade, and the same 5/16 of its claims, were put on the list. Line by line the two parts are nothing alike. Mexico,
November 2025 to October 2026:

| Mexico, 8414.59 | Imports | Claimed, entered free |
|---|---|---|
| Lines on the truck parts list | $470,560,409 | $160,475,077 (34.1%) |
| Lines off it | $470,778,168 | $301,703,364 (64.1%) |

The even split gives both parts the code's 49.1%. Air compressors and the like (8414.80) are starker: 8.8% claimed
free on the list, 43.7% off it.

**By hand, Mexico's truck parts over the latest 12 months.** Take every line of
`data/census/usmca_monthly_hts10/2025-11.csv` to `2026-10.csv` that an entry of heading 9903.74.08 starts, and add
up the imports and the dollars claimed free (program S or S+, a rate provision that is not dutiable). Then do the
same the old way from the 6-digit files (`data/census/usmca_monthly/`): each code's dollars times the share of its
subheadings (and of their 10-digit lines) the list names, the rule of `int_list_units`.

| Mexico, truck parts (9903.74.08), Nov 2025 to Oct 2026 | Imports on the list | Claimed, entered free |
|---|---|---|
| Line by line | $64,346,793,314 | $49,772,201,161 (**77.35%**) |
| Even split over each code's subheadings | $59,534,276,099 | $47,151,615,006 (79.20%) |

The even split puts $4.81 billion too little on the list and takes 1.85 points too much of it as claimed. Inside the
list the claims differ by chapter: engines, pumps and bearings (chapter 84) 63.72%, electrical parts (chapter 85)
89.50%. The test `test_mexicos_truck_parts_worked_by_hand_line_by_line_and_by_the_even_split` repeats both sums.

**What the page reads, and what it changes.** The country page charges the country-wide duty only on the trade off
the chosen list, so the USMCA condition is read on that trade (scope `9903.74.08`), now every line of the 13 chapters
on or off the list by its own number. Chapter 87 was already read this way (the subsection above), so the change
comes from the other twelve. Mexico with the truck parts list chosen: the claimed share off the list over the
latest 12 months goes from 80.49% to **80.71%** and the central lost sales from $39.30 billion to **$39.22 billion**.
With no list (off note 52's lists), Mexico's lost sales go from $16.43 billion to **$16.41 billion** and Canada's
from $6.56 billion to **$6.58 billion**: there the lines only decide which goods note 52's lists take out, and the
only group that moves is miscellaneous goods, where codes of chapter 90 (instruments) that those lists name in part
now count their own lines (Canada's trade off the lists in the group $10.28 billion to $10.52 billion, claimed 82.71%
to 82.45%). The steel list moves
less, because a 6-digit code there is rarely split: only 6 codes are, for each partner, against 35 for Mexico's
truck parts outside chapter 87.

**How the warehouse does it.** `int_usmca_hts10_list_marks` gives one row for each line and each list that names
it, by the same rule as the lists' units (an entry is the start of the line's number; a list whose note leaves out
another list's codes does not name its lines). `int_usmca_hts10_lines` turns that into one row per line with a flag
for the car, wood, steel and aluminum, truck and truck parts lists and the list of headings. The marks are taken at
every build and not stored in the incremental model `usmca_claims_monthly_hts10`, which takes in each month once: a
list amended later (note 16(c) gained 407 codes in August 2025) must mark every month's lines by its entries as they
now read. Two dbt tests guard the swap: every month's lines add up to the 6-digit file of the same month to the
dollar in all 13 chapters, and on every line the dollars claimed stay between nothing and the line's imports.

The Tableau fact `tableau_usmca_claims` carries the two new scopes (off the steel list, off the truck parts list)
beside `all` and `note52`, and the Power BI claims measures read them from the scope slicer: with `9903.74.08` on the
slicer and Mexico in view, *Claimed share, latest 12 months (%)* gives 80.71, the page's figure; a test follows every
window for both partners and both lists to the page within 0.01 points.

### Why recent months matter

A share is only as good as the months it is counted over. Canada's claims were 84.4% of its trade in December 2025
and 69.4% in October 2026. Two things moved them. Some goods became dutiable even with a claim: from October 2025
Canada's sawn wood (heading 4407, on the softwood lumber list of 9903.76.01) entered claimed but dutiable, $135
million in October 2025 against $27 thousand in September, because a USMCA claim does not lift a section 232 duty.
Meanwhile Canada's imports grew from $27.3 billion in April 2025 to $33.3 billion in October 2026, so the later,
less claimed months also carry more dollars. A share that pools all 19 months gives the high months of 2025 as much say as the latest
ones, so it says more of today's trade escapes the duty than really does, and the duty, and the sales lost, come out
too low.

The dbt mart `usmca_claimed_share_recent` reads the share three ways (the weights sit in one dbt macro,
`warehouse/macros/month_windows.sql`):

- **every month held**, each month weight 1: the pooled share, as before;
- **the latest 12 months**, each weight 1, the months before weight 0. This is the one the country, diversion and
  every-origin pages use. A
  whole year counts each calendar month once, so a seasonal swing cannot tilt it, and it is easy to explain: last year's claims over last year's imports;
- **weighted**, every month with weight 0.5 raised to (months before the latest / 6): the latest month 1, six months
  back 0.5, a year back 0.25. Of the 19 months' weight, 56% falls on the latest six. It leans hardest on the present,
  but also on whatever happened in the last few months alone.

In each case the share is the weighted claimed dollars over the weighted imports, which is the same as averaging the
monthly shares with each month weighted by its weight times its imports. So it can never fall below the lowest
month it takes in or rise above the highest; a dbt test checks that for every partner, scope and group.

**By hand: Canada's wood (chapters 44 to 49), the whole group.** From the 19 stored Census files
(`tests/test_usmca_recent_share.py` repeats the sums in plain Python):

| Months | Claimed | Imports | Share |
|---|---|---|---|
| April 2025 to October 2026 (19) | $24,033,698,780 | $28,049,195,431 | 85.68% |
| November 2025 to October 2026 (12) | $13,705,106,301 | $17,471,607,745 | **78.44%** |
| Weighted, half-life 6 months | $9,633,759,203.91 | $12,074,653,373.47 | 79.78% |

The monthly shares run from 99.3% (November 2025) down to 70.6% (September 2026); October 2026 was 71.7%.

**What it changes for Canada.** The page shows Canada's lost sales under each way of counting, with the claimed
share each used (claimed over imports off note 52's lists, in the groups the scenario reaches with a share):

| Months the share is read over | Claimed share | Canada's lost sales (central) |
|---|---|---|
| Every month held, April 2025 to October 2026 | 76.93% | $8.21 billion |
| **The latest 12 months, November 2025 to October 2026 (used)** | **75.55%** | **$8.82 billion** |
| Weighted, half-life 6 months | 74.11% | $9.29 billion |

For Mexico the same three are 70.93%, 69.20% and 68.79%, and $17.66, $18.65 and $18.81 billion. The lower the share
claimed, the more trade pays the 10 points, and the more sales are lost. The windows differ by
$1.1 billion for Canada; the choice of months is now a stated part of the figure rather than a hidden one. The
diversion and every-origin pages read the same window (two sections below), so all three pages give a group the same
share.

### Why the share off note 52's lists is the right one

Note 52(b) lists goods, by code, that no country-wide duty reaches at all: crude oil and natural gas, potash, gold,
many ores and foods (863 entries reach Canada and Mexico; the staging model `stg_note52_lists` holds every
unconditional entry of note 52, read from the stored text of the note). For those goods a USMCA claim changes
nothing: they owe no country-wide duty whether claimed or not. The claim matters only for the rest, and the covered
share (section 15) already is that rest. So the question the model needs answered is: **of the trade the lists leave
under the duty, how much was claimed?** Not: of all the trade, how much was claimed.

The two answers differ wherever a group mixes listed and unlisted goods that are claimed at different rates.
Canada's stone and glass, by hand (Census, April 2025 to October 2026; `tests/test_diversion_usmca.py` checks it):

| Stone and Glass, Canada | Imports | Claimed | Share claimed |
|---|---|---|---|
| The whole group | $15,544,401,566 | $13,659,479,081 | 87.87% |
| Off note 52's unconditional lists | $4,778,223,321.64 | $4,535,427,708.12 | **94.92%** |

More than two thirds of the group is on 52(b): unwrought gold above all ($4.27 billion, 70.0% of it claimed), then
semi-manufactured gold and silver. About a sixth of the listed trade was not claimed, and it did not need to be.
Taking the whole group's 87.87% would count that unclaimed gold as trade that failed the condition and pays the duty,
which it does not. Off the lists, 94.92% was claimed, so only 5.08% of the rest pays. The dbt model
`int_note52_code_shares` gives each 6-digit code the share of its dollars on 52(b)'s lines, read by 10-digit line in
every chapter (the same rule as the covered share, so that both are measured on the same lists; until 17 December
2026 an even split over 8-digit subheadings outside 13 chapters, which gave $6,369,576,528.50 off the lists and
94.36%; until 18 December 2026 the claims of a code listed in part outside those 13 chapters were spread over its
dollars, which gave $4,535,565,739.88 claimed), and the mart keeps each code's dollars times one minus that share as
the scope `note52`, its codes listed in part read line by line. Canada's metals show
the opposite case: 51.26% of the whole group was claimed but 25.03% off the lists. The listed goods (refined copper,
aluminum and iron scrap, unwrought nickel and zinc) were claimed almost entirely; of the $26.59 billion off the lists, $15.81 billion was claimed but dutiable all the same,
mostly steel and aluminum products under section 232. (Metals are left out of a country-wide scenario anyway, since
the schedule excepts them; the example shows that the two shares can differ either way.)

### The covered share line by line, where the claims are

The claims above are read by 10-digit line in the 13 chapters where a section 232 list names lines of 8 and 10 digits.
Until now the trade those claims are set against, the covered share of section 15, was still measured by splitting
each 6-digit code evenly over its 8-digit subheadings. The two sides of one sum were measured two ways. Census gives
Canada's and Mexico's imports by 10-digit line in those chapters every month, so the covered share can be measured
line by line there too: a code's listed share is the dollars of its listed lines over the dollars of all its lines,
over the same latest 12 months the scenarios read the claims over.

    even split  listed share = listed subheadings / all subheadings        (each subheading counts the same)
    by line     listed share = dollars of listed lines / dollars of lines   (each line counts by its trade)

They differ only where a code's listed and unlisted lines differ in size. One code, by hand: Canada's **9031.80**,
other measuring and checking instruments (Census, November 2025 to October 2026; `tests/test_covered_shares.py`
checks every figure):

| Line | What | On note 52's unconditional lists? | Dollars |
|---|---|---|---|
| 9031.80.4000 | Electron beam microscopes for semiconductor wafers | Yes, 52(b) (9903.05.86) | 532,942 |
| 9031.80.8060 | Other, for testing electrical characteristics | No (only 52(d), civil aircraft, a condition) | 8,009,470 |
| 9031.80.8070 | Other | No | 6,989,502 |
| 9031.80.8085 | Other | No | 321,426,065 |
| **9031.80** | | | **336,957,979** |

| | Listed share of 9031.80 | Of Comtrade's $265,155,950 (2023), off the duty |
|---|---|---|
| Even split: 1 of its 2 subheadings (9031.80.40 listed, 9031.80.80 not) | 1 / 2 = **50%** | $132,577,975 |
| By line: 532,942 / 336,957,979 | **0.16%** | $419,378 |

The even split treats the one subheading of electron microscopes as half the code. In dollars it is 0.16% of it: the
rest is ordinary industrial instruments, which the country-wide duty reaches. The even split took $132,158,597 too
much off the duty in this one code.

**What it changes.** In the 13 chapters note 52 usually lists all of a code's subheadings or none, and then both
rules give the same share. Only four codes are split between listed and unlisted lines, all in chapter 90 (9030.90,
9031.49, 9031.80 and 9031.90), so only the Miscellaneous group moves, for both partners:

| Covered share, Miscellaneous (chapters 90 to 97) | Even split | By line |
|---|---|---|
| Canada (Comtrade 2023, $12,118,916,043) | 96.57% ($416,164,680 listed) | **98.47%** ($185,699,057 listed) |
| Mexico (Comtrade 2023, $38,379,538,963) | 99.06% | **99.71%** |

9031.80 alone takes Canada's from 96.57% to 97.66%; the other three codes do the rest. On Canada's country page (the
latest 12 months of claims, 82.45% of the trade off the lists claimed, 89.51% of the
group off the car and wood lists), the share of the Miscellaneous group the duty reaches goes from 15.17% to
**15.47%**, $93.4 million more of its $31.27 billion. Every other group's covered share is unchanged to the cent.

The Spark step `covered_shares_hts10` (section 15) does this after `covered_shares` and rewrites Canada's and
Mexico's rows of `covered_shares.csv`, each marked by its basis (`10-digit lines` for a group with any code measured
by line, `even split` otherwise); `covered_share_codes.csv` keeps both shares side by side for every code. The dbt
model `int_note52_code_shares` takes the same line shares from the same files where they exist and the even split
elsewhere, each code marked by its basis, and a dbt test checks that the lines of every code add up to its trade in
Census's 6-digit files, to the dollar.

### Every chapter by line, and the entries that name one line

The 13 chapters were only where the claims needed lines. Note 52's unconditional lists name 8-digit subheadings in
almost every chapter, so the even split was still an assumption in the other 84. `scripts/refresh.py
census_hts10_all` now keeps Canada's and Mexico's imports by 10-digit line in every chapter, 01 to 97, for the latest
12 months (`data/census/usmca_monthly_hts10_all/`, 348,920 rows from November 2025 to October 2026; a month that
leaves the window is deleted), and the Spark step and the dbt model read the listed share off those lines everywhere.

**Why the line beats the even split, with one code.** Mexico's unwrought silver, 7106.91, has two subheadings:
7106.91.10 "Bullion and dore", which note 52(b) lists, and 7106.91.50 "Other", which it does not.

| Line | What | Listed? | Dollars, Nov 2025 to Oct 2026 |
|---|---|---|---|
| 7106.91.1010 | Bullion | Yes, 52(b) | 3,946,224,220 |
| 7106.91.1020 | Dore | Yes, 52(b) | 1,576,089,106 |
| 7106.91.5000 | Other | No | none |

| | Listed share | Of Comtrade's $2,397,533,665 (2023), off the duty |
|---|---|---|
| Even split: 1 of 2 subheadings | 50% | $1,198,766,832.50 |
| By line: 5,522,313,326 / 5,522,313,326 | **100%** | $2,397,533,665 |

The even split counts a subheading as half of the code whatever it sells. Mexico sells the US silver as bullion and
dore and nothing else under this code, so all of it is listed: the even split left $1.2 billion of exempt silver
under the country-wide duty. The rule is the same as before, only now applied in every chapter: count each line by
its dollars, not each subheading as one.

**The single-line entries.** Eight entries of note 52 name one 10-digit line, not a subheading: seven in subdivision
(b), which lifts every country-wide heading (0712.90.8550, 1204.00.0010, 1205.10.0010, 1205.90.0010, 1206.00.0031,
4407.99.0295 and 8505.11.0070), and 8419.20.0010 in (j)(1), which lifts only the United Kingdom's 9903.05.81. By code
they cannot be seen, and both sides left them out. By line they are just another listed line. Canada's rapeseed,
1205.10, has one subheading (not listed) and three lines:

| Line | What | Listed? | Dollars |
|---|---|---|---|
| 1205.10.0010 | For sowing | Yes, by its own 10-digit entry | 30,356,455 |
| 1205.10.0020 | For use as oil stock | No | 122,973,316 |
| 1205.10.0090 | Other | No | 9,315,020 |
| **1205.10** | | | **162,644,791** |

so 30,356,455 / 162,644,791 = **18.66%** of the code is off the duty, where the even split gave 0. The seven entries
held $37,629,158 of the two partners' imports in the 12 months ($33,808,143 Canada's, $3,821,015 Mexico's). The claims
leave out the same goods: a line of the 13 chapters on a 10-digit entry (4407.99.0295, 8505.11.0070) is off the
scope `note52` line by line, and in the other chapters the scope takes a code's trade off by its listed share by
line, its claims spread over the code's dollars (claims outside the 13 chapters were still read by code until the
change of the next subsection).
`tests/test_note52_lines_all_chapters.py` works the silver, the rapeseed and a hand-made refresh of both sides.

**What it changes** on the covered shares the pages read (Comtrade 2023 trade, every group now on `10-digit lines`):

| Covered share | Before (13 chapters by line) | Every chapter by line |
|---|---|---|
| Canada, Stone and Glass | 34.54% | **19.04%** |
| Canada, Minerals | 84.10% | **77.02%** |
| Canada, Chemicals | 51.29% | **50.49%** |
| Canada, Food Products | 98.33% | **98.85%** |
| Mexico, Stone and Glass | 63.97% | **51.86%** |
| Mexico, Food Products | 95.01% | **96.54%** |
| Mexico, Vegetable | 62.97% | **62.11%** |

Stone and Glass moves most because chapter 71 holds precious metals, which note 52 lists by the subheading of
bullion: Canada's 7115.90 (other articles of precious metal) is 99.94% listed by line, not 50%, and its 7106.91 99.75%.
Canada's Miscellaneous stays at 98.47% (9601.90, worked bone and ivory, adds $793,530 to the trade the duty reaches:
1 of its 4 subheadings is listed, but Canada sold none of it), and on the country page the duty now reaches $93.8
million more of the group than the even split did, not $93.4 million. The shares can move either way, since a listed
subheading can sell more or less than its even part.

Downstream, with the claims of the latest 12 months: the share of Canada's trade in the scenario that the duty could
reach falls from 59.0% to 58.4%, its central lost sales from $6.60 billion to $6.55 billion and Mexico's from $16.43
billion to $16.41 billion; on the diversion pages Canada's loss goes from $6.53 to $6.49 billion and Mexico's from
$15.50 to $15.48 billion; every origin at once, all US imports fall by $182.34 billion instead of $182.38 billion
(`scripts/results.py`, sections 4 and 8). The claimed shares over the groups move a little too (Canada 85.13% to
85.09%, Mexico 77.59% to 77.44%), because the trade off the lists is now measured by line in every chapter.

### The claims line by line in every chapter

The subsection above measured *which* trade note 52's lists take out line by line in every chapter. The claims on
the trade left were still read by 6-digit code outside the 13 chapters: a code split between a listed line and an
unlisted one kept its unlisted dollars, but took its claims as if every line had been claimed at the code's own rate.
Now they are read line by line there too.

**Why line-level claims matter.** The share claimed off note 52's lists is a ratio of two sums over the same goods:
dollars claimed under USMCA over dollars imported, both on the goods the lists leave under the country-wide duty. Read
by code, the top of the ratio is the code's claims times the share of the code that is unlisted; that is only right if
the listed and unlisted lines are claimed at the same rate. They often are not. A good on note 52's lists owes no
country-wide duty whether it is claimed or not, so its importer has little reason to file the USMCA paperwork; a good
off the lists saves the country-wide duty by claiming (10 points for Canada's and Mexico's headings in the stored
schedule), so it is claimed far more often. Spread evenly, the unclaimed listed
line drags the unlisted line's share down, and the page says more trade fails the USMCA condition than does.

**By hand, one code.** Canada's 2827.39, chlorides "Other" (chapter 28), over November 2025 to October 2026
(`data/census/usmca_monthly_hts10_all/`). Note 52(b) lists the chlorides of tin, barium, cobalt, zinc and "other"
(2827.39.25, .45, .60, .65 and .90); the chlorides of titanium, tungsten and iron are off the lists.

| Line | What | On note 52(b)? | Imports | Claimed free under USMCA |
|---|---|---|---|---|
| 2827.39.2500 | Of tin | Yes | 16,637 | 16,637 |
| 2827.39.9010 | Of lithium | Yes | 309,926 | 256,524 |
| 2827.39.9050 | Other | Yes | 67,375,068 | 21,813,939 |
| 2827.39.3000 | Of titanium | No | 6,416,717 | 6,416,717 |
| 2827.39.4000 | Of tungsten | No | 1,218,109 | 1,077,709 |
| 2827.39.5500 | Of iron | No | 5,622,437 | 5,622,437 |
| **2827.39** | | | **80,958,894** | **35,203,963 (43.48%)** |

The unlisted lines hold 6,416,717 + 1,218,109 + 5,622,437 = $13,257,263, 16.38% of the code. Off the lists:

| Canada, 2827.39, off note 52's lists | Imports | Claimed | Share claimed |
|---|---|---|---|
| Before: the code's claims spread over its dollars, 35,203,963 x 16.38% | 13,257,263 | 5,764,755 | 43.48% |
| After: each unlisted line's own claims, 6,416,717 + 1,077,709 + 5,622,437 | 13,257,263 | 13,116,863 | **98.94%** |

The listed "other" chlorides are mostly entered at the ordinary rate without a claim ($45.6 million of $67.4 million),
which is what one expects of a good the claim would save nothing on. Spread over the code, that low rate made the
titanium and iron chlorides look 43% claimed when 99% were. The imports do not move: which goods are off the lists
was already read by line; only whose claims they carry changes.

**How it is built.** The PySpark job `usmca_claims_hts10` and the dbt model `usmca_claims_monthly_hts10_all`
(incremental by month, like the 13 chapters' model) each add up the same monthly files of every chapter by month,
partner and 10-digit line; a dbt test holds the two within a cent on all 176,391 rows, and another holds the lines to
Census's 6-digit monthly files, code by code and month by month, to the dollar. The model
`int_usmca_note52_split_lines` picks out the codes outside the 13 chapters that note 52 lists only in part (44 of
Canada's codes and 33 of Mexico's, 406 lines), and `int_usmca_claims_parts` reads those codes line by line in the
months the files hold. Only those codes: a code wholly on the lists or wholly off them gives the same answer either
way, and reading every line of every chapter would multiply some 176,000 rows by every list and pair of lists of the
other scopes. The months before November 2025 have no file of every chapter, so they keep the code's rule; the country
page reads the latest 12 months, which are all by line.

**What it changes.** Across the 77 split codes the shift is small, and goes both ways (a listed line can be claimed
more than the unlisted one as well as less):

| Off note 52's lists, latest 12 months | Before | After |
|---|---|---|
| Canada, Chemicals, claimed share | 92.61% | **92.71%** |
| Canada, Food Products | 98.08% | **98.05%** |
| Canada, all groups | 85.09% | **85.09%** (85.085% to 85.089%) |
| Canada, central lost sales on the country page | $6,554,189,987 | **$6,552,201,482** |
| Mexico, all groups | 77.44% | **77.44%** |
| Mexico, central lost sales on the country page | $16,405,883,258 | **$16,405,758,475** |

So the country page still shows $6.55 billion for Canada and $16.41 billion for Mexico; Canada's Chemicals lose $3.2
million less ($224.2 million, not $227.4 million). On the diversion page the other origins gain $2.40 billion from
Canada's duty, not $2.41 billion, and every origin at once all US imports fall by $182.33 billion, not $182.34
(`scripts/results.py`, sections 4 and 8). The point is less the size than the rule: the share that meets the USMCA
condition is now read from what importers filed on each good the duty reaches, in every chapter, with no assumption
about how claims spread inside a code. `tests/test_usmca_claims_all_chapters.py` works 2827.39 from the stored files and
a hand-made code split the same way through dbt and Spark.

### The diversion and every-origin pages

Both pages take the share that meets the USMCA condition from the scope `note52`, group by group, for Canada and
Mexico, instead of half, and since this change they read it over the latest 12 months, as the country page does.

**Why the latest 12 months, here too.** Until this change these two pages pooled all 19 months while the country page
read the latest 12, so the same group of the same country carried two different shares on two pages: Canada's stone
and glass was 94.36% claimed on the diversion page and 94.59% on the country page. That is confusing, and the pooled
figure is the worse of the two for the reason above: claims fell during 2026, so pooling counts old, highly claimed
months as if they still described today's trade, and says too little trade pays the duty. A whole year is the
plainest recent window (each calendar month once, so seasons cannot tilt it), which is why it is the one used. The
pages still show the other two windows, every month and weighted, each with its share and its result, so a reader
can see how much the choice matters.

**By hand: Canada's transport equipment (HS 86 to 89)** on the diversion page, from the stored monthly files
(none of it is on note 52's lists, so the trade off the lists is the whole group, and 40.17% of the group is off the
passenger-vehicle list, the only part the country-wide duty reaches; [the worked example](WORKED_EXAMPLE_DIVERSION.md)
has every step, and `tests/test_diversion_usmca.py` repeats it):

| Months | Claimed | Imports | Share | Extra points | Canada's change (CES) | Others' change |
|---|---|---|---|---|---|---|
| November 2025 to October 2026 (used) | $24,657,207,134 | $51,526,791,551 | 47.85% | 2.095 | -$3,137,135,624 | +$1,118,762,606 |
| April 2025 to October 2026 | $39,448,332,198 | $81,744,579,594 | 48.26% | 2.079 | -$3,113,592,697 | +$1,110,266,263 |
| Weighted, half-life 6 months | | | 44.11% | 2.245 | -$3,354,055,190 | +$1,197,119,376 |

The duty reaches the part not claimed and off the vehicle list: 10 points x (1 - 0.4785) x 0.4017 = 2.095 points.
Claims on transport equipment fell from 70.7% in December 2025 to about a third from June 2026, so the 12 months lose
Canada $24 million more than all 19 months in this group, and the weighted window $240 million more.

**Over all groups.** The share below is claimed dollars over the dollars off the lists in the groups the page models
(metals are kept out by the section 232 exception heading), the same figure the country page shows:

| | Half met | All 19 months | Latest 12 months (used) | Weighted |
|---|---|---|---|---|
| Canada: share claimed | | 76.93% | 75.55% | 74.11% |
| Canada: CES change, diversion page | -$20.69 billion | -$8.04 billion | -$8.62 billion | -$9.09 billion |
| Mexico: share claimed | | 70.93% | 69.20% | 68.79% |
| Mexico: CES change, diversion page | -$33.74 billion | -$16.61 billion | -$17.53 billion | -$17.68 billion |
| Every origin at once: Canada | -$9.35 billion | +$3.14 billion | +$2.58 billion | +$2.10 billion |
| Every origin at once: Mexico | -$16.71 billion | +$0.42 billion | -$0.49 billion | -$0.60 billion |
| Every origin at once: all US imports | -$204.86 billion | -$184.24 billion | -$185.29 billion | -$185.71 billion |

With most of its conditional trade claimed and its cars out of the country-wide duty, Canada's duty is lighter than
most origins', so with every origin under its own duty at once it gains under every window of months.
Both pages show the three windows in a table under the results, and their CSV downloads carry, per row, the share and
the change under each window (the diversion file per group and method, the every-origin file per origin). Fuels are
the one group left on the assumption: all of Canada's and Mexico's fuels are on 52(b), so nothing is left to measure,
and the assumption applies to a covered share of zero.

The earlier by-hand case, Canada's stone and glass over all 19 months, still holds under that window: the duty
reaches 0.1904 x (1 - 0.9492) = 0.0097 of the group, and Canada's loss in it is $30,809,566 (against $298,884,407 with
half met); over the latest 12 months the share is 96.09%. (With the claims of its codes listed in part spread over
each code's dollars, 94.92% and 96.10%, a loss of $30,792,079.) (With its codes split evenly over their subheadings the
covered share was 0.3454, the share off the lists 94.36%, and the losses $61,906,570 and $535,367,929.)

**In Power BI.** The model now has the monthly claims (`tableau_usmca_claims`, related to the country, product group
and date tables) and the mart `usmca_claimed_share_recent` (related to country and group). The measures
`Claimed share, latest 12 months (%)`, `Claimed share, all months (%)` and `Claimed share, weighted (%)` add up the
monthly dollars by the mart's own rule (the weighted one multiplies each month by 0.5 ^ (months before the latest /
6)) and divide the sums, so they give the mart's shares; a test follows each rule in Python and finds Canada's and
Mexico's within 0.01 points of the mart for every group and over all groups. A report page draws Canada's and
Mexico's share month by month (off note 52's lists Canada's was 74.39% in April 2025, 80.23% in December 2025 and
62.85% in October 2026) with the three windows beside it. It has never been opened in Power BI.

### A new month without rebuilding the old ones

Census publishes one file a month. Each brings one new month and leaves the others as they were, so rebuilding all
of them each time would be wasted work, and on a paid warehouse wasted money. The dbt model
`usmca_claims_monthly` is **incremental**: it keeps one row per year, month, partner and 6-digit code (its unique
key), and each run adds only the months it does not hold yet. October 2026's file adds October 2026; 2025 is not read
again. If Census revises a month (it does once a year), `census_reload_from` takes that month and every later one in
again, and the unique key makes the new rows replace the old ones instead of being added twice. A test builds two
hand-made months, April and then May, twice in a row, and gets the same table and the same mart, to the dollar, as
one build of both (`tests/test_usmca_claimed_share.py`). If a month's stored file changes after the model took it in,
a dbt test (every stored dollar must be in the model once) stops the build rather than let the two disagree in silence.
On the laptop DuckDB starts empty each time, so the model takes in every month; on Snowflake the table stays between
runs. There the monthly files land in a table of their own, `RAW.CENSUS_MONTHLY`, created by Terraform with typed
columns and only ever added to (`COPY INTO` skips files it has loaded before); LOADER may add rows to it and nothing
more, and TRANSFORMER, the role dbt runs as, may only read it. This was compiled for Snowflake in CI and planned in
Terraform against mocked providers; it has never run on a Snowflake account.

## 20. Light or dark: how the pages choose a theme

Every page can be drawn in a light theme (dark text on white) or a dark theme (light text on near black). It picks
one in this order:

1. If you have pressed the theme button in the header, your choice wins. The browser keeps it (in its own storage for
   this site, called `localStorage`), so the next page and the next visit open in the same theme. Clearing the
   site's data in the browser forgets it.
2. If you have never pressed it, the page asks the computer or phone which it prefers (the "appearance" or "dark
   mode" setting, which a web page reads as `prefers-color-scheme`) and follows it, also when it changes while the
   page is open, as many phones do at sunset.

The choice is put on the page by a tiny script that runs before anything is drawn, so a reader who picked dark does
not see a white page flash first.

Why the colours are not simply inverted: a colour has to stand out from what is behind it. The test measures this
with the contrast ratio of the Web Content Accessibility Guidelines, which compares how bright two colours look:
1:1 for the same colour, 21:1 for black on white. Text must reach 4.5:1 and the map's colours 3:1. Ink #17212b on the
light page #f7f9fb is 15.44:1. The map's palest blue #5d8fc4 on the light sea #f2f6fa is 3.12:1; the pale blue the
map used before, #dbe9f6 on #eef4fa, was 1.12:1, which is why low-tariff countries used to blend into the sea. A
single ramp cannot stand out from a pale and a dark sea at both of its ends, so the light theme's ramp runs from mid
blue to navy (more tariff, darker) and the dark theme's from mid blue to near white (more tariff, brighter). Each
theme's legend shows its own colours.

## 21. Questions to expect

- *Why is each partner its own Airflow task?* Because the free Comtrade address refuses calls for minutes at a time.
  As separate tasks, a refused partner waits and retries on its own, the others go on, and a partner that never
  answers ends up in a list of gaps with its reason instead of stopping the refresh.
- *Why fetch the largest partners first, and only 40?* The 40 partners the US bought most from in 2025 are 94.4%
  of US imports by the IMF's count; the other 194 together are the rest. If a run is cut short, it should have the
  trade that moves the results. Each further partner is smaller than Ecuador's $9.0 billion.
- *Why not always use the 49 industries?* Because each extra average is one more chance of a lucky pass, and the
  corrections must count them all. With 196 averages, Holm multiplies the smallest p by 196 instead of 48, so an
  effect has to be about four times as clear to count. The 49 show where a duty lands (steel works rose 3.96 points
  when steel duties were raised; the 12's manufacturing 0.40); the 12 give each average a better chance of being
  believed. The page offers both and corrects over the set shown.
- *Why keep WITS and chapter 99 apart?* Different years and different scopes. Adding them would double count or mix dates.
- *Why does Brazil show two headings?* Two actions name all its goods. The stored text does not say whether they add up, so
  the program uses the larger and shows both.
- *Why is Taiwan's rate missing?* WITS files Taiwan's trade under "Other Asia, nes" and publishes no tariff average there. Its trade with
  the US is still shown, from the IMF, on its country page and the "US imports" page, and its imports by code put it
  in the every-origin scenario (section 15) at the ordinary rate of its own goods (section 17).
- *Why does crude oil have no ad valorem equivalent by code?* Its rate is in cents per barrel and Comtrade counts it
  in kilograms. Turning kilograms into barrels needs the oil's density, which differs by grade; the program would be
  guessing, so the line is listed with the reason instead. Census counts it in barrels, so the AVE by subheading has
  one: about 0.09% for Mexican crude (section 17).
- *Why does a cheap shoe pay a higher rate than a dear one?* Rubber and plastic footwear pays 90 cents a pair plus a
  percentage. The 90 cents is the same on a $5 pair and a $50 pair, so as a share of the price it is 18 points on the
  first and under 2 on the second. Brazil's pairs of 6402.99.80 at $9.74 pay $2.85 each, 29.24% of the value
  (section 17).
- *Why do the ranking in dollars and in share of GDP differ?* A large trader loses more dollars, and a country that depends
  on sales to the US loses more of its income.
- *Could you import goods with the shipment page?* No. It shows the arithmetic. A broker decides the classification.
- *Is first-sale valuation a loophole?* It is a rule from a 1992 court case, and the US still accepts it. The importer
  must prove the factory sale was at arm's length and the goods were meant for the US; many cannot, because the
  middleman will not show its purchase price.
- *Can a good pass the value test and still not originate?* Yes. Most USMCA rules ask for a change of tariff
  classification and no value test at all, like butter (04.05) from imported cream: 95% regional content, and still
  not originating, because cream is in the same chapter and Annex 4-A keeps de minimis from forgiving it.
- *Why does the origin page pass a good by one method and fail it by another?* The methods count different things as
  regional. The agreement lets the producer choose, so one pass is enough.
- *If a tariff can help the importer, why not always use one?* The help needs sellers who cut their price, and the
  evidence says US buyers paid nearly all of the duty. Even where it helps, a partner can answer with its own tariff,
  and then both can be worse off.
- *Why does the worksheet ask who made and who sold the goods?* Because Commerce sets antidumping and
  countervailing rates company by company. On Canadian lumber the same code pays 17.00%, 4.71% or 6.04% depending on
  the company, and in China a rate belongs to an exporter and producer pair, so the wrong pair means the
  country-wide rate.
- *Why are drawback rules quoted?* They differ by proclamation and change, so each rule is a sentence from the stored
  document, and a test checks that the sentence is there word for word. So is each condition a proclamation sets on
  drawback, and the test also checks that it sits inside the paragraph it is quoted from.
- *Does the US imports page prove the duties moved trade?* No. It shows recorded changes. Proving the cause needs
  product detail and a comparison with goods that got no duty.
- *Was the diversion model right about 2025?* Not testably. On today's duties its order of origins has no relation
  to 2025's recorded changes, but the duties of 2025 were different ones.
- *Why was Canada's duty uncertain even after reading the lists?* Its biggest exception is a condition, not a list:
  goods entered free under USMCA. The schedule says what qualifies, not how much of the trade does. The border
  records the claims (the "S" indicator), and Census publishes them by code in its monthly import files, so the
  share is now counted per product group (section 19).
- *Is a free entry under a special program the same as a USMCA claim?* Nearly, for Canada and Mexico: 82.63% of
  Canada's imports were free under rate provision 18 or 19 and 82.24% were free with a USMCA claim. The rest is
  civil aircraft and free chapter 99 entries with no claim, so the scenario reads the claim itself.
- *Why keep the history as CSV and not in a database?* So it lives in the repository as text, a change shows in
  a normal diff, and the app needs no database program to read it. The database (DuckDB) is only scratch space
  while dbt runs.
- *Is the date on the What changed page the date a duty started?* No. It is the date the change was downloaded. The
  legal date is in the heading's text and the notice.
- *Why is there no overhang for India?* A quarter of its lines are unbound, so on those there is no limit at all;
  one average gap would mix bound and unbound lines. The page shows the averages and the unbound share.
- *Why not put the steel duty on the whole Metals group?* Because a little over half of it is on the list. Charging 50 points on all of it would overstate the price change of the rest, and charging 28 points on all of it would understate the price change of the steel; the scenario keeps the two apart (section 18).
- *What would you improve first?* The country page's USMCA share read off note 52's lists, as the diversion pages
  now read it, and more weight on recent months, since claims fell through 2026.
- *Why the share of the trade off the lists and not of the whole group?* Goods on note 52's lists owe no
  country-wide duty, claimed or not, so counting them would mistake goods that never needed a claim for goods that
  failed one (section 19).
- *Why did Fiji's flag disappear and Australia's appear?* The report used to set Comtrade's CIF codes against the
  IMF's customs value, so freight decided most flags (Fiji's $99,478,650). At FOB, price against price, Fiji is 0.08%
  off and Australia 6.73% short, a gap that freight had hidden (section 13, "Like for like").
- *Why multiply a unit value by FOB / CIF before taking an AVE?* Duty is a percentage of the customs value, so the
  duty per unit must be divided by the customs value per unit. Divided by the CIF price, an AVE is low by the
  freight share: 38.4% for Fiji, 2.9% for the world.
- *Why not one freight ratio per country?* Freight is charged by weight and volume, not by price, so Fiji's bottled
  water came in carrying 58.6% of its price in freight and its raw sugar 2.0%. One ratio of 38.4% made the sugar's
  AVE 65.11% instead of 48.01%. Census's charges by 10-digit line give each good its own (section 13, "Freight by
  code").
