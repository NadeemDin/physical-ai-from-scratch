def test_schema_creates_fan1(test_db):
    row = test_db.execute("SELECT equipment_id, mqtt_id FROM equipment").fetchone()

    assert row == (1, "fan1")