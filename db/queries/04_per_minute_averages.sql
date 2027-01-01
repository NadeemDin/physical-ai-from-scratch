-- Per-minute averages for the real fan's 22 Dec baseline sweeps:
-- a 0% start hold, then up, down, up, down (25 min per step).
SELECT time_bucket('1 minute', r.time) AS minute,
    r.duty,
    round(avg(r.rpm)) AS avg_rpm,
    round(avg(r.current_ma)::numeric, 1) AS avg_current_ma,
    round(avg(r.ax_rms)::numeric, 3) AS avg_ax_rms
FROM readings AS r
JOIN equipment AS e ON r.equipment_id = e.equipment_id
WHERE r.time BETWEEN '2026-12-22 10:25:25' AND '2026-12-22 19:10:26'
AND e.mqtt_id = 'fan1'
GROUP BY minute, r.duty
ORDER BY minute, r.duty;