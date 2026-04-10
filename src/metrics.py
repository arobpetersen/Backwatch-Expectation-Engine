from __future__ import annotations

from dataclasses import asdict, dataclass

import pandas as pd

from src.config import FORWARD_WINDOWS
from src.database import Database
from src.outcome_buckets import classify_outcome_bucket
from src.price_repository import PriceRepository


@dataclass
class EntryStateSnapshotRecord:
    entry_id: int
    bar_number: int
    bar_date: object
    open_return_pct: float | None
    high_return_pct: float | None
    low_return_pct: float | None
    close_return_pct: float | None
    peak_return_to_date_pct: float | None
    drawdown_from_peak_pct: float | None
    days_above_trigger_to_date: int
    stop_hit_to_date: bool
    reached_1r_to_date: bool | None
    reached_2r_to_date: bool | None
    close_below_prior_low: bool
    red_close: bool
    first_red_close_after_peak: bool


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


def _drawdown_from_peak_pct(peak_return_pct: float | None, current_return_pct: float | None) -> float | None:
    if peak_return_pct is None or current_return_pct is None:
        return None
    if peak_return_pct <= 0:
        return 0.0
    return max(0.0, ((peak_return_pct - current_return_pct) / peak_return_pct) * 100.0)


def _records_to_frame(records: list[EntryStateSnapshotRecord]) -> pd.DataFrame:
    if not records:
        return pd.DataFrame()
    return pd.DataFrame([asdict(record) for record in records])


def build_state_snapshots_for_entry(
    entry_id: int,
    trigger_price: float,
    stop_price: float,
    bars: pd.DataFrame,
) -> list[EntryStateSnapshotRecord]:
    if bars.empty:
        return []

    risk_distance = trigger_price - stop_price
    bars = bars.copy().reset_index(drop=True)

    peak_high = None
    peak_bar_number = 0
    first_red_after_peak_recorded = False
    days_above_trigger = 0
    stop_hit_to_date = False
    reached_1r_to_date = False if risk_distance > 0 else None
    reached_2r_to_date = False if risk_distance > 0 else None
    snapshots: list[EntryStateSnapshotRecord] = []

    for i, row in bars.iterrows():
        bar_number = i + 1
        open_return_pct = _pct(float(row["open"]), trigger_price)
        high_return_pct = _pct(float(row["high"]), trigger_price)
        low_return_pct = _pct(float(row["low"]), trigger_price)
        close_return_pct = _pct(float(row["close"]), trigger_price)

        if peak_high is None or float(row["high"]) > peak_high:
            peak_high = float(row["high"])
            peak_bar_number = bar_number
            first_red_after_peak_recorded = False

        peak_return_to_date_pct = _pct(float(peak_high), trigger_price)
        drawdown_from_peak_pct = _drawdown_from_peak_pct(peak_return_to_date_pct, close_return_pct)

        if float(row["close"]) > trigger_price:
            days_above_trigger += 1

        if float(row["low"]) <= stop_price:
            stop_hit_to_date = True

        if risk_distance > 0:
            if float(row["high"]) >= trigger_price + risk_distance:
                reached_1r_to_date = True
            if float(row["high"]) >= trigger_price + (2 * risk_distance):
                reached_2r_to_date = True

        red_close = float(row["close"]) < float(row["open"])
        close_below_prior_low = bool(i > 0 and float(row["close"]) < float(bars.iloc[i - 1]["low"]))
        first_red_close_after_peak = False
        if red_close and bar_number > peak_bar_number and not first_red_after_peak_recorded:
            first_red_close_after_peak = True
            first_red_after_peak_recorded = True

        snapshots.append(
            EntryStateSnapshotRecord(
                entry_id=entry_id,
                bar_number=bar_number,
                bar_date=row["date"],
                open_return_pct=open_return_pct,
                high_return_pct=high_return_pct,
                low_return_pct=low_return_pct,
                close_return_pct=close_return_pct,
                peak_return_to_date_pct=peak_return_to_date_pct,
                drawdown_from_peak_pct=drawdown_from_peak_pct,
                days_above_trigger_to_date=days_above_trigger,
                stop_hit_to_date=stop_hit_to_date,
                reached_1r_to_date=reached_1r_to_date,
                reached_2r_to_date=reached_2r_to_date,
                close_below_prior_low=close_below_prior_low,
                red_close=red_close,
                first_red_close_after_peak=first_red_close_after_peak,
            )
        )

    return snapshots


