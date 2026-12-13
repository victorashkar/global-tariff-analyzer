# Worked example: one shipment, by hand

The shipments here are invented. The chapter 99 rates are those of the stored schedule (retrieved 1 December 2026), and
the fee limits are those of fiscal 2027. A test recomputes every amount in the tables with the program.

## A. Goods of China by sea

A buyer pays $48,000 CIF for goods of China. Inside the price are $2,400 of freight and $180 of insurance. The buyer
also gave the factory moulds worth $1,500 (an assist). The goods weigh 8,000 kg, and the ordinary rate is 2.4¢/kg + 5%.

| Step | Calculation | US dollars |
|---|---|---|
| Entered value | 48,000 + 1,500 - 2,400 - 180 | 46,920.00 |
| Ordinary duty | 0.024 x 8,000 + 5% x 46,920 = 192 + 2,346 | 2,538.00 |
| Heading 9903.05.31 | 12.5% x 46,920 | 5,865.00 |
| Merchandise processing fee | 0.3464% x 46,920 | 162.53 |
| Harbor maintenance fee | 0.125% x 46,920 | 58.65 |
| Duty and fees owed | sum of the four | 8,624.18 |
| Landed cost | 48,000 + 1,500 + 8,624.18 | 58,124.18 |

The assist is in the customs value because the buyer paid for part of making the goods. Freight and insurance come out
because the United States values goods at the export port. A CIF country would start from 49,500.

## B. The same goods from Japan

The heading for Japan is a total of 12.5%, not an addition. The ordinary duty, 2,538, is 5.4092% of the value, so the
heading tops it up by 7.0908%.

| Step | Calculation | US dollars |
|---|---|---|
| Ordinary duty | as above | 2,538.00 |
| Heading 9903.05.49 | 12.5% x 46,920 - 2,538 | 3,327.00 |
| Duty and fees owed | 2,538 + 3,327 + 162.53 + 58.65 | 6,086.18 |

## C. If the goods of China are steel articles under 9903.82.02

Heading 9903.82.02 adds 50%. Heading 9903.05.90 then keeps the goods out of the 12.5% country-wide duty.

| Step | Calculation | US dollars |
|---|---|---|
| Ordinary duty | as above | 2,538.00 |
| Heading 9903.82.02 | 50% x 46,920 | 23,460.00 |
| Heading 9903.05.31 | excepted | 0.00 |
| Duty and fees owed | 2,538 + 23,460 + 162.53 + 58.65 | 26,219.18 |

## D. The same goods of China, bought through a middleman

The seller of case A is a trading company. It paid the factory $40,000 for the goods at the export port (the first
sale). If that sale was at arm's length and the goods were already meant for the US, the first sale is the value.

| Step | Calculation | US dollars |
|---|---|---|
| Entered value | 40,000 + 1,500 assist | 41,500.00 |
| Ordinary duty | 0.024 x 8,000 + 5% x 41,500 = 192 + 2,075 | 2,267.00 |
| Heading 9903.05.31 | 12.5% x 41,500 | 5,187.50 |
| Merchandise processing fee | 0.3464% x 41,500 | 143.76 |
| Harbor maintenance fee | 0.125% x 41,500 | 51.88 |
| Duty and fees owed | sum of the four | 7,650.14 |
| Landed cost | 48,000 + 1,500 + 7,650.14 | 57,150.14 |

The buyer still pays $48,000; only the duty base falls. The trading company's margin of 46,920 - 40,000 = 6,920 pays no
duty, which saves 8,624.18 - 7,650.14 = 974.04.

## E. Drawback on the steel articles of case C

