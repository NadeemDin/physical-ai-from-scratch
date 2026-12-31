"""Replay script. Sends recorded fan readings to MQTT as a live simulated fan."""

READ_BASELINE_SQL = """
SELECT r.payload
FROM readings AS r
JOIN equipment AS e ON r.equipment_id = e.equipment_id
WHERE e.mqtt_id = %s
AND r.time BETWEEN %s AND %s
ORDER BY r.time
"""


def read_baseline_rows(conn, mqtt_id, start_time, end_time):
    rows = conn.execute(READ_BASELINE_SQL, (mqtt_id, start_time, end_time)).fetchall()
    return [row[0] for row in rows]
