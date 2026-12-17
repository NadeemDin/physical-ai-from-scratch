-- Gaps longer than 1.5 s between readings, longest first. 
-- Includes time between test sessions, not only outages.
WITH gaps AS (
    SELECT time, lag(time) OVER (ORDER BY time) AS prev_time
    FROM readings
)
SELECT 
    prev_time as gap_start,
    time as gap_end,
    time - prev_time as gap_length
FROM gaps
WHERE time - prev_time > interval '1.5 seconds'
ORDER BY gap_length DESC;