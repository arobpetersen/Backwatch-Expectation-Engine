# Backwatch Expectation Engine (MVP)

Backwatch Expectation Engine is a **local-first trading research tool** that turns your observed backwatch/watchlist into objective forward-outcome statistics.

## What this app does
- Imports daily watchlist observations.
- Imports daily OHLCV history.
- Computes deterministic forward metrics over 1/2/3/5/10 bars.
- Classifies each observation into a simple objective outcome bucket.
- Surfaces grouped setup analytics and recent market behavior.
- Provides a transparent expectation panel conditioned on state-like filters.

## What this app does NOT do
- No broker integration.
- No live execution.
- No ML prediction.
- No strategy optimization or parameter search.
- No cloud/auth stack (single-user local MVP).

## Architecture
- `app/` Streamlit UI.
- `src/database.py` DB initialization and lookup seeding.
- `src/schema.py` idempotent schema SQL.
- `src/validators.py` CSV normalization and validation.
- `src/importers.py` watchlist and OHLCV import with upsert behavior.
- `src/price_repository.py` price access abstraction.
- `src/metrics.py` calculation engine and recompute orchestration.
- `src/outcome_buckets.py` centralized bucket definitions.
- `src/analytics.py` grouped analytics and outcome table queries.
- `src/expectations.py` simple state-conditioned expectation snapshot.

## Setup
1. Python 3.11+
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Run app:
   ```bash
   streamlit run app/main.py
   ```

## CSV formats
### Watchlist required
- `date`
- `ticker`
- `setup_type`
- `catalyst_type`
- `theme`
- `trigger_price`
- `stop_price`

Optional:
- `regime_label`, `relative_volume_bucket`, `atr_at_setup`, `market_cap_bucket`, `notes`

### OHLCV required
- `ticker`, `date`, `open`, `high`, `low`, `close`, `volume`

Templates and sample data are under `data/samples/`.

## Taxonomy (centralized in `src/config.py`)
- Setup types: earnings_continuation, catalyst_continuation, gap_and_go, first_pullback, range_breakout, multi_day_momentum, sympathy_move, reversal_attempt.
- Catalyst types: earnings, guidance, news, contract, sector_sympathy, macro, technical_only, unknown.
- Regime labels: trend_supportive, mixed, choppy_fast, unknown.

## Metric definitions (long-only MVP)
Risk percent:
- `risk_pct = (trigger_price - stop_price) / trigger_price * 100`

Forward windows (1/2/3/5/10):
- `peak_return_pct`
- `adverse_return_pct`
- `close_return_pct`
- `stop_hit`

10-bar persistence:
- `days_to_peak`
- `days_above_trigger`
- `giveback_from_peak_pct`
- `persistence_until_first_close_below_prior_low`
- `persistence_until_first_red_close_after_peak`
- `reached_1r`, `reached_2r`
- `gave_back_below_half_r_after_1r`

Missing forward bars are left as NULL metrics (explicitly incomplete data).

## Outcome buckets
Defined in `src/outcome_buckets.py` using objective rule checks:
- `immediate_failure`
- `quick_fail`
- `quick_scalp`
- `two_to_three_day_burst`
- `sustained_multi_day`
- `grinder`
- `stalled_winner`

## Running tests
```bash
pytest -q
```

## Assumptions and limitations
- Long setups only in MVP.
- Daily OHLCV only (no intraday).
- Expectation panel uses simple bucketed state proxy from stored outcomes.
- No transaction cost/slippage modeling.

## Suggested v2 priorities
1. True state-transition expectation calculations from day-N snapshots.
2. Short-side support.
3. Alternate stop models (e.g., ATR or trailing).
4. Richer recent-vs-all-time comparisons.
5. Editable taxonomy management page.
6. Additional persistence diagnostics and charts.
