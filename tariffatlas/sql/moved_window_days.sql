-- Where the windows of the real event set land when the whole set is moved by one offset of trading days, for the
-- shifted placebo design of tariffatlas/placebo.py (back to the years before the actions or on to the months after).
--
-- moved_window holds one row per moved window and day: offset_days (the offset, negative back, positive on),
-- direction ('raise' or 'ease'), event (the real event's position) and position (the trading day, counted from the
-- first day of the returns). blocked_day holds the positions no placebo window may touch (from ten days before any
-- action's announcement or signing to the day after its signing); data_end the position of the data's last day.
-- For each offset and direction:
--   event_days   rows, that is moved event-days
--   on_blocked   moved days that fall on a blocked day, so on or next to a real event window
--   past_end     moved days after the data's last day
-- numpy computes the same in placebo.moved_days; the refresh stops unless the two agree and both columns are 0.
SELECT m.offset_days, m.direction, count(*) AS event_days,
       count(b.position) AS on_blocked,
       sum(CASE WHEN m.position > e.last_position THEN 1 ELSE 0 END) AS past_end
FROM moved_window AS m
CROSS JOIN data_end AS e
LEFT JOIN blocked_day AS b ON b.position = m.position
GROUP BY m.offset_days, m.direction
ORDER BY m.offset_days, m.direction;
