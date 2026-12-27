-- Gaps longer than 1.5s (normal spacing is 1.0–1.2s) between readings, per fan, longest first.
-- A gap shows data is missing, not why (Wi-Fi drop, outage, or the rig switched off).
WITH gaps AS (
    SELECT equipment_id, time,
        lag(time) OVER (PARTITION BY equipment_id ORDER BY time) AS prev_time
    FROM readings
)
SELECT
    equipment_id,
    prev_time AS gap_start,
    time AS gap_end,
    time - prev_time AS gap_length
FROM gaps
WHERE time - prev_time > interval '1.5 seconds'
ORDER BY gap_length DESC;