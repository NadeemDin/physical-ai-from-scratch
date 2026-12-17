-- Rows per duty level: how much data was recorded at each fan speed, and when.
SELECT duty,
    count(*) AS num_rows,
    round(count(*) / 60.0, 1) AS minutes,
    min(time) AS first_seen,
    max(time) AS last_seen
FROM readings
GROUP BY duty
ORDER BY duty;
