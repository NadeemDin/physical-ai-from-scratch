"""Replay script. Sends recorded fan readings to MQTT as a live simulated fan."""

import json
import time

READ_BASELINE_SQL = """
SELECT r.payload
FROM readings AS r
JOIN equipment AS e ON r.equipment_id = e.equipment_id
WHERE e.mqtt_id = %s
AND r.time BETWEEN %s AND %s
ORDER BY r.time
"""


def read_baseline_rows(conn, mqtt_id, start_time, end_time):
    """Return one fan's payloads between two times (both included), oldest first."""
    rows = conn.execute(READ_BASELINE_SQL, (mqtt_id, start_time, end_time)).fetchall()
    return [row[0] for row in rows]


def publish_row(client, mqtt_id, payload):
    """Publish one payload as JSON to the fan's features topic."""
    topic = f"rig/{mqtt_id}/features"
    text = json.dumps(payload)
    client.publish(topic, text)


def replay_rows(rows, send, interval):
    """Send each row in order, one every interval in seconds."""
    next_send = time.monotonic()
    for row in rows:
        wait = next_send - time.monotonic()
        time.sleep(max(0, wait))
        send(row)
        next_send += interval
