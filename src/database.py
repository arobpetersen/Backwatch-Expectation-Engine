from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path

import duckdb

from src.config import CATALYST_TYPES, DB_PATH, OUTCOME_BUCKETS, REGIME_LABELS, SETUP_TYPES
from src.schema import SCHEMA_SQL


class Database:
    def __init__(self, db_path: Path | str = DB_PATH):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

    @contextmanager
    def connect(self):
        conn = duckdb.connect(str(self.db_path))
        try:
            yield conn
        finally:
            conn.close()

    def init_db(self) -> None:
        with self.connect() as conn:
            conn.execute(SCHEMA_SQL)
            self._seed_lookups(conn)

    def _seed_lookups(self, conn: duckdb.DuckDBPyConnection) -> None:
        for value in SETUP_TYPES:
            conn.execute(
                "INSERT OR IGNORE INTO app_lookup_values (lookup_type, lookup_value) VALUES ('setup_type', ?)",
                [value],
            )
        for value in CATALYST_TYPES:
            conn.execute(
                "INSERT OR IGNORE INTO app_lookup_values (lookup_type, lookup_value) VALUES ('catalyst_type', ?)",
                [value],
            )
        for value in REGIME_LABELS:
            conn.execute(
                "INSERT OR IGNORE INTO app_lookup_values (lookup_type, lookup_value) VALUES ('regime_label', ?)",
                [value],
            )
        for value in OUTCOME_BUCKETS:
            conn.execute(
                "INSERT OR IGNORE INTO app_lookup_values (lookup_type, lookup_value) VALUES ('outcome_bucket', ?)",
                [value],
            )


def get_db() -> Database:
    db = Database()
    db.init_db()
    return db
