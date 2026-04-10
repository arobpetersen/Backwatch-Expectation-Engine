from __future__ import annotations

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "backwatch.duckdb"

FORWARD_WINDOWS = [1, 2, 3, 5, 10]

SETUP_TYPES = [
    "earnings_continuation",
    "catalyst_continuation",
    "gap_and_go",
    "first_pullback",
    "range_breakout",
    "multi_day_momentum",
    "sympathy_move",
    "reversal_attempt",
]

CATALYST_TYPES = [
    "earnings",
    "guidance",
    "news",
    "contract",
    "sector_sympathy",
    "macro",
    "technical_only",
    "unknown",
]

REGIME_LABELS = ["trend_supportive", "mixed", "choppy_fast", "unknown"]

OUTCOME_BUCKETS = [
    "immediate_failure",
    "quick_fail",
    "quick_scalp",
    "two_to_three_day_burst",
    "sustained_multi_day",
    "grinder",
    "stalled_winner",
]
