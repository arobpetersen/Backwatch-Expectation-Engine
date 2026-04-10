import pandas as pd

from src.validators import validate_ohlcv_df, validate_watchlist_df


def test_watchlist_validation_rejects_bad_setup():
    df = pd.DataFrame(
        [{"date": "2026-01-01", "ticker": "AAPL", "setup_type": "bad", "catalyst_type": "news", "theme": "x", "trigger_price": 10, "stop_price": 9}]
    )
    result = validate_watchlist_df(df)
    assert not result.ok
    assert any("Unknown setup_type" in e for e in result.errors)


def test_ohlcv_validation_basic_ok():
    df = pd.DataFrame(
        [{"ticker": "AAPL", "date": "2026-01-02", "open": 10, "high": 11, "low": 9.5, "close": 10.5, "volume": 1000}]
    )
    result = validate_ohlcv_df(df)
    assert result.ok
