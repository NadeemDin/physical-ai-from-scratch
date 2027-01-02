"""Replay script. Sends recorded fan readings to MQTT as a live simulated fan."""

import json
import logging
import os
import time
from datetime import UTC, datetime
from itertools import cycle
from pathlib import Path

import paho.mqtt.client as mqtt
import psycopg
from dotenv import load_dotenv
from paho.mqtt.enums import CallbackAPIVersion

ENV_FILE = Path(__file__).resolve().parent.parent / ".env"
log = logging.getLogger("replay")

BASELINE_FAN = "fan1"
BASELINE_START = datetime(2026, 12, 22, 10, 25, 25, tzinfo=UTC)
BASELINE_END = datetime(2026, 12, 22, 19, 10, 26, tzinfo=UTC)

SIM_FAN = "sim1"
INTERVAL_S = 1


READ_BASELINE_SQL = """
SELECT r.payload
FROM readings AS r
JOIN equipment AS e ON r.equipment_id = e.equipment_id
WHERE e.mqtt_id = %s
AND r.time BETWEEN %s AND %s
ORDER BY r.time
"""


def connect_db():
    """Open a database connection."""
    return psycopg.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=int(os.getenv("POSTGRES_PORT", "5432")),
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        connect_timeout=3,
    )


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
    """Send each row in order, one every interval seconds."""
    next_send = time.monotonic()
    for row in rows:
        wait = next_send - time.monotonic()
        time.sleep(max(0, wait))
        send(row)
        next_send += interval


def main():
    """Load settings, read the baseline rows, and replay them to MQTT as sim1 until Ctrl+C."""
    # Load the repo-root .env explicitly, so a .env elsewhere is never picked up by mistake.
    if not ENV_FILE.exists():
        raise SystemExit(
            f"Missing {ENV_FILE}. Copy .env.example to .env and fill it in."
        )
    load_dotenv(ENV_FILE)

    # After load_dotenv, so LOG_LEVEL can be set in .env.
    logging.basicConfig(
        level=os.getenv("LOG_LEVEL", "INFO"),
        format="%(asctime)s %(levelname)-7s %(message)s",
    )

    with connect_db() as conn:
        log.info("database connected")
        rows = read_baseline_rows(conn, BASELINE_FAN, BASELINE_START, BASELINE_END)
        log.info("read %s rows", len(rows))

    mqtt_host = os.getenv("MQTT_HOST", "localhost")
    mqtt_port = int(os.getenv("MQTT_PORT", "1883"))
    client = mqtt.Client(CallbackAPIVersion.VERSION2, client_id="replay")
    client.connect(mqtt_host, mqtt_port)
    client.loop_start()
    log.info("mqtt host: %s", mqtt_host)

    log.info("replaying as %s, Ctrl+C to stop", SIM_FAN)

    try:
        replay_rows(
            cycle(rows), lambda row: publish_row(client, SIM_FAN, row), INTERVAL_S
        )
    except KeyboardInterrupt:
        log.info("stopping")
    finally:
        client.disconnect()
        client.loop_stop()


if __name__ == "__main__":
    main()
