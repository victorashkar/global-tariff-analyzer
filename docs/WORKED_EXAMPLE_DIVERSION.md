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
