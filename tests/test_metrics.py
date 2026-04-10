import pandas as pd

from src.metrics import compute_metrics_for_entry


def test_forward_metrics_and_bucket():
    bars = pd.DataFrame(
        [
            {"date": "2026-01-02", "open": 10.1, "high": 10.5, "low": 9.9, "close": 10.4, "volume": 100},
            {"date": "2026-01-03", "open": 10.4, "high": 11.2, "low": 10.2, "close": 11.0, "volume": 100},
            {"date": "2026-01-04", "open": 11.0, "high": 11.1, "low": 10.0, "close": 10.2, "volume": 100},
        ]
    )
    out = compute_metrics_for_entry(10.0, 9.5, bars)
    ten = [r for r in out if r.window_bars == 10][0]
    assert round(ten.peak_return_pct, 2) == 12.0
    assert ten.reached_1r is True
    assert ten.outcome_bucket is not None
