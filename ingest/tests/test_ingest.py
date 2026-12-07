from dataclasses import dataclass
from datetime import UTC, datetime

import psycopg
import pytest

import ingest


@dataclass
class FakeMsg:
    topic: str
    payload: bytes


class FakeConn:
    """Records every execute() call instead of running SQL."""

    def __init__(self, equipment_id: int | None = 1):
        self.equipment_id = equipment_id
        self.calls = []

    def execute(self, sql, params=None):
        self.calls.append((sql, params))
        return self

    def fetchone(self):
        if self.equipment_id is None:
            return None
        return (self.equipment_id,)


class FakeBrokenConn:
    """A connection whose database has gone away: every execute() raises."""

    def __init__(self):
        self.calls = []

    def execute(self, sql, params=None):
        self.calls.append((sql, params))
        raise psycopg.OperationalError("database is down")


@pytest.fixture
def fake_conn(monkeypatch):
    fake = FakeConn()
    monkeypatch.setattr(ingest, "conn", fake)
    monkeypatch.setattr(ingest, "equipment_ids", {})
    return fake


@pytest.mark.parametrize(
    ("columns", "expected"),
    [
        (["a"], "INSERT INTO t (a) VALUES (%s)"),
        (["a", "b"], "INSERT INTO t (a, b) VALUES (%s, %s)"),
        (["a", "b", "c"], "INSERT INTO t (a, b, c) VALUES (%s, %s, %s)"),
    ],
)
def test_build_insert_has_one_placeholder_per_column(columns, expected):
    sql = ingest.build_insert("t", columns)

    assert sql == expected


def test_good_message_is_stored(fake_conn):
    msg = FakeMsg("rig/fan1/features", b'{"duty": 40, "rpm": 1440}')
    ts = datetime(2026, 11, 18, tzinfo=UTC)

    ingest.handle_message(msg, ts)

    assert len(fake_conn.calls) == 2
    sql, values = fake_conn.calls[1]
    assert sql == ingest.INSERT_READING_SQL
    assert len(values) == 17
    assert values[0] == ts
    assert values[1] == 1


@pytest.mark.parametrize(
    ("payload", "expected_error"),
    [
        (b"not json", "JSONDecodeError"),
        (b"\xff", "UnicodeDecodeError"),
        (b"42", "NotAnObject"),
    ],
)
def test_bad_message_is_rejected(fake_conn, payload, expected_error):
    msg = FakeMsg("rig/fan1/features", payload)
    ts = datetime(2026, 11, 19, tzinfo=UTC)

    ingest.handle_message(msg, ts)

    assert len(fake_conn.calls) == 1
    sql, values = fake_conn.calls[0]
    assert sql == ingest.INSERT_REJECT_SQL
    assert values[3] == expected_error


def test_unknown_equipment_is_rejected(monkeypatch):
    fake = FakeConn(equipment_id=None)
    monkeypatch.setattr(ingest, "conn", fake)
    monkeypatch.setattr(ingest, "equipment_ids", {})

    msg = FakeMsg("rig/fan1/features", b'{"duty": 40, "rpm": 1440}')
    ts = datetime(2026, 11, 19, tzinfo=UTC)

    ingest.handle_message(msg, ts)

    assert len(fake.calls) == 2
    sql, values = fake.calls[1]
    assert sql == ingest.INSERT_REJECT_SQL
    assert values[3] == "UnknownEquipment"


def test_select_skipped_when_equipment_in_cache(fake_conn):

    msg = FakeMsg("rig/fan1/features", b'{"duty": 40, "rpm": 1440}')
    ts = datetime(2026, 11, 19, tzinfo=UTC)

    ingest.handle_message(msg, ts)
    ingest.handle_message(msg, ts)

    assert len(fake_conn.calls) == 3

    for sql, _values in fake_conn.calls[1:3]:
        assert sql == ingest.INSERT_READING_SQL


def test_message_dropped_when_too_soon_to_reconnect(monkeypatch):
    fake = FakeConn()
    monkeypatch.setattr(ingest, "conn", fake)
    monkeypatch.setattr(ingest, "equipment_ids", {})
    monkeypatch.setattr(ingest, "db_down_since", 100.0)
    monkeypatch.setattr(ingest, "lost_messages", 2)
    monkeypatch.setattr(ingest, "next_reconnect_at", 105.0)
    monkeypatch.setattr(ingest.time, "monotonic", lambda: 102.0)
    msg = FakeMsg("rig/fan1/features", b'{"duty": 40, "rpm": 1440}')

    ingest.on_message(None, None, msg)

    assert ingest.lost_messages == 3
    assert ingest.next_reconnect_at == 105.0
    assert ingest.db_down_since == 100.0
    assert len(fake.calls) == 0


