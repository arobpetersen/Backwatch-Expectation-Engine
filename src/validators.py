from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from src.config import CATALYST_TYPES, REGIME_LABELS, SETUP_TYPES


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
