-- Per-minute averages for the 22 Dec baseline sweeps:
-- a 0% start hold, then up, down, up, down (25 min per step).
SELECT time_bucket('1 minute', time) AS minute,
    duty,
    round(avg(rpm)) AS avg_rpm,
    round(avg(current_ma)::numeric, 1) AS avg_current_ma,
    round(avg(ax_rms)::numeric, 3) AS avg_ax_rms
FROM readings
WHERE (time BETWEEN '2026-12-22 10:25:25' AND '2026-12-22 19:10:26')
GROUP BY minute, duty
ORDER BY minute;