def compute_metrics_for_entry(
    trigger_price: float,
    stop_price: float,
    bars: pd.DataFrame,
    entry_id: int = 0,
    snapshots: list[EntryStateSnapshotRecord] | None = None,
) -> list[MetricRecord]:
    risk_pct = ((trigger_price - stop_price) / trigger_price) * 100 if trigger_price else None
    risk_distance = trigger_price - stop_price
    records: list[MetricRecord] = []

    bars = bars.copy().reset_index(drop=True)
    snapshot_records = snapshots if snapshots is not None else build_state_snapshots_for_entry(entry_id, trigger_price, stop_price, bars)
    snapshot_df = _records_to_frame(snapshot_records)

    if bars.empty:
        for window in FORWARD_WINDOWS:
            records.append(
                MetricRecord(
                    entry_id=entry_id,
                    window_bars=window,
                    risk_pct=risk_pct,
                    peak_return_pct=None,
                    adverse_return_pct=None,
                    close_return_pct=None,
                    stop_hit=None,
                    days_to_peak=None,
                    days_above_trigger=None,
                    giveback_from_peak_pct=None,
                    persistence_until_first_close_below_prior_low=None,
                    persistence_until_first_red_close_after_peak=None,
                    reached_1r=None,
                    reached_2r=None,
                    gave_back_below_half_r_after_1r=None,
                    outcome_bucket=None,
                )
            )
        return records

    ten_bars = bars.iloc[:10]
    ten_snapshots = snapshot_df.iloc[:10]
    peak_return_10 = float(ten_snapshots["high_return_pct"].max()) if not ten_snapshots.empty else None
    close_return_10 = float(ten_snapshots.iloc[-1]["close_return_pct"]) if not ten_snapshots.empty else None
    peak_row_index_10 = int(ten_snapshots["high_return_pct"].idxmax()) if not ten_snapshots.empty else None
    days_to_peak_10 = int(peak_row_index_10 + 1) if peak_row_index_10 is not None else None
    days_above_trigger_10 = int(ten_snapshots.iloc[-1]["days_above_trigger_to_date"]) if not ten_snapshots.empty else None
    giveback_10 = _drawdown_from_peak_pct(peak_return_10, close_return_10)

    close_below_prior_low = None
    first_close_below = ten_snapshots.loc[ten_snapshots["close_below_prior_low"]]
    if not first_close_below.empty:
        close_below_prior_low = int(first_close_below.iloc[0]["bar_number"])

    red_after_peak = None
    first_red_after_peak = ten_snapshots.loc[ten_snapshots["first_red_close_after_peak"]]
    if not first_red_after_peak.empty:
        red_after_peak = int(first_red_after_peak.iloc[0]["bar_number"])

    reached_1r_10 = bool(ten_snapshots.iloc[-1]["reached_1r_to_date"]) if risk_distance > 0 and not ten_snapshots.empty else None
    reached_2r_10 = bool(ten_snapshots.iloc[-1]["reached_2r_to_date"]) if risk_distance > 0 and not ten_snapshots.empty else None

    gave_back_half_after_1r = None
    if risk_distance > 0 and reached_1r_10:
        first_1r_rows = ten_bars.loc[ten_bars["high"] >= trigger_price + risk_distance]
        if not first_1r_rows.empty:
            first_1r_bar = int(first_1r_rows.index[0])
            gave_back_half_after_1r = bool(
                (ten_bars.iloc[first_1r_bar:]["low"] <= trigger_price + (0.5 * risk_distance)).any()
            )

    for window in FORWARD_WINDOWS:
        window_bars = bars.iloc[:window]
        window_snapshots = snapshot_df.iloc[:window]
        if window_bars.empty:
            records.append(
                MetricRecord(
                    entry_id=entry_id,
                    window_bars=window,
                    risk_pct=risk_pct,
                    peak_return_pct=None,
                    adverse_return_pct=None,
                    close_return_pct=None,
                    stop_hit=None,
                    days_to_peak=None,
                    days_above_trigger=None,
                    giveback_from_peak_pct=None,
                    persistence_until_first_close_below_prior_low=None,
                    persistence_until_first_red_close_after_peak=None,
                    reached_1r=None,
                    reached_2r=None,
                    gave_back_below_half_r_after_1r=None,
                    outcome_bucket=None,
                )
            )
            continue

        peak_return_pct = float(window_snapshots["high_return_pct"].max())
        adverse_return_pct = float(window_snapshots["low_return_pct"].min())
        close_return_pct = float(window_snapshots.iloc[-1]["close_return_pct"])
        stop_hit = bool(window_snapshots.iloc[-1]["stop_hit_to_date"])

        outcome_bucket = None
        if window == 10:
            outcome_bucket = classify_outcome_bucket(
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
                entry_id=entry_id,
                window_bars=window,
                risk_pct=risk_pct,
                peak_return_pct=peak_return_pct,
                adverse_return_pct=adverse_return_pct,
                close_return_pct=close_return_pct,
                stop_hit=stop_hit,
                days_to_peak=days_to_peak_10 if window == 10 else None,
                days_above_trigger=days_above_trigger_10 if window == 10 else None,
                giveback_from_peak_pct=giveback_10 if window == 10 else None,
                persistence_until_first_close_below_prior_low=close_below_prior_low if window == 10 else None,
                persistence_until_first_red_close_after_peak=red_after_peak if window == 10 else None,
                reached_1r=reached_1r_10 if window == 10 else None,
                reached_2r=reached_2r_10 if window == 10 else None,
                gave_back_below_half_r_after_1r=gave_back_half_after_1r if window == 10 else None,
                outcome_bucket=outcome_bucket,
            )
        )

    return records