The importer exports 40% of the steel articles again. Drawback refunds 99% of the duty on that share, but the
proclamation behind heading 9903.82.02 (document 2026-06960, paragraph (13)) allows it only for manufacturing
drawback, goods used to make exports, and only on articles that meet all four of its conditions: (13)(a) the article's
HTSUS provision is listed in Annex I-B or Annex III, (13)(b) the article is not of a type of merchandise under any
antidumping or countervailing duty order, from any country, (13)(c) the article is a product of a Trade Agreement
Partner (the United Kingdom, the European Union, Japan, the Republic of Korea, Mexico, Canada, and any partner that
concludes a final Agreement on Reciprocal Trade), and (13)(d) its aluminum, steel or copper was smelted, cast, melted
or poured in such a country. Case C gives a rate, not an HTS code, so the app cannot look the orders up or read the
annexes, which the proclamation prints only as page images: the user must confirm (13)(a), (13)(b) and (13)(d). The
origin decides (13)(c), and China is not a Trade Agreement Partner, so the heading's duty does not come back however
much the user confirms.

| Duty | Calculation | Unused goods exported | Used to make exports, conditions not confirmed | Used to make exports, (13)(a), (13)(b) and (13)(d) confirmed |
|---|---|---|---|---|
| Ordinary duty | 99% x 40% x 2,538 | 1,005.05 | 1,005.05 | 1,005.05 |
| Heading 9903.82.02 | 99% x 40% x 23,460 = 9,290.16, if every condition were met | 0.00 | 0.00 | 0.00 |

Conditions (13)(c) and (13)(d) start at character 23,750 and 24,012 of the proclamation's text. Until the app stored
Federal Register documents whole it kept only the first 23,745 characters of this one, read only (13)(a) and (13)(b),
and counted 9,290.16 back in the last column.

## F. A small parcel by air

Goods of China worth $2,200 FOB at 5%, with $150 of air freight, filed electronically as an informal entry.

| Step | Calculation | US dollars |
|---|---|---|
| Entered value | the FOB price | 2,200.00 |
| Ordinary duty | 5% x 2,200 | 110.00 |
| Heading 9903.05.31 | 12.5% x 2,200 | 275.00 |
| Merchandise processing fee | flat informal fee, fiscal 2027 | 2.77 |
| Harbor maintenance fee | not ocean cargo | 0.00 |
| Duty and fees owed | sum of the four | 387.77 |

On a formal entry the processing fee would be the floor, $34.58, so the informal entry saves $31.81.

## G. Case A filed on paper, bearing the vessel's inspection fee

The goods of case A are food. The broker files the formal entry on paper, and the buyer has agreed to bear the
vessel's APHIS inspection fee for this arrival. The fees are those of fiscal 2027.

| Step | Calculation | US dollars |
|---|---|---|
| Merchandise processing fee | 0.3464% x 46,920, between the floor and the cap | 162.53 |
| Surcharge for manual entry | flat, added after the floor and cap | 4.15 |
| Harbor maintenance fee | 0.125% x 46,920 | 58.65 |
| APHIS agricultural inspection fee | one vessel arrival | 3,059.61 |
| FDA prior notice | no fee; filed at least 8 hours before arrival | 0.00 |
| Duty and fees owed | 8,624.18 + 4.15 + 3,059.61 | 11,687.94 |

The surcharge sits outside the cap: on a $1,000,000 entry the processing fee is capped at $670.86 and the paper filing
still adds $4.15. The inspection fee belongs to the vessel, not to the entry. If the buyer brings three entries on the
same vessel and the shipments file names the same `arrival` on all three rows, the fee is charged once, on the first
row, not 3 x 3,059.61 = 9,178.83. A truck from Canada with a transponder is charged $14.50 a crossing until the year
reaches the $870.60 it prepaid: its 61st crossing of the calendar year pays 870.60 - 60 x 14.50 = 0.60, and the 62nd
nothing.

## Which value basis is right?

| Basis | Used by | Freight and insurance | When it matters |
|---|---|---|---|
| FOB | United States, Canada, Australia | left out | far suppliers and cheap, heavy goods pay less duty than under CIF |
| CIF | European Union, India, Japan, China | counted | the same nominal rate costs more on dear freight |

A rate is comparable between two countries only after the basis is. A 5% duty on the CIF value of this sale is
0.05 x 49,500 / 46,920 = 5.27% of its FOB value.
