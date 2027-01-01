-- Down vs up sweep averages at each duty level, within the 22 Dec baseline run.
WITH labelled AS (
    SELECT r.duty,
           r.rpm,
           r.current_ma,
           r.ax_rms,
           CASE WHEN r.time < '2026-12-22 10:50:25' THEN 'start'
                WHEN r.time < '2026-12-22 12:55:26' THEN 'up'
                WHEN r.time < '2026-12-22 15:00:26' THEN 'down'
                WHEN r.time < '2026-12-22 17:05:27' THEN 'up'
                ELSE 'down'
           END AS direction
    FROM readings AS r
    JOIN equipment AS e ON r.equipment_id = e.equipment_id
    WHERE r.time BETWEEN '2026-12-22 10:25:25' AND '2026-12-22 19:10:26'
    AND e.mqtt_id = 'fan1'
)
SELECT duty,
       count(CASE WHEN direction = 'down' THEN 1 END) AS rows_down,
       count(CASE WHEN direction = 'up' THEN 1 END) AS rows_up,
       round(avg(CASE WHEN direction = 'down' THEN rpm END)) AS avg_rpm_down,
       round(avg(CASE WHEN direction = 'up' THEN rpm END)) AS avg_rpm_up,
       round(avg(CASE WHEN direction = 'down' THEN current_ma END)::numeric, 1) AS avg_current_ma_down,
       round(avg(CASE WHEN direction = 'up' THEN current_ma END)::numeric, 1) AS avg_current_ma_up,
       round(avg(CASE WHEN direction = 'down' THEN ax_rms END)::numeric, 3) AS avg_ax_rms_down,
       round(avg(CASE WHEN direction = 'up' THEN ax_rms END)::numeric, 3) AS avg_ax_rms_up
FROM labelled
GROUP BY duty
ORDER BY duty;