import pandas as pd

from src.database import Database
from src.importers import import_watchlist_csv


def test_watchlist_upsert(tmp_path):
    db = Database(tmp_path / "test.duckdb")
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
    assert rows[0] == 1
    assert rows[1] == "updated"
