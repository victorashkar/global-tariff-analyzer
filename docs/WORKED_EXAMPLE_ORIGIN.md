# Worked example: is the good made inside the agreement?

The producer and its figures are invented. The thresholds are the usual pair of each agreement; the rule of a real
good's tariff heading may set others. A test recomputes every percentage below with the program. Under USMCA the
rule of the good's code may also ask for a change of tariff classification; that is worked by hand in
[How it works, section 8](HOW_IT_WORKS.md).

## The good

A pump is sold to a US buyer for $10,000, valued as US customs would value it (without international freight). Into it go:

| Part | Origin | US dollars |
|---|---|---|
| Motor | China, so non-originating (VNM) | 4,000 |
| Housing and wiring | inside the agreement, so originating (VOM) | 3,000 |
| Labour, overhead and profit | the producer's own | 3,000 |

The producer's total cost is $9,000. Of it, $1,000 is sales promotion and royalties.

## A. Made in Korea, under KORUS

| Method | Calculation | Content | Threshold | Passes |
|---|---|---|---|---|
| build-down | (10,000 - 4,000) / 10,000 | 60.00% | 45% | yes |
| build-up | 3,000 / 10,000 | 30.00% | 35% | no |

One passing method is enough, so the pump qualifies. Build-up fails because it does not count the producer's own
$3,000 of work and profit: it needs 35% of $10,000 = $3,500 of regional materials, and the pump is $500 short. Under
build-down the motor could cost up to 55% of $10,000 = $5,500, so $1,500 more.

## B. The motor costs $5,600

| Method | Calculation | Content | Threshold | Passes |
|---|---|---|---|---|
| build-down | (10,000 - 5,600) / 10,000 | 44.00% | 45% | no |
| build-up | 3,000 / 10,000 | 30.00% | 35% | no |

Nothing else changed, but the pump no longer qualifies and would pay the ordinary rate.

## C. Made in Mexico, under USMCA

| Method | Calculation | Content | Threshold | Passes |
|---|---|---|---|---|
| transaction value | (10,000 - 4,000) / 10,000 | 60.00% | 60% | yes |
| net cost | (8,000 - 4,000) / 8,000 | 50.00% | 50% | yes |

The net cost is 9,000 - 1,000 = 8,000. Both pass, at the threshold exactly. If the buyer were the producer's own
subsidiary and customs did not accept the price as a transaction value, only net cost would be left, and it would still pass.

## Which method is right when?

| Method | Counts as regional | Good for | Weak for |
|---|---|---|---|
| build-down, transaction value | everything that is not an imported part | producers with high margins or much own work | a producer that cannot trace its parts' origin: unknown counts as imported |
| build-up | proven regional materials only | producers who buy most parts inside the area and have the papers | goods whose value is mostly own work |
| net cost | the same as build-down, but on cost without profit, promotion and royalties | related-party sales, low-margin goods | high-margin goods, which score less than by transaction value |

The same good always scores at least as high by build-down as by build-up, and at least as high by transaction value as by
net cost. Tests check both on random goods.
