-- How many event windows share trading days, for the overlap-aware tests of tariffatlas/events.py and the moved
-- windows of the shifted placebo designs (tariffatlas/placebo.py).
--
-- event_window holds one row per event and trading day of its window: window_name ('signing' or 'pre', or one name
-- per placebo offset or draw), direction ('raise' or 'ease'), event (the event's first trading day as YYYYMMDD, or
-- its position), day (YYYYMMDD or position) and event_group (the group of windows the event moves with; 0 for every
-- event where windows are not grouped).
-- For each window name and direction:
--   events          events in the table
--   event_days      rows, that is event-days (every window counts all its days)
--   calendar_days   distinct days in at least one window (the days of the calendar-time portfolio)
--   pairs_sharing   pairs of events whose windows share at least one day
--   shared_days     sum over those pairs of the days they share (the adjusted t adds this twice, once per order)
--   events_sharing  events that share at least one day with another
--   event_groups                  distinct groups
--   shared_days_within_groups     shared days of pairs in the same group
--   shared_days_between_groups    shared days of pairs in different groups (the grouped placebo design needs 0)
-- numpy computes the same in events.overlap and events.overlap_by_group; the refresh and the tests require the two
-- to be equal.
WITH pairs AS (
    SELECT a.window_name, a.direction, a.event AS first_event, b.event AS second_event, count(*) AS shared,
           CASE WHEN a.event_group = b.event_group THEN 1 ELSE 0 END AS same_group
    FROM event_window AS a
    JOIN event_window AS b
      ON a.window_name = b.window_name AND a.direction = b.direction AND a.day = b.day AND a.event < b.event
    GROUP BY a.window_name, a.direction, a.event, b.event, a.event_group, b.event_group
),
sizes AS (
    SELECT window_name, direction, count(DISTINCT event) AS events, count(*) AS event_days,
           count(DISTINCT day) AS calendar_days, count(DISTINCT event_group) AS event_groups
    FROM event_window
    GROUP BY window_name, direction
),
sharing AS (
    SELECT window_name, direction, count(*) AS pairs_sharing, sum(shared) AS shared_days,
           sum(CASE WHEN same_group = 1 THEN shared ELSE 0 END) AS shared_within,
           sum(CASE WHEN same_group = 0 THEN shared ELSE 0 END) AS shared_between
    FROM pairs
    GROUP BY window_name, direction
),
touched AS (
    SELECT window_name, direction, count(DISTINCT event) AS events_sharing
    FROM (SELECT window_name, direction, first_event AS event FROM pairs
          UNION
          SELECT window_name, direction, second_event FROM pairs)
    GROUP BY window_name, direction
)
SELECT s.window_name, s.direction, s.events, s.event_days, s.calendar_days,
       coalesce(p.pairs_sharing, 0) AS pairs_sharing, coalesce(p.shared_days, 0) AS shared_days,
       coalesce(t.events_sharing, 0) AS events_sharing, s.event_groups,
       coalesce(p.shared_within, 0) AS shared_days_within_groups,
       coalesce(p.shared_between, 0) AS shared_days_between_groups
FROM sizes AS s
LEFT JOIN sharing AS p ON p.window_name = s.window_name AND p.direction = s.direction
LEFT JOIN touched AS t ON t.window_name = s.window_name AND t.direction = s.direction
ORDER BY s.window_name, s.direction;
