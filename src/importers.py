from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from src.database import Database
from src.validators import validate_ohlcv_df, validate_truth_set_df, validate_watchlist_df


@dataclass
class ImportResult:
    ok: bool
    rows_received: int
    rows_inserted: int
    rows_failed: int
    errors: list[str]


def import_watchlist_csv(db: Database, df: pd.DataFrame, file_name: str = "uploaded_watchlist.csv") -> ImportResult:
    result = validate_watchlist_df(df)
    if not result.ok or result.dataframe is None:
        return ImportResult(False, len(df), 0, len(df), result.errors)

    clean = result.dataframe.copy()
    if "regime_label" in clean.columns:
        clean["regime_label"] = clean["regime_label"].fillna("unknown")
    else:
        clean["regime_label"] = "unknown"
    for optional in ["relative_volume_bucket", "atr_at_setup", "market_cap_bucket", "notes"]:
        if optional not in clean.columns:
            clean[optional] = None

    with db.connect() as conn:
        inserted = 0
        for _, row in clean.iterrows():
            conn.execute(
                """
                INSERT INTO watchlist_entries
                (entry_id, trade_date, ticker, setup_type, catalyst_type, theme, trigger_price, stop_price, regime_label,
                relative_volume_bucket, atr_at_setup, market_cap_bucket, notes)
                VALUES (nextval('watchlist_entry_seq'), ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT (trade_date, ticker, setup_type, catalyst_type, trigger_price)
                DO UPDATE SET
                    stop_price = excluded.stop_price,
                    theme = excluded.theme,
                    regime_label = excluded.regime_label,
                    relative_volume_bucket = excluded.relative_volume_bucket,
                    atr_at_setup = excluded.atr_at_setup,
                    market_cap_bucket = excluded.market_cap_bucket,
                    notes = excluded.notes,
                    updated_at = now()
                """,
                [
                    row["date"],
                    row["ticker"],
                    row["setup_type"],
                    row["catalyst_type"],
                    row["theme"],
                    float(row["trigger_price"]),
                    float(row["stop_price"]),
                    row["regime_label"],
                    row.get("relative_volume_bucket"),
                    row.get("atr_at_setup"),
                    row.get("market_cap_bucket"),
                    row.get("notes"),
                ],
            )
            inserted += 1
        _log_import(conn, "watchlist", file_name, len(clean), inserted, 0)

    return ImportResult(True, len(clean), inserted, 0, [])


def import_ohlcv_csv(db: Database, df: pd.DataFrame, file_name: str = "uploaded_ohlcv.csv", source: str = "csv") -> ImportResult:
    result = validate_ohlcv_df(df)
    if not result.ok or result.dataframe is None:
        return ImportResult(False, len(df), 0, len(df), result.errors)

    clean = result.dataframe.copy()
    with db.connect() as conn:
        inserted = 0
        for _, row in clean.iterrows():
            conn.execute(
                """
                INSERT INTO price_history
                (ticker, date, open, high, low, close, volume, source)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT (ticker, date)
                DO UPDATE SET
                    open = excluded.open,
                    high = excluded.high,
                    low = excluded.low,
                    close = excluded.close,
                    volume = excluded.volume,
                    source = excluded.source
                """,
                [row["ticker"], row["date"], row["open"], row["high"], row["low"], row["close"], int(row["volume"]), source],
            )
            inserted += 1

        _log_import(conn, "ohlcv", file_name, len(clean), inserted, 0)
    return ImportResult(True, len(clean), inserted, 0, [])


def import_truth_set_csv(db: Database, df: pd.DataFrame, file_name: str = "truth_set.csv") -> ImportResult:
    result = validate_truth_set_df(df)
    if not result.ok or result.dataframe is None:
        return ImportResult(False, len(df), 0, len(df), result.errors)

    clean = result.dataframe.copy()
    with db.connect() as conn:
        inserted = 0
        for _, row in clean.iterrows():
            conn.execute(
                """
                INSERT INTO truth_set_cases (
                    case_id, ticker, trade_date, expected_peak_day, expected_stop_hit_within_3d,
                    expected_stop_hit_within_5d, expected_reached_1r, expected_reached_2r,
                    expected_outcome_bucket, expected_trade_character, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT (case_id)
                DO UPDATE SET
                    ticker = excluded.ticker,
                    trade_date = excluded.trade_date,
                    expected_peak_day = excluded.expected_peak_day,
                    expected_stop_hit_within_3d = excluded.expected_stop_hit_within_3d,
                    expected_stop_hit_within_5d = excluded.expected_stop_hit_within_5d,
                    expected_reached_1r = excluded.expected_reached_1r,
                    expected_reached_2r = excluded.expected_reached_2r,
                    expected_outcome_bucket = excluded.expected_outcome_bucket,
                    expected_trade_character = excluded.expected_trade_character,
                    notes = excluded.notes
                """,
                [
                    row["case_id"],
                    row["ticker"],
                    row["trade_date"],
                    row.get("expected_peak_day"),
                    row.get("expected_stop_hit_within_3d"),
                    row.get("expected_stop_hit_within_5d"),
                    row.get("expected_reached_1r"),
                    row.get("expected_reached_2r"),
                    row.get("expected_outcome_bucket"),
                    row.get("expected_trade_character"),
                    row.get("notes"),
                ],
            )
            inserted += 1
        _log_import(conn, "truth_set", file_name, len(clean), inserted, 0)

    return ImportResult(True, len(clean), inserted, 0, [])


def _log_import(conn, import_type: str, file_name: str, rows_received: int, rows_inserted: int, rows_failed: int) -> None:
    conn.execute(
        "INSERT INTO import_log (import_id, import_type, file_name, rows_received, rows_inserted, rows_failed) VALUES (nextval('import_log_seq'), ?, ?, ?, ?, ?)",
        [import_type, file_name, rows_received, rows_inserted, rows_failed],
    )
