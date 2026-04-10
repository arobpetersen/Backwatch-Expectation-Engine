from pathlib import Path
from uuid import uuid4

import pandas as pd

from src.database import Database
from src.expectations import expectation_snapshot, get_state_audit_entry
from src.importers import import_ohlcv_csv, import_watchlist_csv
from src.metrics import recompute_all_outcomes


def test_expectation_snapshot_uses_state_snapshots():
    db_path = Path.cwd() / "data" / f"test_{uuid4().hex}.duckdb"
    try:
        db = Database(db_path)
        db.init_db()

        watchlist = pd.DataFrame(
            [
                {
                    "date": "2026-01-01",
                    "ticker": "AAPL",
                    "setup_type": "gap_and_go",
                    "catalyst_type": "news",
                    "theme": "consumer",
                    "trigger_price": 10.0,
                    "stop_price": 9.5,
                    "regime_label": "mixed",
                }
            ]
        )
        ohlcv = pd.DataFrame(
                [
                    {"ticker": "AAPL", "date": "2026-01-02", "open": 10.1, "high": 10.5, "low": 9.9, "close": 10.4, "volume": 100},
                    {"ticker": "AAPL", "date": "2026-01-03", "open": 10.4, "high": 10.8, "low": 10.2, "close": 10.7, "volume": 100},
                    {"ticker": "AAPL", "date": "2026-01-04", "open": 10.6, "high": 10.7, "low": 10.1, "close": 10.2, "volume": 100},
                ]
            )

        import_watchlist_csv(db, watchlist)
        import_ohlcv_csv(db, ohlcv)
        recompute_all_outcomes(db)

        snap = expectation_snapshot(
            db,
            setup_type="gap_and_go",
            regime_label="mixed",
            open_profit_bucket="zero_to_1r",
            bar_number_bucket="day_1",
        )

        assert int(snap.iloc[0]["observations"]) == 1
        assert round(float(snap.iloc[0]["median_next_bar_upside_pct"]), 2) == 7.0
        assert round(float(snap.iloc[0]["median_next_2_bar_upside_pct"]), 2) == 7.0
        assert round(float(snap.iloc[0]["median_drawdown_from_state_pct"]), 2) == 0.0
        assert round(float(snap.iloc[0]["pct_making_higher_high_after_state"]), 2) == 1.0
        assert round(float(snap.iloc[0]["pct_peaking_within_next_1_bar"]), 2) == 1.0
        assert snap.iloc[0]["sample_quality"] == "very_thin_sample"
        assert snap.iloc[0]["partial_future_data_label"] == "partial_future_data_present"
    finally:
        db_path.unlink(missing_ok=True)


def test_state_audit_includes_bucket_classification():
    db_path = Path.cwd() / "data" / f"test_{uuid4().hex}.duckdb"
    try:
        db = Database(db_path)
        db.init_db()

        watchlist = pd.DataFrame(
            [
                {
                    "date": "2026-01-01",
                    "ticker": "AAPL",
                    "setup_type": "gap_and_go",
                    "catalyst_type": "news",
                    "theme": "consumer",
                    "trigger_price": 10.0,
                    "stop_price": 9.5,
                    "regime_label": "mixed",
                }
            ]
        )
        ohlcv = pd.DataFrame(
            [
                {"ticker": "AAPL", "date": "2026-01-02", "open": 10.1, "high": 10.5, "low": 9.9, "close": 10.4, "volume": 100},
                {"ticker": "AAPL", "date": "2026-01-03", "open": 10.4, "high": 10.8, "low": 10.2, "close": 10.7, "volume": 100},
            ]
        )

        import_watchlist_csv(db, watchlist)
        import_ohlcv_csv(db, ohlcv)
        recompute_all_outcomes(db)

        with db.connect() as conn:
            entry_id = int(conn.execute("SELECT entry_id FROM watchlist_entries").fetchone()[0])

        entry_df, snapshots_df = get_state_audit_entry(db, entry_id)

        assert not entry_df.empty
        assert list(snapshots_df["bar_number_bucket"]) == ["day_1", "day_2"]
        assert list(snapshots_df["open_profit_bucket"]) == ["zero_to_1r", "zero_to_1r"]
    finally:
        db_path.unlink(missing_ok=True)


def test_higher_high_and_drawdown_from_state_semantics():
    db_path = Path.cwd() / "data" / f"test_{uuid4().hex}.duckdb"
    try:
        db = Database(db_path)
        db.init_db()

        watchlist = pd.DataFrame(
            [
                {
                    "date": "2026-01-01",
                    "ticker": "NVDA",
                    "setup_type": "gap_and_go",
                    "catalyst_type": "news",
                    "theme": "ai",
                    "trigger_price": 10.0,
                    "stop_price": 9.5,
                    "regime_label": "mixed",
                }
            ]
        )
        ohlcv = pd.DataFrame(
            [
                {"ticker": "NVDA", "date": "2026-01-02", "open": 10.1, "high": 10.3, "low": 10.0, "close": 10.2, "volume": 100},
                {"ticker": "NVDA", "date": "2026-01-03", "open": 10.2, "high": 10.6, "low": 9.8, "close": 10.1, "volume": 100},
                {"ticker": "NVDA", "date": "2026-01-04", "open": 10.1, "high": 10.2, "low": 9.9, "close": 10.0, "volume": 100},
            ]
        )

        import_watchlist_csv(db, watchlist)
        import_ohlcv_csv(db, ohlcv)
        recompute_all_outcomes(db)

        snap = expectation_snapshot(
            db,
            setup_type="gap_and_go",
            regime_label="mixed",
            open_profit_bucket="zero_to_1r",
            bar_number_bucket="day_1",
        )

        assert round(float(snap.iloc[0]["median_drawdown_from_state_pct"]), 2) == 3.0
        assert round(float(snap.iloc[0]["pct_making_higher_high_after_state"]), 2) == 1.0
    finally:
        db_path.unlink(missing_ok=True)
