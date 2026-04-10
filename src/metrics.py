from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from src.config import FORWARD_WINDOWS
from src.database import Database
from src.outcome_buckets import classify_outcome_bucket
from src.price_repository import PriceRepository


@dataclass
class MetricRecord:
    entry_id: int
    window_bars: int
    risk_pct: float | None
    peak_return_pct: float | None
    adverse_return_pct: float | None
    close_return_pct: float | None
    stop_hit: bool | None
    days_to_peak: int | None
    days_above_trigger: int | None
    giveback_from_peak_pct: float | None
    persistence_until_first_close_below_prior_low: int | None
    persistence_until_first_red_close_after_peak: int | None
    reached_1r: bool | None
    reached_2r: bool | None
    gave_back_below_half_r_after_1r: bool | None
    outcome_bucket: str | None


def _pct(a: float, b: float) -> float:
    return ((a - b) / b) * 100.0


def compute_metrics_for_entry(trigger_price: float, stop_price: float, bars: pd.DataFrame) -> list[MetricRecord]:
    risk_pct = ((trigger_price - stop_price) / trigger_price) * 100 if trigger_price else None
    risk_distance = trigger_price - stop_price
    records: list[MetricRecord] = []

    bars = bars.copy().reset_index(drop=True)
    if bars.empty:
        for w in FORWARD_WINDOWS:
            records.append(
                MetricRecord(0, w, risk_pct, None, None, None, None, None, None, None, None, None, None, None, None, None)
            )
        return records

    ten = bars.iloc[:10]
    days_to_peak_10 = int(ten["high"].idxmax() + 1) if not ten.empty else None
    days_above_trigger_10 = int((ten["close"] > trigger_price).sum()) if not ten.empty else None
    peak_return_10 = _pct(float(ten["high"].max()), trigger_price) if not ten.empty else None
    close_10 = _pct(float(ten.iloc[-1]["close"]), trigger_price) if len(ten) else None
    giveback_10 = None
    if peak_return_10 is not None and close_10 is not None and peak_return_10 > 0:
        giveback_10 = max(0.0, ((peak_return_10 - close_10) / peak_return_10) * 100)

    close_below_prior_low = None
    red_after_peak = None
    for i in range(1, len(ten)):
        if close_below_prior_low is None and ten.iloc[i]["close"] < ten.iloc[i - 1]["low"]:
            close_below_prior_low = i + 1
    if days_to_peak_10 is not None:
        for i in range(days_to_peak_10, len(ten)):
            if ten.iloc[i]["close"] < ten.iloc[i]["open"]:
                red_after_peak = i + 1
                break

    reached_1r_10 = bool((ten["high"] >= trigger_price + risk_distance).any()) if risk_distance > 0 else None
    reached_2r_10 = bool((ten["high"] >= trigger_price + 2 * risk_distance).any()) if risk_distance > 0 else None
    gave_back_half_after_1r = None
    if reached_1r_10 and risk_distance > 0:
        gave_back_half_after_1r = bool((ten["low"] <= trigger_price + 0.5 * risk_distance).any())

    for window in FORWARD_WINDOWS:
        wdf = bars.iloc[:window]
        if wdf.empty:
            records.append(
                MetricRecord(0, window, risk_pct, None, None, None, None, None, None, None, None, None, None, None, None, None)
            )
            continue

        peak = _pct(float(wdf["high"].max()), trigger_price)
        adverse = _pct(float(wdf["low"].min()), trigger_price)
        close = _pct(float(wdf.iloc[-1]["close"]), trigger_price)
        stop_hit = bool((wdf["low"] <= stop_price).any())

        bucket = None
        if window == 10:
            bucket = classify_outcome_bucket(
                {
                    "peak_return_pct": peak_return_10,
                    "stop_hit": stop_hit,
                    "days_to_peak": days_to_peak_10,
                    "giveback_from_peak_pct": giveback_10,
                    "days_above_trigger": days_above_trigger_10,
                }
            )

        records.append(
            MetricRecord(
                0,
                window,
                risk_pct,
                peak,
                adverse,
                close,
                stop_hit,
                days_to_peak_10 if window == 10 else None,
                days_above_trigger_10 if window == 10 else None,
                giveback_10 if window == 10 else None,
                close_below_prior_low if window == 10 else None,
                red_after_peak if window == 10 else None,
                reached_1r_10 if window == 10 else None,
                reached_2r_10 if window == 10 else None,
                gave_back_half_after_1r if window == 10 else None,
                bucket,
            )
        )
    return records


def recompute_all_outcomes(db: Database) -> int:
    repo = PriceRepository(db)
    with db.connect() as conn:
        entries = conn.execute(
            "SELECT entry_id, trade_date, ticker, trigger_price, stop_price FROM watchlist_entries ORDER BY trade_date"
        ).fetchall()
        total = 0
        for entry_id, trade_date, ticker, trigger_price, stop_price in entries:
            bars = repo.get_prices_for_entry(ticker, trade_date, bars=10)
            records = compute_metrics_for_entry(trigger_price, stop_price, bars)
            for record in records:
                conn.execute(
                    """
                    INSERT INTO outcome_metrics (
                        entry_id, window_bars, risk_pct, peak_return_pct, adverse_return_pct, close_return_pct,
                        stop_hit, days_to_peak, days_above_trigger, giveback_from_peak_pct,
                        persistence_days_to_peak, persistence_days_above_trigger,
                        persistence_until_first_close_below_prior_low, persistence_until_first_red_close_after_peak,
                        reached_1r, reached_2r, gave_back_below_half_r_after_1r, outcome_bucket, computed_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                    ON CONFLICT (entry_id, window_bars)
                    DO UPDATE SET
                        risk_pct = excluded.risk_pct,
                        peak_return_pct = excluded.peak_return_pct,
                        adverse_return_pct = excluded.adverse_return_pct,
                        close_return_pct = excluded.close_return_pct,
                        stop_hit = excluded.stop_hit,
                        days_to_peak = excluded.days_to_peak,
                        days_above_trigger = excluded.days_above_trigger,
                        giveback_from_peak_pct = excluded.giveback_from_peak_pct,
                        persistence_days_to_peak = excluded.persistence_days_to_peak,
                        persistence_days_above_trigger = excluded.persistence_days_above_trigger,
                        persistence_until_first_close_below_prior_low = excluded.persistence_until_first_close_below_prior_low,
                        persistence_until_first_red_close_after_peak = excluded.persistence_until_first_red_close_after_peak,
                        reached_1r = excluded.reached_1r,
                        reached_2r = excluded.reached_2r,
                        gave_back_below_half_r_after_1r = excluded.gave_back_below_half_r_after_1r,
                        outcome_bucket = excluded.outcome_bucket,
                        computed_at = CURRENT_TIMESTAMP
                    """,
                    [
                        entry_id,
                        record.window_bars,
                        record.risk_pct,
                        record.peak_return_pct,
                        record.adverse_return_pct,
                        record.close_return_pct,
                        record.stop_hit,
                        record.days_to_peak,
                        record.days_above_trigger,
                        record.giveback_from_peak_pct,
                        record.days_to_peak,
                        record.days_above_trigger,
                        record.persistence_until_first_close_below_prior_low,
                        record.persistence_until_first_red_close_after_peak,
                        record.reached_1r,
                        record.reached_2r,
                        record.gave_back_below_half_r_after_1r,
                        record.outcome_bucket,
                    ],
                )
            total += 1
    return total
