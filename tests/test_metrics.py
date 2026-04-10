from pathlib import Path
from uuid import uuid4

import pandas as pd

from src.database import Database
from src.importers import import_ohlcv_csv, import_watchlist_csv
from src.metrics import build_state_snapshots_for_entry, compute_metrics_for_entry, recompute_all_outcomes


def test_forward_metrics_hardened_core_logic():
    bars = pd.DataFrame(
        [
            {"date": "2026-01-02", "open": 10.0, "high": 10.4, "low": 9.9, "close": 10.2, "volume": 100},
            {"date": "2026-01-03", "open": 10.2, "high": 10.8, "low": 10.1, "close": 10.6, "volume": 100},
            {"date": "2026-01-04", "open": 10.6, "high": 10.7, "low": 10.0, "close": 10.1, "volume": 100},
            {"date": "2026-01-05", "open": 10.1, "high": 10.3, "low": 9.4, "close": 9.6, "volume": 100},
        ]
    )

    out = compute_metrics_for_entry(10.0, 9.5, bars)
    metrics_by_window = {record.window_bars: record for record in out}
    ten = metrics_by_window[10]
    two = metrics_by_window[2]
    three = metrics_by_window[3]

    assert round(ten.peak_return_pct, 2) == 8.0
    assert ten.days_to_peak == 2
    assert ten.days_above_trigger == 3
    assert ten.stop_hit is True
    assert two.stop_hit is False
    assert three.stop_hit is False
    assert ten.persistence_until_first_red_close_after_peak == 3
    assert ten.persistence_until_first_close_below_prior_low == 4
    assert round(ten.giveback_from_peak_pct, 2) == 150.0
    assert ten.reached_1r is True
    assert ten.reached_2r is False
    assert ten.gave_back_below_half_r_after_1r is True
    assert ten.outcome_bucket is not None


def test_days_to_peak_uses_first_occurrence_on_tied_highs():
    bars = pd.DataFrame(
        [
            {"date": "2026-01-02", "open": 10.0, "high": 10.3, "low": 9.9, "close": 10.1, "volume": 100},
            {"date": "2026-01-03", "open": 10.1, "high": 10.8, "low": 10.0, "close": 10.5, "volume": 100},
            {"date": "2026-01-04", "open": 10.5, "high": 10.8, "low": 10.2, "close": 10.4, "volume": 100},
        ]
    )

    out = compute_metrics_for_entry(10.0, 9.5, bars)
    ten = next(record for record in out if record.window_bars == 10)

    assert ten.days_to_peak == 2


def test_state_snapshot_generation_tracks_path_features():
    bars = pd.DataFrame(
        [
            {"date": "2026-01-02", "open": 10.1, "high": 10.5, "low": 9.9, "close": 10.4, "volume": 100},
            {"date": "2026-01-03", "open": 10.4, "high": 11.0, "low": 10.4, "close": 10.9, "volume": 100},
            {"date": "2026-01-04", "open": 10.8, "high": 10.9, "low": 10.2, "close": 10.3, "volume": 100},
        ]
    )

    snapshots = build_state_snapshots_for_entry(99, 10.0, 9.5, bars)

    assert len(snapshots) == 3
    assert round(snapshots[0].peak_return_to_date_pct, 2) == 5.0
    assert round(snapshots[0].drawdown_from_peak_pct, 2) == 20.0
    assert snapshots[0].days_above_trigger_to_date == 1
    assert snapshots[0].reached_1r_to_date is True
    assert snapshots[0].reached_2r_to_date is False

    assert round(snapshots[1].peak_return_to_date_pct, 2) == 10.0
    assert round(snapshots[1].drawdown_from_peak_pct, 2) == 10.0
    assert snapshots[1].reached_2r_to_date is True

    assert snapshots[2].close_below_prior_low is True
    assert snapshots[2].red_close is True
    assert snapshots[2].first_red_close_after_peak is True
    assert round(snapshots[2].drawdown_from_peak_pct, 2) == 70.0


def test_recompute_populates_snapshot_table():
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
                {"ticker": "AAPL", "date": "2026-01-04", "open": 10.7, "high": 10.9, "low": 10.1, "close": 10.3, "volume": 100},
            ]
        )

        import_watchlist_csv(db, watchlist)
        import_ohlcv_csv(db, ohlcv)
        recompute_all_outcomes(db)

        with db.connect() as conn:
            snapshot_rows = conn.execute("SELECT COUNT(*) FROM entry_state_snapshots").fetchone()[0]
            metric_rows = conn.execute("SELECT COUNT(*) FROM outcome_metrics").fetchone()[0]
    finally:
        db_path.unlink(missing_ok=True)

    assert snapshot_rows == 3
    assert metric_rows == 5
