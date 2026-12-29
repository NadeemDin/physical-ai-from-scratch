import migrate
import pytest

pytestmark = pytest.mark.integration


def test_sim1_is_added(test_db):
    row = test_db.execute(
        "SELECT system_id, name FROM equipment where mqtt_id = 'sim1'"
    ).fetchone()

    assert row == (1, "Simulated fan 1")


def test_second_migrate_changes_nothing(test_db):
    before = test_db.execute(
        "SELECT file_name, applied_at FROM schema_migrations ORDER BY file_name"
    ).fetchall()
    migrate.migrate(test_db)
    after = test_db.execute(
        "SELECT file_name, applied_at FROM schema_migrations ORDER BY file_name"
    ).fetchall()

    assert before == after
