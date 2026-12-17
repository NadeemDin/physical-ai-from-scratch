import os

import psycopg
import pytest
from dotenv import load_dotenv

import ingest

SCHEMA_FILE = ingest.ENV_FILE.parent / "db" / "init" / "001_schema.sql"
TEST_DB = "fanrig_test"


def connect(dbname):
    """Open a connection to one database on the rig's Postgres server."""
    return psycopg.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=int(os.getenv("POSTGRES_PORT", "5432")),
        dbname=dbname,
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        autocommit=True,
        connect_timeout=3,
    )


@pytest.fixture(scope="session")
def test_db():
    """Connection to a fresh fanrig_test database with the real schema. Built once per run, dropped at the end."""
    # Skip, not fail: without .env or a running database, this machine is not set up for integration tests.
    if not ingest.ENV_FILE.exists():
        pytest.skip(f"{ingest.ENV_FILE} not found; integration tests need it")
    load_dotenv(ingest.ENV_FILE)

    # The built-in postgres database: a database cannot be created or dropped from inside itself.
    try:
        admin = connect("postgres")
    except psycopg.OperationalError as e:
        pytest.skip(f"database not reachable: {e}")

    # A crashed run can leave the test database behind.
    admin.execute(f"DROP DATABASE IF EXISTS {TEST_DB}")
    admin.execute(f"CREATE DATABASE {TEST_DB}")

    conn = connect(TEST_DB)
    # The real schema file, so the test schema always matches production. Also adds fan1.
    # read_bytes, not read_text: psycopg's types accept bytes, so Pylance stays quiet.
    conn.execute(SCHEMA_FILE.read_bytes())

    yield conn

    # Close the test connection first: Postgres will not drop a database in use.
    conn.close()
    admin.execute(f"DROP DATABASE {TEST_DB}")
    admin.close()


@pytest.fixture(scope="function")
def clean_db(test_db, monkeypatch):
    """Empty tables and reset ingest's globals, so each test starts clean."""
    test_db.execute("TRUNCATE readings, rejected_messages RESTART IDENTITY")
    monkeypatch.setattr(ingest, "equipment_ids", {})
    monkeypatch.setattr(ingest, "conn", test_db)
    yield test_db
