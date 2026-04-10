from __future__ import annotations

import pandas as pd

from src.database import Database
from src.semantic_definitions import SEMANTIC_DEFINITIONS, classify_sample_quality


def get_truth_set_cases(db: Database) -> pd.DataFrame:
    with db.connect() as conn:
        return conn.execute(
            """
            SELECT
              case_id,
              ticker,
              trade_date,
              expected_peak_day,
              expected_stop_hit_within_3d,
              expected_stop_hit_within_5d,
              expected_reached_1r,
              expected_reached_2r,
              expected_outcome_bucket,
              expected_trade_character,
              notes
            FROM truth_set_cases
            ORDER BY trade_date DESC, ticker, case_id
            """
        ).df()


def compare_truth_set_cases(db: Database) -> pd.DataFrame:
    query = """
    WITH actuals AS (
      SELECT
        t.case_id,
        t.ticker,
        t.trade_date,
        t.expected_peak_day,
        t.expected_stop_hit_within_3d,
        t.expected_stop_hit_within_5d,
        t.expected_reached_1r,
        t.expected_reached_2r,
        t.expected_outcome_bucket,
        t.expected_trade_character,
        t.notes,
        w.entry_id,
        o10.days_to_peak AS actual_peak_day,
        o3.stop_hit AS actual_stop_hit_within_3d,
        o5.stop_hit AS actual_stop_hit_within_5d,
        o10.reached_1r AS actual_reached_1r,
        o10.reached_2r AS actual_reached_2r,
        o10.outcome_bucket AS actual_outcome_bucket
      FROM truth_set_cases t
      LEFT JOIN watchlist_entries w
        ON w.ticker = t.ticker
       AND w.trade_date = t.trade_date
      LEFT JOIN outcome_metrics o3
        ON w.entry_id = o3.entry_id
       AND o3.window_bars = 3
      LEFT JOIN outcome_metrics o5
        ON w.entry_id = o5.entry_id
       AND o5.window_bars = 5
      LEFT JOIN outcome_metrics o10
        ON w.entry_id = o10.entry_id
       AND o10.window_bars = 10
    )
    SELECT * FROM actuals
    ORDER BY trade_date DESC, ticker, case_id
    """
    with db.connect() as conn:
        df = conn.execute(query).df()
    if df.empty:
        return df
    return _build_truth_comparison_frame(df)


def _build_truth_comparison_frame(df: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict] = []
    for row in df.to_dict(orient="records"):
        comparisons = {
            "peak_day": compare_optional_values(row.get("expected_peak_day"), row.get("actual_peak_day")),
            "stop_hit_within_3d": compare_optional_values(
                row.get("expected_stop_hit_within_3d"), row.get("actual_stop_hit_within_3d")
            ),
            "stop_hit_within_5d": compare_optional_values(
                row.get("expected_stop_hit_within_5d"), row.get("actual_stop_hit_within_5d")
            ),
            "reached_1r": compare_optional_values(row.get("expected_reached_1r"), row.get("actual_reached_1r")),
            "reached_2r": compare_optional_values(row.get("expected_reached_2r"), row.get("actual_reached_2r")),
            "outcome_bucket": compare_optional_values(
                row.get("expected_outcome_bucket"), row.get("actual_outcome_bucket")
            ),
        }
        compared_fields = sum(1 for result in comparisons.values() if result != "not_checked")
        failed_fields = sum(1 for result in comparisons.values() if result == "fail")
        rows.append(
            {
                **row,
                "peak_day_check": comparisons["peak_day"],
                "stop_hit_within_3d_check": comparisons["stop_hit_within_3d"],
                "stop_hit_within_5d_check": comparisons["stop_hit_within_5d"],
                "reached_1r_check": comparisons["reached_1r"],
                "reached_2r_check": comparisons["reached_2r"],
                "outcome_bucket_check": comparisons["outcome_bucket"],
                "compared_fields": compared_fields,
                "failed_fields": failed_fields,
                "validation_status": "missing_entry"
                if row.get("entry_id") is None
                else ("pass" if failed_fields == 0 else "fail"),
            }
        )
    return pd.DataFrame(rows)


def compare_optional_values(expected, actual) -> str:
    if pd.isna(expected) or expected is None:
        return "not_checked"
    if pd.isna(actual) or actual is None:
        return "fail"
    return "pass" if expected == actual else "fail"


def get_validation_audit_entry(db: Database, entry_id: int) -> tuple[pd.DataFrame, pd.DataFrame]:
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
      o10.persistence_until_first_close_below_prior_low,
      o10.persistence_until_first_red_close_after_peak,
      o10.reached_1r,
      o10.reached_2r,
      o10.outcome_bucket
    FROM watchlist_entries w
    LEFT JOIN outcome_metrics o10
      ON w.entry_id = o10.entry_id
     AND o10.window_bars = 10
    WHERE w.entry_id = ?
    """
    with db.connect() as conn:
        entry_df = conn.execute(entry_query, [entry_id]).df()
        snapshot_df = conn.execute(
            """
            SELECT
              s.entry_id,
              s.bar_number,
              s.bar_date,
              ph.open,
              ph.high,
              ph.low,
              ph.close,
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
            JOIN watchlist_entries w ON w.entry_id = s.entry_id
            LEFT JOIN price_history ph
              ON ph.ticker = w.ticker
             AND ph.date = s.bar_date
            WHERE s.entry_id = ?
            ORDER BY s.bar_number
            """,
            [entry_id],
        ).df()

    if not entry_df.empty and not snapshot_df.empty:
        peak_day = entry_df.iloc[0]["days_to_peak"]
        close_below_day = entry_df.iloc[0]["persistence_until_first_close_below_prior_low"]
        red_after_peak_day = entry_df.iloc[0]["persistence_until_first_red_close_after_peak"]
        snapshot_df["is_peak_bar"] = snapshot_df["bar_number"] == peak_day
        snapshot_df["triggered_close_below_prior_low_marker"] = snapshot_df["bar_number"] == close_below_day
        snapshot_df["triggered_first_red_close_after_peak_marker"] = snapshot_df["bar_number"] == red_after_peak_day

    return entry_df, snapshot_df


def partial_data_status(snapshot_df: pd.DataFrame) -> str:
    if snapshot_df.empty:
        return "no_forward_data"
    if int(snapshot_df["bar_number"].max()) < 10:
        return "partial_future_data"
    return "complete_10_bar_window"


def describe_sample_quality(observations: int | None) -> str:
    return classify_sample_quality(observations)


def definition_rows() -> pd.DataFrame:
    return pd.DataFrame(
        [{"definition": name, "rule": rule} for name, rule in SEMANTIC_DEFINITIONS.items()]
    )
