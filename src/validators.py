from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from src.config import CATALYST_TYPES, REGIME_LABELS, SETUP_TYPES
from src.outcome_buckets import classify_outcome_bucket


@dataclass
class ValidationResult:
    ok: bool
    errors: list[str]
    dataframe: pd.DataFrame | None = None


def normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df.columns = [c.strip().lower().replace(" ", "_") for c in df.columns]
    return df


def validate_watchlist_df(df: pd.DataFrame) -> ValidationResult:
    df = normalize_columns(df)
    required = {"date", "ticker", "setup_type", "catalyst_type", "theme", "trigger_price", "stop_price"}
    missing = sorted(required - set(df.columns))
    errors: list[str] = []
    if missing:
        errors.append(f"Missing required columns: {', '.join(missing)}")
        return ValidationResult(False, errors)

    for col in ["date"]:
        parsed = pd.to_datetime(df[col], errors="coerce")
        if parsed.isna().any():
            errors.append(f"Invalid date values in column '{col}'")
        df[col] = parsed.dt.date

    for col in ["trigger_price", "stop_price"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
        if df[col].isna().any():
            errors.append(f"Invalid numeric values in '{col}'")

    if (df["trigger_price"] <= df["stop_price"]).any():
        errors.append("trigger_price must be greater than stop_price for long-only MVP")

    if not df["setup_type"].isin(SETUP_TYPES).all():
        bad = sorted(df.loc[~df["setup_type"].isin(SETUP_TYPES), "setup_type"].unique())
        errors.append(f"Unknown setup_type values: {', '.join(map(str, bad))}")

    if not df["catalyst_type"].isin(CATALYST_TYPES).all():
        bad = sorted(df.loc[~df["catalyst_type"].isin(CATALYST_TYPES), "catalyst_type"].unique())
        errors.append(f"Unknown catalyst_type values: {', '.join(map(str, bad))}")

    if "regime_label" in df.columns and not df["regime_label"].fillna("unknown").isin(REGIME_LABELS).all():
        bad = sorted(df.loc[~df["regime_label"].fillna("unknown").isin(REGIME_LABELS), "regime_label"].dropna().unique())
        errors.append(f"Unknown regime_label values: {', '.join(map(str, bad))}")

    return ValidationResult(not errors, errors, df)


def validate_ohlcv_df(df: pd.DataFrame) -> ValidationResult:
    df = normalize_columns(df)
    required = {"ticker", "date", "open", "high", "low", "close", "volume"}
    missing = sorted(required - set(df.columns))
    errors: list[str] = []
    if missing:
        return ValidationResult(False, [f"Missing required columns: {', '.join(missing)}"])

    df["date"] = pd.to_datetime(df["date"], errors="coerce").dt.date
    if df["date"].isna().any():
        errors.append("Invalid date values in 'date'")

    for col in ["open", "high", "low", "close", "volume"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
        if df[col].isna().any():
            errors.append(f"Invalid numeric values in '{col}'")

    invalid_range = (df["high"] < df["low"]) | (df["high"] < df["open"]) | (df["high"] < df["close"]) | (df["low"] > df["open"]) | (df["low"] > df["close"])
    if invalid_range.any():
        errors.append("OHLC ranges are inconsistent for some rows")

    return ValidationResult(not errors, errors, df)


def validate_truth_set_df(df: pd.DataFrame) -> ValidationResult:
    df = normalize_columns(df)
    required = {"case_id", "ticker", "trade_date"}
    missing = sorted(required - set(df.columns))
    errors: list[str] = []
    if missing:
        return ValidationResult(False, [f"Missing required columns: {', '.join(missing)}"])

    parsed_dates = pd.to_datetime(df["trade_date"], errors="coerce")
    if parsed_dates.isna().any():
        errors.append("Invalid date values in 'trade_date'")
    df["trade_date"] = parsed_dates.dt.date

    optional_ints = ["expected_peak_day"]
    optional_bools = [
        "expected_stop_hit_within_3d",
        "expected_stop_hit_within_5d",
        "expected_reached_1r",
        "expected_reached_2r",
    ]
    optional_strings = ["expected_outcome_bucket", "expected_trade_character", "notes"]

    for column in optional_ints:
        if column not in df.columns:
            df[column] = None
        else:
            df[column] = pd.to_numeric(df[column], errors="coerce")

    for column in optional_bools:
        if column not in df.columns:
            df[column] = None
        else:
            df[column] = df[column].apply(_coerce_optional_bool)
            invalid_bool = df[column].apply(lambda value: value not in (True, False, None))
            if invalid_bool.any():
                errors.append(f"Invalid boolean values in '{column}'")

    for column in optional_strings:
        if column not in df.columns:
            df[column] = None

    if "expected_outcome_bucket" in df.columns:
        known_buckets = {
            classify_outcome_bucket(
                {
                    "peak_return_pct": 0.0,
                    "stop_hit": False,
                    "days_to_peak": 1,
                    "giveback_from_peak_pct": 0.0,
                    "days_above_trigger": 0,
                }
            ),
            "immediate_failure",
            "quick_fail",
            "quick_scalp",
            "two_to_three_day_burst",
            "sustained_multi_day",
            "grinder",
            "stalled_winner",
        }
        non_null = df["expected_outcome_bucket"].dropna()
        bad = sorted(non_null.loc[~non_null.isin(known_buckets)].unique())
        if bad:
            errors.append(f"Unknown expected_outcome_bucket values: {', '.join(map(str, bad))}")

    return ValidationResult(not errors, errors, df)


def _coerce_optional_bool(value):
    if pd.isna(value):
        return None
    if isinstance(value, bool):
        return value
    normalized = str(value).strip().lower()
    if normalized in {"true", "t", "1", "yes", "y"}:
        return True
    if normalized in {"false", "f", "0", "no", "n"}:
        return False
    return value
