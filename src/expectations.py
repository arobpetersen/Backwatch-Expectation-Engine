from __future__ import annotations

import pandas as pd

from src.database import Database


def bucket_profit(open_profit_r: float) -> str:
    if open_profit_r < 0:
        return "below_0r"
    if open_profit_r < 1:
        return "zero_to_1r"
    if open_profit_r < 2:
        return "one_to_2r"
    return "above_2r"


def bucket_days(days_since_trigger: int) -> str:
    if days_since_trigger == 1:
        return "day_1"
    if days_since_trigger == 2:
        return "day_2"
    if 3 <= days_since_trigger <= 5:
        return "day_3_to_5"
    return "day_6_plus"


def expectation_snapshot(
    db: Database,
    setup_type: str,
    regime_label: str,
    open_profit_bucket: str,
    days_bucket: str,
) -> pd.DataFrame:
    query = """
    WITH base AS (
      SELECT w.entry_id, w.setup_type, w.regime_label,
             (o10.peak_return_pct / NULLIF(o10.risk_pct, 0)) AS peak_r,
             (o10.close_return_pct / NULLIF(o10.risk_pct, 0)) AS close_r,
             o10.days_to_peak,
             o10.giveback_from_peak_pct,
             CASE
               WHEN (o3.close_return_pct / NULLIF(o3.risk_pct, 0)) < 0 THEN 'below_0r'
               WHEN (o3.close_return_pct / NULLIF(o3.risk_pct, 0)) < 1 THEN 'zero_to_1r'
               WHEN (o3.close_return_pct / NULLIF(o3.risk_pct, 0)) < 2 THEN 'one_to_2r'
               ELSE 'above_2r'
             END AS open_profit_bucket,
             CASE
               WHEN o3.window_bars = 1 THEN 'day_1'
               WHEN o3.window_bars = 2 THEN 'day_2'
               WHEN o3.window_bars BETWEEN 3 AND 5 THEN 'day_3_to_5'
               ELSE 'day_6_plus'
             END AS days_bucket
      FROM watchlist_entries w
      JOIN outcome_metrics o10 ON w.entry_id = o10.entry_id AND o10.window_bars = 10
      JOIN outcome_metrics o3 ON w.entry_id = o3.entry_id AND o3.window_bars = 3
    )
    SELECT
      COUNT(*) AS observations,
      MEDIAN(peak_r - close_r) AS median_additional_upside_r,
      MEDIAN(giveback_from_peak_pct) AS median_giveback_from_peak_pct,
      AVG(CASE WHEN days_to_peak <= 1 THEN 1 ELSE 0 END) AS pct_peaking_next_bar,
      AVG(CASE WHEN days_to_peak <= 2 THEN 1 ELSE 0 END) AS pct_peaking_within_2_bars,
      AVG(CASE WHEN peak_r > close_r THEN 1 ELSE 0 END) AS pct_eventually_higher_high
    FROM base
    WHERE setup_type = ?
      AND regime_label = ?
      AND open_profit_bucket = ?
      AND days_bucket = ?
    """
    with db.connect() as conn:
        return conn.execute(query, [setup_type, regime_label, open_profit_bucket, days_bucket]).df()


def expectation_summary_text(row: pd.Series) -> str:
    if row["observations"] == 0:
        return "No matching historical observations for this state."
    return (
        f"Based on {int(row['observations'])} observations, median additional upside was "
        f"{row['median_additional_upside_r']:.2f}R and median giveback was {row['median_giveback_from_peak_pct']:.1f}% ."
    )
