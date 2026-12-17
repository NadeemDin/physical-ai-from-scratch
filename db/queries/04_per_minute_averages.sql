-- Per-minute averages for the 7 Dec duty sweep.
SELECT time_bucket('1 minute', time) AS minute,
    duty,
    round(avg(rpm)) AS avg_rpm,
    round(avg(current_ma)::numeric, 1) AS avg_current_ma,
    round(avg(ax_rms)::numeric, 3) AS avg_acc_rms
FROM readings
WHERE (time BETWEEN '2026-12-07 17:57' AND '2026-12-07 22:02')
   OR (time BETWEEN '2026-12-17 07:54' AND '2026-12-17 09:05')
GROUP BY minute, duty
ORDER BY minute;