def test_outage_starts_when_execute_fails(monkeypatch):
    fake = FakeBrokenConn()
    monkeypatch.setattr(ingest, "conn", fake)
    monkeypatch.setattr(ingest, "equipment_ids", {})
    monkeypatch.setattr(ingest, "db_down_since", None)
    monkeypatch.setattr(ingest, "lost_messages", 0)
    monkeypatch.setattr(ingest.time, "monotonic", lambda: 100.0)
    monkeypatch.setattr(ingest, "next_reconnect_at", 0.0)
    msg = FakeMsg("rig/fan1/features", b'{"duty": 40, "rpm": 1440}')

    ingest.on_message(None, None, msg)

    assert ingest.db_down_since == 100.0
    assert ingest.lost_messages == 1
    assert ingest.next_reconnect_at == 105.00
    assert len(fake.calls) == 1


def test_outage_globals_unchanged_when_database_up(fake_conn, monkeypatch):

    monkeypatch.setattr(ingest, "db_down_since", None)
    monkeypatch.setattr(ingest, "lost_messages", 0)
    monkeypatch.setattr(ingest, "next_reconnect_at", 0.0)

    msg = FakeMsg("rig/fan1/features", b'{"duty": 40, "rpm": 1440}')

    ingest.on_message(None, None, msg)

    assert len(fake_conn.calls) == 2
    sql, _values = fake_conn.calls[1]
    assert sql == ingest.INSERT_READING_SQL
    assert ingest.db_down_since is None
    assert ingest.lost_messages == 0
    assert ingest.next_reconnect_at == 0.0


def test_outage_continues_when_reconnect_fails(monkeypatch):
    fake = FakeConn()
    monkeypatch.setattr(ingest, "conn", fake)
    monkeypatch.setattr(ingest, "equipment_ids", {})
    monkeypatch.setattr(ingest, "db_down_since", 100.0)
    monkeypatch.setattr(ingest, "lost_messages", 2)
    monkeypatch.setattr(ingest, "next_reconnect_at", 105.0)
    monkeypatch.setattr(ingest.time, "monotonic", lambda: 106.0)
    msg = FakeMsg("rig/fan1/features", b'{"duty": 40, "rpm": 1440}')

    def broken_connect_db():
        raise psycopg.OperationalError("database is down")

    monkeypatch.setattr(ingest, "connect_db", broken_connect_db)

    ingest.on_message(None, None, msg)

    assert ingest.lost_messages == 3
    assert ingest.next_reconnect_at == 111.0
    assert ingest.db_down_since == 100.0
    assert len(fake.calls) == 0
    assert ingest.conn is fake


def test_message_stored_when_reconnect_works(monkeypatch):
    old_fake = FakeConn()
    new_fake = FakeConn()
    monkeypatch.setattr(ingest, "conn", old_fake)
    monkeypatch.setattr(ingest, "equipment_ids", {})
    monkeypatch.setattr(ingest, "db_down_since", 100.0)
    monkeypatch.setattr(ingest, "lost_messages", 2)
    monkeypatch.setattr(ingest, "next_reconnect_at", 105.0)
    monkeypatch.setattr(ingest.time, "monotonic", lambda: 106.0)
    msg = FakeMsg("rig/fan1/features", b'{"duty": 40, "rpm": 1440}')
    monkeypatch.setattr(ingest, "connect_db", lambda: new_fake)

    ingest.on_message(None, None, msg)

    assert ingest.lost_messages == 0
    assert ingest.db_down_since is None
    assert len(old_fake.calls) == 0
    assert len(new_fake.calls) == 2
    assert ingest.conn is new_fake
    sql, _values = new_fake.calls[1]
    assert sql == ingest.INSERT_READING_SQL


def test_message_with_missing_keys_is_stored_with_warning(fake_conn, caplog):
    msg = FakeMsg("rig/fan1/features", b'{"duty": 40}')
    ts = datetime(2026, 12, 7, tzinfo=UTC)

    ingest.handle_message(msg, ts)

    assert len(fake_conn.calls) == 2
    sql, _values = fake_conn.calls[1]
    assert sql == ingest.INSERT_READING_SQL
    assert "payload missing" in caplog.text
    assert "rpm" in caplog.text
    assert "duty" not in caplog.text
