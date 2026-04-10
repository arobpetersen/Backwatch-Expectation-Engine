from pathlib import Path
from uuid import uuid4

import pandas as pd

from src.database import Database
from src.importers import import_watchlist_csv


def test_watchlist_upsert():
    db_path = Path.cwd() / "data" / f"test_{uuid4().hex}.duckdb"
    try:
        db = Database(db_path)
        db.init_db()
        df = pd.DataFrame(
            [
                {
                    "date": "2026-01-01",
                    "ticker": "AAPL",
                    "setup_type": "gap_and_go",
                    "catalyst_type": "news",
                    "theme": "consumer",
                    "trigger_price": 100,
                    "stop_price": 95,
                    "notes": "first",
                }
            ]
        )
        import_watchlist_csv(db, df)
        df.loc[0, "notes"] = "updated"
        import_watchlist_csv(db, df)
        with db.connect() as conn:
            rows = conn.execute("SELECT COUNT(*), MAX(notes) FROM watchlist_entries").fetchone()
    finally:
        db_path.unlink(missing_ok=True)
    assert rows[0] == 1
    assert rows[1] == "updated"
