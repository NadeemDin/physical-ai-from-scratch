from dataclasses import dataclass
from datetime import UTC, datetime

import pytest

import ingest

pytestmark = pytest.mark.integration


@dataclass
class FakeMsg:
    topic: str
    payload: bytes


def test_schema_creates_fan1(test_db):
    row = test_db.execute(
        "SELECT equipment_id, mqtt_id FROM equipment WHERE mqtt_id = 'fan1'"
    ).fetchone()

    assert row == (1, "fan1")


def test_good_message_is_stored(clean_db):
    msg = FakeMsg("rig/fan1/features", b'{"duty": 40}')
    ts = datetime(2026, 12, 16, tzinfo=UTC)

    ingest.handle_message(msg, ts)

    row = clean_db.execute(
        "SELECT time, equipment_id, duty, payload FROM readings"
    ).fetchone()
    assert row == (ts, 1, 40, {"duty": 40})


def test_value_too_big_is_rejected(clean_db):
    msg = FakeMsg("rig/fan1/features", b'{"duty": 99999}')
    ts = datetime(2026, 12, 16, tzinfo=UTC)

    ingest.handle_message(msg, ts)

    row = clean_db.execute("SELECT COUNT (*) FROM readings").fetchone()
    reject_row = clean_db.execute(
        "SELECT topic, raw_bytes, error_type FROM rejected_messages"
    ).fetchone()
    assert row == (0,)
    assert reject_row == (
        "rig/fan1/features",
        b'{"duty": 99999}',
        "NumericValueOutOfRange",
    )


def test_unknown_equipment_is_rejected(clean_db):
    msg = FakeMsg("rig/fan2/features", b'{"duty": 40}')
    ts = datetime(2026, 12, 17, tzinfo=UTC)

    ingest.handle_message(msg, ts)

    row = clean_db.execute("SELECT COUNT (*) FROM readings").fetchone()
    reject_row = clean_db.execute(
        "SELECT topic, raw_bytes, error_type FROM rejected_messages"
    ).fetchone()
    assert row == (0,)
    assert reject_row == (
        "rig/fan2/features",
        b'{"duty": 40}',
        "UnknownEquipment",
    )
    assert "fan2" not in ingest.equipment_ids


def test_invalid_bytes_are_rejected(clean_db):
    msg = FakeMsg("rig/fan1/features", b"\xff")
    ts = datetime(2026, 12, 17, tzinfo=UTC)

    ingest.handle_message(msg, ts)

    row = clean_db.execute("SELECT COUNT (*) FROM readings").fetchone()
    reject_row = clean_db.execute(
        "SELECT topic, raw, raw_bytes, error_type FROM rejected_messages"
    ).fetchone()
    assert row == (0,)
    assert reject_row == (
        "rig/fan1/features",
        r"\xff",
        b"\xff",
        "UnicodeDecodeError",
    )
