-- Latest reading per fan: the most recent row for each piece of equipment.
SELECT DISTINCT ON (r.equipment_id)
       r.time, e.mqtt_id, r.duty, r.rpm, r.current_ma,
       now() - r.time AS age
FROM readings r
JOIN equipment e ON r.equipment_id = e.equipment_id
ORDER BY r.equipment_id, r.time DESC;