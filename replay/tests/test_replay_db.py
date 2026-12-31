from datetime import UTC, datetime

import pytest
from psycopg.types.json import Jsonb

import replay

pytestmark = pytest.mark.integration


def test_reads_only_the_chosen_fan_in_time_order(clean_db):
    rows = [
        (datetime(2026, 12, 31, 10, 0, 5, tzinfo=UTC), 1, Jsonb({"row": "A"})),
        (datetime(2026, 12, 31, 10, 0, 2, tzinfo=UTC), 1, Jsonb({"row": "D"})),
        (datetime(2026, 12, 31, 10, 0, 5, tzinfo=UTC), 2, Jsonb({"row": "B"})),
        (datetime(2026, 12, 31, 10, 0, 11, tzinfo=UTC), 1, Jsonb({"row": "C"})),
    ]

    for row in rows:
        clean_db.execute(
            "INSERT INTO readings (time, equipment_id, payload) VALUES (%s, %s, %s)",
            row,
        )

    result = replay.read_baseline_rows(
        clean_db,
        "fan1",
        datetime(2026, 12, 31, 10, 0, 0, tzinfo=UTC),
        datetime(2026, 12, 31, 10, 0, 10, tzinfo=UTC),
    )

    assert result == [{"row": "D"}, {"row": "A"}]
