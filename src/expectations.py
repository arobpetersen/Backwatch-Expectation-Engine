from __future__ import annotations

import pandas as pd

from src.database import Database
from src.semantic_definitions import classify_sample_quality, sample_quality_warning


def bucket_profit(open_profit_r: float | None) -> str | None:
    if open_profit_r is None:
        return None
    if open_profit_r < 0:
        return "below_0r"
    if open_profit_r < 1:
        return "zero_to_1r"
    if open_profit_r < 2:
        return "one_to_2r"
    return "above_2r"


def bucket_bar_number(bar_number: int) -> str:
    if bar_number == 1:
        return "day_1"
    if bar_number == 2:
        return "day_2"
    if 3 <= bar_number <= 5:
        return "day_3_to_5"
    return "day_6_plus"


def expectation_snapshot(
    db: Database,
    setup_type: str,
    regime_label: str,
    open_profit_bucket: str,
    bar_number_bucket: str,
) -> pd.DataFrame:
    recent_query = """
    WITH states AS (
      SELECT
        w.entry_id,
        w.trade_date,
        w.setup_type,
        w.regime_label,
        s.bar_number,
        s.open_return_pct,
        s.peak_return_to_date_pct,
        o10.days_to_peak,
        o10.risk_pct AS risk_pct,
        CASE
          WHEN (s.open_return_pct / NULLIF(o10.risk_pct, 0)) < 0 THEN 'below_0r'
          WHEN (s.open_return_pct / NULLIF(o10.risk_pct, 0)) < 1 THEN 'zero_to_1r'
          WHEN (s.open_return_pct / NULLIF(o10.risk_pct, 0)) < 2 THEN 'one_to_2r'
          ELSE 'above_2r'
        END AS open_profit_bucket,
        CASE
          WHEN s.bar_number = 1 THEN 'day_1'
          WHEN s.bar_number = 2 THEN 'day_2'
          WHEN s.bar_number BETWEEN 3 AND 5 THEN 'day_3_to_5'
          ELSE 'day_6_plus'
        END AS bar_number_bucket,
        CASE
          WHEN MAX(s.bar_number) OVER (PARTITION BY w.entry_id) < 10 THEN TRUE
          ELSE FALSE
        END AS has_partial_future_data,
        DENSE_RANK() OVER (ORDER BY w.trade_date DESC) AS trade_day_rank
      FROM watchlist_entries w
      JOIN entry_state_snapshots s ON w.entry_id = s.entry_id
      JOIN outcome_metrics o10 ON w.entry_id = o10.entry_id AND o10.window_bars = 10
    )
    SELECT
      COUNT(*) AS observations,
      SUM(CASE WHEN trade_day_rank <= 20 THEN 1 ELSE 0 END) AS recent_observations,
      MEDIAN(
        (
          SELECT MAX(f.high_return_pct)
          FROM entry_state_snapshots f
          WHERE f.entry_id = states.entry_id
            AND f.bar_number = states.bar_number + 1
        ) - states.open_return_pct
      ) AS median_next_bar_upside_pct,
      MEDIAN(
        (
          SELECT MAX(f.high_return_pct)
          FROM entry_state_snapshots f
          WHERE f.entry_id = states.entry_id
            AND f.bar_number BETWEEN states.bar_number + 1 AND states.bar_number + 2
        ) - states.open_return_pct
      ) AS median_next_2_bar_upside_pct,
      MEDIAN(
        CASE
          WHEN (
            SELECT MIN(f.low_return_pct)
            FROM entry_state_snapshots f
            WHERE f.entry_id = states.entry_id
              AND f.bar_number > states.bar_number
          ) IS NULL THEN NULL
          ELSE GREATEST(
            0,
            states.open_return_pct - (
              SELECT MIN(f.low_return_pct)
              FROM entry_state_snapshots f
              WHERE f.entry_id = states.entry_id
                AND f.bar_number > states.bar_number
            )
          )
        END
      ) AS median_drawdown_from_state_pct,
      AVG(
        CASE
          WHEN (
            SELECT MAX(f.high_return_pct)
            FROM entry_state_snapshots f
            WHERE f.entry_id = states.entry_id
              AND f.bar_number > states.bar_number
          ) > states.peak_return_to_date_pct THEN 1
          ELSE 0
        END
      ) AS pct_making_higher_high_after_state,
      AVG(
        CASE
          WHEN states.days_to_peak > states.bar_number
            AND states.days_to_peak <= states.bar_number + 1 THEN 1
          ELSE 0
        END
      ) AS pct_peaking_within_next_1_bar,
      AVG(
        CASE
          WHEN states.days_to_peak > states.bar_number
            AND states.days_to_peak <= states.bar_number + 2 THEN 1
          ELSE 0
        END
      ) AS pct_peaking_within_next_2_bars,
      AVG(CASE WHEN has_partial_future_data THEN 1 ELSE 0 END) AS pct_partial_future_data
    FROM states
    WHERE setup_type = ?
      AND regime_label = ?
      AND open_profit_bucket = ?
      AND bar_number_bucket = ?
    """
    with db.connect() as conn:
        out = conn.execute(recent_query, [setup_type, regime_label, open_profit_bucket, bar_number_bucket]).df()
    if not out.empty:
        observations = int(out.iloc[0]["observations"])
        recent_observations = out.iloc[0]["recent_observations"]
        out["recent_observations"] = 0 if pd.isna(recent_observations) else int(recent_observations)
        out["sample_quality"] = classify_sample_quality(observations)
        out["sample_quality_note"] = sample_quality_warning(observations)
        out["partial_future_data_label"] = out["pct_partial_future_data"].apply(
            lambda value: "partial_future_data_present" if pd.notna(value) and value > 0 else "complete_10_bar_histories_only"
        )
    return out


