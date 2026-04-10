from __future__ import annotations

VERY_THIN_SAMPLE_MAX = 9
LIMITED_SAMPLE_MAX = 24

SEMANTIC_DEFINITIONS = {
    "stop_hit": (
        "A stop hit is recorded as soon as a forward daily bar trades at or below the stop price. "
        "The engine uses intrabar low <= stop_price. With daily bars, same-bar order of events is unknown, "
        "so stop-hit is treated conservatively once that low is printed."
    ),
    "days_to_peak": (
        "Days to peak is the earliest forward bar number whose intrabar high matches the highest high reached "
        "within the 10-bar evaluation window. Tied highs use the earliest tied bar."
    ),
    "higher_high_after_state": (
        "Higher-high-after-state is true when any future intrabar high exceeds the peak intrabar high already "
        "achieved by the current state. It is based on future high_return_pct improving beyond peak_return_to_date_pct."
    ),
    "drawdown_from_state": (
        "Drawdown-from-state is the worst future intrabar adverse move from the current state's open return. "
        "It is measured as max(0, current open return minus the lowest future low return)."
    ),
    "giveback": (
        "Giveback-from-peak is measured from the best intrabar return achieved in the 10-bar window to the final "
        "10-bar close return. If the peak return is non-positive, giveback is set to 0.0."
    ),
    "outcome_bucket_classification": (
        "Outcome buckets use 10-bar metrics. immediate_failure means stop hit with peak return <= 0.5%. "
        "quick_fail means stop hit with peak return <= 2.0%. quick_scalp means a fast >= 4% move with peak by day 3 "
        "unless giveback >= 40%, which becomes two_to_three_day_burst. sustained_multi_day requires >= 5% peak, "
        "peak after day 3, and at least 4 closes above trigger. grinder requires >= 2% peak after day 3. "
        "stalled_winner means a positive peak that gives back at least 50% by the 10-bar close."
    ),
    "first_red_close_after_peak": (
        "First red close after peak is the first forward bar after the current running peak bar whose close is below "
        "its open. If a new peak forms later, the search resets to the new peak."
    ),
    "expectation_bucketing": (
        "Expectation states are conditioned on setup_type, regime_label, a bar-number bucket "
        "(day_1, day_2, day_3_to_5, day_6_plus), and current open-profit bucket in R "
        "(below_0r, zero_to_1r, one_to_2r, above_2r)."
    ),
}


def classify_sample_quality(observations: int | None) -> str:
    if observations is None or observations <= VERY_THIN_SAMPLE_MAX:
        return "very_thin_sample"
    if observations <= LIMITED_SAMPLE_MAX:
        return "limited_sample"
    return "usable_sample"


def sample_quality_warning(observations: int | None) -> str:
    label = classify_sample_quality(observations)
    if label == "very_thin_sample":
        return "Very thin sample: fewer than 10 matching observations."
    if label == "limited_sample":
        return "Limited sample: 10 to 24 matching observations."
    return "Usable sample: 25 or more matching observations."
