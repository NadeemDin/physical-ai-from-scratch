"""Apply the database migrations that have not run yet, in number order."""

import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv

ENV_FILE = Path(__file__).resolve().parent.parent / ".env"

MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"

CREATE_LOG_TABLE = """
CREATE TABLE IF NOT EXISTS schema_migrations (
    file_name  TEXT PRIMARY KEY,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
)
"""


def create_log_table(conn):
    conn.execute(CREATE_LOG_TABLE)


def get_applied_files(conn):
    rows = conn.execute("SELECT file_name FROM schema_migrations").fetchall()
    return {row[0] for row in rows}


def get_missing_files(applied):
    files = sorted(MIGRATIONS_DIR.glob("*.sql"))
    return [path for path in files if path.name not in applied]


def run_migration(conn, path):
    with conn.transaction():
        conn.execute(path.read_bytes())
        conn.execute(
            "INSERT INTO schema_migrations (file_name) VALUES (%s)", (path.name,)
        )


def migrate(conn):
    create_log_table(conn)
    applied = get_applied_files(conn)
    missing = get_missing_files(applied)
    for path in missing:
        run_migration(conn, path)
        print(f"applied {path.name}")


def main():
    load_dotenv(ENV_FILE)
    with psycopg.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=int(os.getenv("POSTGRES_PORT", "5432")),
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        autocommit=True,
    ) as conn:
        migrate(conn)


if __name__ == "__main__":
    main()
