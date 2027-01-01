-- Rows per duty level on the real fan: how much data was recorded at each fan speed, and when.
SELECT r.duty,
    count(*) AS num_rows,
    round(count(*) / 60.0, 1) AS minutes,
    min(r.time) AS first_seen,
    max(r.time) AS last_seen
FROM readings AS r
JOIN equipment AS e ON r.equipment_id = e.equipment_id
WHERE e.mqtt_id = 'fan1'
GROUP BY r.duty
ORDER BY r.duty;