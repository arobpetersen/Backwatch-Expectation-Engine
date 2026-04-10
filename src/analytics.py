from __future__ import annotations

import pandas as pd

from src.database import Database
from src.semantic_definitions import classify_sample_quality


def get_outcome_table(db: Database) -> pd.DataFrame:
    query = """
    SELECT
      w.trade_date,
      w.ticker,
      w.setup_type,
      w.catalyst_type,
      w.theme,
      w.regime_label,
      w.trigger_price,
      w.stop_price,
      MAX(CASE WHEN o.window_bars = 10 THEN o.peak_return_pct END) AS peak_return_pct_10d,
      MAX(CASE WHEN o.window_bars = 1 THEN o.close_return_pct END) AS close_return_pct_1d,
      MAX(CASE WHEN o.window_bars = 2 THEN o.close_return_pct END) AS close_return_pct_2d,
      MAX(CASE WHEN o.window_bars = 3 THEN o.close_return_pct END) AS close_return_pct_3d,
      MAX(CASE WHEN o.window_bars = 5 THEN o.close_return_pct END) AS close_return_pct_5d,
      MAX(CASE WHEN o.window_bars = 10 THEN o.close_return_pct END) AS close_return_pct_10d,
      MAX(CASE WHEN o.window_bars = 10 THEN o.days_to_peak END) AS days_to_peak,
      MAX(CASE WHEN o.window_bars = 10 THEN o.giveback_from_peak_pct END) AS giveback_from_peak_pct,
      MAX(CASE WHEN o.window_bars = 3 THEN o.stop_hit END) AS stop_hit_within_3d,
      MAX(CASE WHEN o.window_bars = 5 THEN o.stop_hit END) AS stop_hit_within_5d,
      MAX(CASE WHEN o.window_bars = 10 THEN o.outcome_bucket END) AS outcome_bucket
    FROM watchlist_entries w
    LEFT JOIN outcome_metrics o ON w.entry_id = o.entry_id
    GROUP BY ALL
    ORDER BY w.trade_date DESC, w.ticker
    """
    with db.connect() as conn:
        return conn.execute(query).df()


def grouped_setup_analytics(db: Database, group_by: str = "setup_type") -> pd.DataFrame:
    allowed = {"setup_type", "catalyst_type", "regime_label", "theme"}
    if group_by not in allowed:
        raise ValueError("Invalid group_by")

    with db.connect() as conn:
        out = conn.execute(
            f"""
            WITH state_flags AS (
              SELECT
                entry_id,
                CASE WHEN MAX(bar_number) < 10 THEN TRUE ELSE FALSE END AS has_partial_future_data
              FROM entry_state_snapshots
              GROUP BY entry_id
            ),
            d AS (
              SELECT w.entry_id,
                     w.{group_by} AS grp,
                     w.trade_date,
                     o10.peak_return_pct,
                     o10.close_return_pct,
                     o10.days_to_peak,
                     o10.giveback_from_peak_pct,
                     o10.reached_1r,
                     o10.reached_2r,
                     o10.gave_back_below_half_r_after_1r,
                     o10.outcome_bucket,
                     o10.stop_hit,
                     DENSE_RANK() OVER (ORDER BY w.trade_date DESC) AS trade_day_rank,
                     COALESCE(sf.has_partial_future_data, TRUE) AS has_partial_future_data
              FROM watchlist_entries w
              JOIN outcome_metrics o10 ON w.entry_id = o10.entry_id AND o10.window_bars = 10
              LEFT JOIN state_flags sf ON w.entry_id = sf.entry_id
            )
            SELECT grp,
              COUNT(*) AS observations,
              COUNT(CASE WHEN trade_day_rank <= 20 THEN entry_id END) AS recent_observations,
              AVG(CASE WHEN close_return_pct > 0 THEN 1 ELSE 0 END) AS win_rate,
              AVG(CASE WHEN stop_hit THEN 1 ELSE 0 END) AS stop_out_rate,
              MEDIAN(peak_return_pct) AS median_peak_return,
              MEDIAN(close_return_pct) AS median_close_return,
              MEDIAN(days_to_peak) AS median_days_to_peak,
              MEDIAN(giveback_from_peak_pct) AS median_giveback,
              AVG(CASE WHEN days_to_peak = 1 THEN 1 ELSE 0 END) AS pct_peak_day1,
              AVG(CASE WHEN days_to_peak = 2 THEN 1 ELSE 0 END) AS pct_peak_day2,
              AVG(CASE WHEN days_to_peak >= 3 THEN 1 ELSE 0 END) AS pct_peak_day3_plus,
              AVG(CASE WHEN reached_1r THEN 1 ELSE 0 END) AS pct_reached_1r,
              AVG(CASE WHEN reached_2r THEN 1 ELSE 0 END) AS pct_reached_2r,
              AVG(CASE WHEN gave_back_below_half_r_after_1r THEN 1 ELSE 0 END) AS pct_1r_then_giveback,
              AVG(CASE WHEN outcome_bucket IN ('two_to_three_day_burst', 'quick_scalp') THEN 1 ELSE 0 END) AS pct_quick_burst,
              AVG(CASE WHEN outcome_bucket = 'sustained_multi_day' THEN 1 ELSE 0 END) AS pct_sustained,
              AVG(CASE WHEN has_partial_future_data THEN 1 ELSE 0 END) AS pct_partial_future_data
            FROM d
            GROUP BY grp
            ORDER BY observations DESC
            """
        ).df()
    if not out.empty:
        out["sample_quality"] = out["observations"].apply(lambda value: classify_sample_quality(int(value)))
        out["partial_future_data_label"] = out["pct_partial_future_data"].apply(
            lambda value: "partial_future_data_present" if pd.notna(value) and value > 0 else "complete_10_bar_histories_only"
        )
    return out


def market_behavior_windows(db: Database) -> dict[int, pd.DataFrame]:
    out: dict[int, pd.DataFrame] = {}
    for window in [10, 20, 40]:
        query = f"""
        WITH ranked AS (
          SELECT w.*, o.peak_return_pct, o.days_to_peak, o.giveback_from_peak_pct,
                 DENSE_RANK() OVER (ORDER BY w.trade_date DESC) AS day_rank
          FROM watchlist_entries w
          JOIN outcome_metrics o ON w.entry_id = o.entry_id AND o.window_bars = 10
        )
        SELECT setup_type,
               COUNT(*) AS observations,
               MEDIAN(peak_return_pct) AS median_peak_return,
               MEDIAN(days_to_peak) AS median_days_to_peak,
               MEDIAN(giveback_from_peak_pct) AS median_giveback
        FROM ranked
        WHERE day_rank <= {window}
        GROUP BY setup_type
        ORDER BY median_peak_return DESC
        """
        with db.connect() as conn:
            frame = conn.execute(query).df()
        if not frame.empty:
            frame["sample_quality"] = frame["observations"].apply(lambda value: classify_sample_quality(int(value)))
        out[window] = frame
    return out
