-- Pre-event volatility of each industry, for the third placebo design (tariffatlas/placebo.py).
--
-- daily_return holds one row per industry and trading day: position (0, 1, 2, ... in date order, no gaps),
-- industry and ret (the day's return in percent, NULL when the library has none).
-- For a window that starts on the day at `position`, the volatility is the sample standard deviation of the
-- industry's returns over the 60 trading days ending 11 days before it: positions - 70 to - 11, the same gap of
-- ten days as the event study's estimation period, so the measure never touches the event window.
-- Rows without 60 returns in that span are left out.
--
--     sd = sqrt( (sum of x^2 - (sum of x)^2 / n) / (n - 1) ),  x = return minus the industry's mean over all rows
--
-- Centring on the industry's mean first changes nothing in exact arithmetic (a spread does not depend on where
-- zero is) and keeps the sums small, so the result matches numpy's two-pass figure within 1e-9.
WITH centred AS (
    SELECT industry, position, ret - avg(ret) OVER (PARTITION BY industry) AS x
    FROM daily_return
),
framed AS (
    SELECT industry, position,
           count(x) OVER past AS n,
           sum(x) OVER past AS sx,
           sum(x * x) OVER past AS sxx
    FROM centred
    WINDOW past AS (PARTITION BY industry ORDER BY position ROWS BETWEEN 70 PRECEDING AND 11 PRECEDING)
)
SELECT industry, position, sqrt(max(sxx - sx * sx / n, 0) / (n - 1)) AS sd
FROM framed
WHERE n = 60
ORDER BY industry, position;