def recompute_all_outcomes(db: Database) -> int:
    repo = PriceRepository(db)
    with db.connect() as conn:
        entries = conn.execute(
            """
            SELECT entry_id, trade_date, ticker, trigger_price, stop_price
            FROM watchlist_entries
            ORDER BY trade_date, entry_id
            """
        ).fetchall()

        conn.execute("DELETE FROM entry_state_snapshots")
        conn.execute("DELETE FROM outcome_metrics")

        total = 0
        for entry_id, trade_date, ticker, trigger_price, stop_price in entries:
            bars = repo.get_prices_for_entry(ticker, trade_date, bars=10)
            snapshots = build_state_snapshots_for_entry(entry_id, trigger_price, stop_price, bars)
            metrics = compute_metrics_for_entry(trigger_price, stop_price, bars, entry_id=entry_id, snapshots=snapshots)

            for snapshot in snapshots:
                conn.execute(
                    """
                    INSERT INTO entry_state_snapshots (
                        entry_id, bar_number, bar_date, open_return_pct, high_return_pct, low_return_pct, close_return_pct,
                        peak_return_to_date_pct, drawdown_from_peak_pct, days_above_trigger_to_date, stop_hit_to_date,
                        reached_1r_to_date, reached_2r_to_date, close_below_prior_low, red_close,
                        first_red_close_after_peak, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                    """,
                    [
                        snapshot.entry_id,
                        snapshot.bar_number,
                        snapshot.bar_date,
                        snapshot.open_return_pct,
                        snapshot.high_return_pct,
                        snapshot.low_return_pct,
                        snapshot.close_return_pct,
                        snapshot.peak_return_to_date_pct,
                        snapshot.drawdown_from_peak_pct,
                        snapshot.days_above_trigger_to_date,
                        snapshot.stop_hit_to_date,
                        snapshot.reached_1r_to_date,
                        snapshot.reached_2r_to_date,
                        snapshot.close_below_prior_low,
                        snapshot.red_close,
                        snapshot.first_red_close_after_peak,
                    ],
                )

            for record in metrics:
                conn.execute(
                    """
                    INSERT INTO outcome_metrics (
                        entry_id, window_bars, risk_pct, peak_return_pct, adverse_return_pct, close_return_pct,
                        stop_hit, days_to_peak, days_above_trigger, giveback_from_peak_pct,
                        persistence_days_to_peak, persistence_days_above_trigger,
                        persistence_until_first_close_below_prior_low, persistence_until_first_red_close_after_peak,
                        reached_1r, reached_2r, gave_back_below_half_r_after_1r, outcome_bucket, computed_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                    """,
                    [
                        record.entry_id,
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
