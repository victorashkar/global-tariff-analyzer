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

## Which value basis is right?

| Basis | Used by | Freight and insurance | When it matters |
|---|---|---|---|
| FOB | United States, Canada, Australia | left out | far suppliers and cheap, heavy goods pay less duty than under CIF |
| CIF | European Union, India, Japan, China | counted | the same nominal rate costs more on dear freight |

A rate is comparable between two countries only after the basis is. A 5% duty on the CIF value of this sale is
0.05 x 49,500 / 46,920 = 5.27% of its FOB value.
