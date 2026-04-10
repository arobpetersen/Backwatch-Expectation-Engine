from pathlib import Path
from uuid import uuid4

import pandas as pd

from src.database import Database
from src.importers import import_ohlcv_csv, import_truth_set_csv, import_watchlist_csv
from src.semantic_definitions import classify_sample_quality
from src.validation import compare_optional_values, compare_truth_set_cases, partial_data_status
from src.validators import validate_truth_set_df


def test_truth_set_partial_rows_are_allowed():
    df = pd.DataFrame(
        [
            {
                "case_id": "case_1",
                "ticker": "AAPL",
                "trade_date": "2026-01-01",
                "expected_peak_day": 2,
            }
        ]
    )

    result = validate_truth_set_df(df)

    assert result.ok is True
    assert result.dataframe is not None
    assert "expected_outcome_bucket" in result.dataframe.columns
    assert pd.isna(result.dataframe.iloc[0]["expected_outcome_bucket"])


def test_compare_optional_values_supports_not_checked():
    assert compare_optional_values(None, True) == "not_checked"
    assert compare_optional_values(2, None) == "fail"
    assert compare_optional_values("quick_scalp", "quick_scalp") == "pass"


def test_sample_quality_thresholds():
    assert classify_sample_quality(0) == "very_thin_sample"
    assert classify_sample_quality(9) == "very_thin_sample"
    assert classify_sample_quality(10) == "limited_sample"
    assert classify_sample_quality(24) == "limited_sample"
    assert classify_sample_quality(25) == "usable_sample"


def test_truth_set_comparison_utility(tmp_path=None):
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
        truth_set = pd.DataFrame(
            [
                {
                    "case_id": "aapl_known_case",
                    "ticker": "AAPL",
                    "trade_date": "2026-01-01",
                    "expected_peak_day": 2,
                    "expected_stop_hit_within_3d": False,
                    "expected_reached_1r": True,
                    "expected_reached_2r": False,
                    "expected_outcome_bucket": "two_to_three_day_burst",
                },
                {
                    "case_id": "missing_case",
                    "ticker": "MSFT",
                    "trade_date": "2026-01-01",
                    "expected_peak_day": 1,
                },
            ]
        )

        import_watchlist_csv(db, watchlist)
        import_ohlcv_csv(db, ohlcv)
        from src.metrics import recompute_all_outcomes

        recompute_all_outcomes(db)
        import_truth_set_csv(db, truth_set)

        comparison = compare_truth_set_cases(db)

        first = comparison.loc[comparison["case_id"] == "aapl_known_case"].iloc[0]
        second = comparison.loc[comparison["case_id"] == "missing_case"].iloc[0]

        assert first["validation_status"] == "pass"
        assert int(first["compared_fields"]) == 5
        assert second["validation_status"] == "missing_entry"
    finally:
        db_path.unlink(missing_ok=True)


def test_partial_data_status_utility():
    partial_df = pd.DataFrame([{"bar_number": 1}, {"bar_number": 2}, {"bar_number": 3}])
    complete_df = pd.DataFrame([{"bar_number": index} for index in range(1, 11)])

    assert partial_data_status(pd.DataFrame()) == "no_forward_data"
    assert partial_data_status(partial_df) == "partial_future_data"
    assert partial_data_status(complete_df) == "complete_10_bar_window"
