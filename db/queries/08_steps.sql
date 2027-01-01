-- Each step of the sweep run: when it started, ended and how long it lasted.
WITH marked AS (
    SELECT r.time,
           r.duty,
           CASE WHEN r.duty IS DISTINCT FROM lag(r.duty) OVER (ORDER BY r.time)
                THEN 1 ELSE 0 END AS is_change
    FROM readings AS r
    JOIN equipment AS e ON r.equipment_id = e.equipment_id
    WHERE r.time >= '2026-12-22 10:25:25'
    AND e.mqtt_id = 'fan1'
),
numbered AS (
    SELECT time,
           duty,
           sum(is_change) OVER (ORDER BY time) AS step
    FROM marked
)
SELECT step,
       duty,
       min(time) AS started,
       max(time) AS ended,
       max(time) - min(time) AS lasted
FROM numbered
GROUP BY step, duty
ORDER BY step;