def expectation_summary_text(row: pd.Series) -> str:
    if row["observations"] == 0:
        return "No matching historical observations for this state."
    return (
        f"{int(row['observations'])} matching states ({row['sample_quality']}). Median next-bar upside: "
        f"{row['median_next_bar_upside_pct']:.2f}% and median next-2-bar upside: "
        f"{row['median_next_2_bar_upside_pct']:.2f}%."
    )


def list_entries_for_audit(db: Database) -> pd.DataFrame:
    query = """
    SELECT
      w.entry_id,
      w.trade_date,
      w.ticker,
      w.setup_type,
      w.regime_label
    FROM watchlist_entries w
    ORDER BY w.trade_date DESC, w.ticker, w.entry_id DESC
    """
    with db.connect() as conn:
        return conn.execute(query).df()


def get_state_audit_entry(db: Database, entry_id: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    entry_query = """
    SELECT
      w.entry_id,
      w.trade_date,
      w.ticker,
      w.setup_type,
      w.regime_label,
      w.trigger_price,
      w.stop_price,
      o10.risk_pct,
      o10.days_to_peak,
      o10.stop_hit,
      o10.giveback_from_peak_pct,
      o10.reached_1r,
      o10.reached_2r,
      o10.outcome_bucket
    FROM watchlist_entries w
    LEFT JOIN outcome_metrics o10
      ON w.entry_id = o10.entry_id
     AND o10.window_bars = 10
    WHERE w.entry_id = ?
    """
    snapshots_query = """
    SELECT
      s.entry_id,
      s.bar_number,
      s.bar_date,
      s.open_return_pct,
      s.high_return_pct,
      s.low_return_pct,
      s.close_return_pct,
      s.peak_return_to_date_pct,
      s.drawdown_from_peak_pct,
      s.days_above_trigger_to_date,
      s.stop_hit_to_date,
      s.reached_1r_to_date,
      s.reached_2r_to_date,
      s.close_below_prior_low,
      s.red_close,
      s.first_red_close_after_peak
    FROM entry_state_snapshots s
    WHERE s.entry_id = ?
    ORDER BY s.bar_number
    """
    with db.connect() as conn:
        entry_df = conn.execute(entry_query, [entry_id]).df()
        snapshots_df = conn.execute(snapshots_query, [entry_id]).df()

    if not snapshots_df.empty and not entry_df.empty:
        risk_pct = entry_df.iloc[0]["risk_pct"]
        if pd.notna(risk_pct) and risk_pct != 0:
            snapshots_df["open_profit_bucket"] = snapshots_df["open_return_pct"].apply(
                lambda value: bucket_profit(value / risk_pct if pd.notna(value) else None)
            )
        else:
            snapshots_df["open_profit_bucket"] = None
        snapshots_df["bar_number_bucket"] = snapshots_df["bar_number"].apply(bucket_bar_number)

    return entry_df, snapshots_df
