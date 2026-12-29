-- Add the first simulated fan, sim1, to the same system as the real fan.
INSERT INTO equipment (system_id, mqtt_id, name, model)
SELECT system_id, 'sim1', 'Simulated fan 1', 'Arctic P12 Pro'
FROM systems
WHERE name = 'rig-1';