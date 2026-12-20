-- Compare the down sweep (17 Dec) and the up sweep (20 Dec) at each duty level.
SELECT duty,
        count(CASE WHEN time < '2026-12-18' THEN 1 END) AS rows_down,
        count(CASE WHEN time >= '2026-12-18' THEN 1 END) AS rows_up,
        round(avg(CASE WHEN time < '2026-12-18' THEN rpm END)) AS avg_rpm_down,
        round(avg(CASE WHEN time >= '2026-12-18' THEN rpm END)) AS avg_rpm_up,
        round(avg(CASE WHEN time < '2026-12-18' THEN current_ma END)::numeric, 1) AS avg_current_ma_down,
        round(avg(CASE WHEN time >= '2026-12-18' THEN current_ma END)::numeric, 1) AS avg_current_ma_up,
        round(avg(CASE WHEN time < '2026-12-18' THEN ax_rms END)::numeric, 3) AS avg_ax_rms_down,
        round(avg(CASE WHEN time >= '2026-12-18' THEN ax_rms END)::numeric, 3) AS avg_ax_rms_up
FROM readings
WHERE (time BETWEEN '2026-12-17 13:23' AND '2026-12-17 16:47')
   OR (time BETWEEN '2026-12-20 06:32' AND '2026-12-20 09:47')
GROUP BY duty
ORDER BY duty;