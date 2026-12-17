# Worked example: where lost trade goes, by hand

The market here is invented. Imports of one product group are $100 from country A and $300 from everybody else. Nobody
pays a duty, and then A's goods get 25%. A test recomputes every number in the table.

The cost factor is k = 1.25. Use an elasticity between origins of 2 and, for the group, of 1.

**One elasticity.** A keeps 1.25^-2 = 0.64 of its sales: it loses $36.00. Nobody else is in the model.

**Two-level CES.** A's share of spending is 100 / 400 = 1/4.
1. The group's cost index is 1 / (0.25 / 1.25 + 0.75) = 1 / 0.95 = 1.0526.
2. Every origin's sales are pulled up by 1.0526^(2 - 1) = 1.0526, because A's duty makes the whole group dearer.
3. A sells 100 x 0.64 x 1.0526 = 67.37 and loses $32.63. The others sell 300 x 1.0526 = 315.79 and gain $15.79.
4. Check: with a group elasticity of 1, spending with duty stays at 400. Indeed 67.37 x 1.25 + 315.79 = 400.00.

**SMART.**
1. Trade creation is the straight line 100 x 1 x 0.25 = 25.00 lost.
2. Diversion moves 100 x 300 x (1 - 0.64) / (64 + 300) = 29.67 from A to the others.
3. A loses $54.67, and the others gain $29.67.

| Method | Change for A | Change for others | Total |
|---|---|---|---|
| One elasticity | -36.00 | 0.00 | -36.00 |
| Two-level CES | -32.63 | 15.79 | -16.84 |
| SMART | -54.67 | 29.67 | -25.00 |

SMART gives the largest loss because it adds creation and diversion, each worked out from the sales before the duty.
The CES result is the one that keeps the buyer's budget consistent (step 4). For a small duty the straight line of SMART
is a fair approximation; a test shows it passing below zero sales at a duty of 100%.

## If the others pay 10% too

Now every other origin gets 10% at the same time, so their cost factor is 1.1. Buyers move between origins only by
the gap between the two duties, and both duties make the group dearer.

**Two-level CES.**
1. The group's cost index is 1 / (0.25 / 1.25 + 0.75 / 1.1) = 1 / 0.8818 = 1.1340.
2. A sells 100 x 1.25^-2 x 1.1340 = 72.58 and loses $27.42.
3. The others sell 300 x 1.1^-2 x 1.1340 = 281.16 and lose $18.84 instead of gaining.

**SMART.**
1. Creation: A loses 100 x 0.25 = 25.00, the others 300 x 0.10 = 30.00.
2. The price ratio is (1.25 / 1.1)^-2 = 0.7744, so diversion moves 100 x 300 x (1 - 0.7744) / (77.44 + 300) = 17.93 to the others.
3. A loses 25.00 + 17.93 = 42.93; the others lose 30.00 - 17.93 = 12.07.

| Method, others at 10% | Change for A | Change for others | Total |
|---|---|---|---|
| Two-level CES | -27.42 | -18.84 | -46.26 |
| SMART | -42.93 | -12.07 | -55.00 |

The one-elasticity method has no other origins, so their duty cannot enter it. With the same duty on everybody, CES and
SMART divert nothing: each origin only loses what the dearer group costs it.

## With real data: Canada's transport equipment and the months of USMCA claims

On Canada's diversion page the country-wide duty (heading 9903.05.29, 10 points) does not reach goods entered free
under USMCA. How much of Canada's trade is entered that way depends on which months are counted, and the page now
counts the latest 12, as the country page does. Transport equipment (HS chapters 86 to 89) can be checked with a
calculator, because none of it is on note 52's lists. Passenger cars and light trucks are in it, and they pay their
own section 232 heading, not the country-wide duty: from the stored Census 10-digit file, 0.401720224 of Canada's
transport trade is off the passenger-vehicle list (`data/history/vehicles_wood_off_lists.csv`), and the country-wide
duty reaches only that part. So the claims that matter are those on that part too.

**1. The claimed share, from the stored monthly Census files**: chapters 86, 88 and 89 by 6-digit code
(`data/census/usmca_monthly/`), chapter 87 by 10-digit number (`data/census/usmca_monthly_hts10/`), leaving out
every line an entry of the car list (heading 9903.94.01) is a prefix of. A dollar counts as claimed when its program
is S or S+ and its rate provision is not dutiable:

| Months | Claimed | Imports | Share claimed |
|---|---|---|---|
| Latest 12, November 2025 to October 2026 (used) | $17,802,067,575 | $25,042,157,076 | 71.09% |
| All 19, April 2025 to October 2026 | $29,330,500,719 | $39,564,999,046 | 74.13% |
| Weighted, each month 0.5 ^ (months before October 2026 / 6) | | | 70.51% |

The monthly share was 81.4% in November 2025 and 87.2% in December 2025, then fell to 69.0% in June 2026 and 66.1%
in October 2026: the weighted window, which leans on the latest months, gives the lowest share. With the cars in,
the whole group was only 47.85% claimed over the latest 12 months ($24,657,207,134 of $51,526,791,551): Canada's
cars are nearly all claimed, but a claim does not lift their own duty, so they enter dutiable and count as not
claimed free.

**2. The extra duty.** All of Canada's transport trade is on the USMCA condition (covered share 1 before claims,
0 if every good met it), so the duty reaches the part off the vehicle list that was not claimed:
10 x (1 - 0.7109) x 0.4017 = 1.161 points with the latest 12 months, 1.039 with all months, 1.185 weighted. Until
the claims were read by 10-digit number, the page knew them by 6-digit code and group only, so it took the whole
group's 47.85% for the trade off the list as well, as if a car were as likely to be claimed free as anything else:
2.095 points.

**3. Two-level CES** (elasticities 2.53 and 1.53). Canada sells $65,234,383,980 at 0%; the other origins
$352,694,217,080 at 0.97% (the rate that keeps the world's 0.82% average). With k = 1 + extra, Canada's share
s = 65.23 / (65.23 + 352.69 x 1.0097) = 0.1548, the group's cost index P = (s k^-1.53 + 1 - s)^(-1/1.53), Canada's
change 65.23 bn x (k^-2.53 x P - 1) and the others' 352.69 bn x (P - 1):

| Months of claims | Extra points | Change for Canada | Change for others |
|---|---|---|---|
| Latest 12 months (used) | 1.161 | -$1,765,730,681 | +$626,406,245 |
| All months | 1.039 | -$1,582,962,188 | +$561,179,405 |
| Weighted | 1.185 | -$1,800,304,483 | +$638,755,239 |

The page gives the same within a few dollars (it reads the share rounded to nine decimals), shows all three windows
under the totals, and its CSV export carries each group's share and change under each. Reading the latest 12 months
instead of all 19 costs Canada $183 million more in this group; over all its groups the loss goes from $6.05 billion
to $6.49 billion, with every chapter's covered share read by 10-digit line ($6.09 and $6.53 billion while only the
13 claim chapters were; $6.07 and $6.51 billion while those split each code evenly). With the whole group's share it was -$3,137,135,624 in this group and $8.62 billion over all.
`tests/test_diversion_usmca.py` repeats every number here.
