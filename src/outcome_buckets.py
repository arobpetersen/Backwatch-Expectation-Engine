from __future__ import annotations


def classify_outcome_bucket(metrics_10d: dict) -> str:
    """Classify a 10-bar trade using explicit descriptive rules from the trust layer."""
    peak = metrics_10d.get("peak_return_pct")
    stop_hit = metrics_10d.get("stop_hit")
    days_to_peak = metrics_10d.get("days_to_peak")
    giveback = metrics_10d.get("giveback_from_peak_pct")
    days_above = metrics_10d.get("days_above_trigger")

    if peak is None:
        return "quick_fail"

    if stop_hit and (peak <= 0.5):
        return "immediate_failure"

    if stop_hit and peak <= 2.0:
        return "quick_fail"

    if peak >= 4.0 and days_to_peak is not None and days_to_peak <= 3:
        if giveback is not None and giveback >= 40:
            return "two_to_three_day_burst"
        return "quick_scalp"

    if peak >= 5.0 and days_to_peak is not None and days_to_peak > 3 and (days_above or 0) >= 4:
        return "sustained_multi_day"

    if peak >= 2.0 and days_to_peak is not None and days_to_peak > 3:
        return "grinder"

    if peak > 0 and giveback is not None and giveback >= 50:
        return "stalled_winner"

    return "quick_scalp"
