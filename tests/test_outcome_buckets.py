from src.outcome_buckets import classify_outcome_bucket


def test_outcome_bucket_immediate_failure():
    b = classify_outcome_bucket(
        {"peak_return_pct": 0.2, "stop_hit": True, "days_to_peak": 1, "giveback_from_peak_pct": 100, "days_above_trigger": 0}
    )
    assert b == "immediate_failure"
