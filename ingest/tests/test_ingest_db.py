from dataclasses import dataclass
from datetime import UTC, datetime

import ingest

@dataclass
class FakeMsg:
    topic: str
    payload: bytes


def test_schema_creates_fan1(test_db):
    row = test_db.execute("SELECT equipment_id, mqtt_id FROM equipment").fetchone()

    assert row == (1, "fan1")
    

def test_good_message_is_stored(clean_db):
    msg = FakeMsg("rig/fan1/features", b'{"duty": 40}')
    ts = datetime(2026, 12, 16, tzinfo=UTC)
    
    ingest.handle_message(msg, ts)
    
    row = clean_db.execute("SELECT time, equipment_id, duty, payload FROM readings").fetchone()
    assert row == (ts, 1, 40, {"duty": 40})