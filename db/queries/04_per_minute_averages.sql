-- Per-minute averages for the two baseline sweeps:
-- 17 Dec down (100 → 0%) and 20 Dec up (0 → 100%).
SELECT time_bucket('1 minute', time) AS minute,
    duty,
    round(avg(rpm)) AS avg_rpm,
    round(avg(current_ma)::numeric, 1) AS avg_current_ma,
    round(avg(ax_rms)::numeric, 3) AS avg_ax_rms
FROM readings
WHERE (time BETWEEN '2026-12-17 13:23' AND '2026-12-17 16:47')
   OR (time BETWEEN '2026-12-20 06:32' AND '2026-12-20 09:47')
GROUP BY minute, duty
ORDER BY minute;