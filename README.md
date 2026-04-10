# Backwatch Expectation Engine (MVP)

Backwatch Expectation Engine is a **local-first trading research tool** that turns your observed backwatch/watchlist into objective forward-outcome statistics.

## What this app does
- Imports daily watchlist observations.
- Imports daily OHLCV history.
- Computes deterministic forward metrics over 1/2/3/5/10 bars.
- Stores deterministic per-bar state snapshots for each entry.
- Supports a small truth-set workflow for hand-checking known examples against the engine.
- Classifies each observation into a simple objective outcome bucket.
- Surfaces grouped setup analytics and recent market behavior.
- Provides a transparent expectation panel conditioned on actual trade state.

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
- `src/expectations.py` state-conditioned expectation queries and audit helpers.
- `src/validation.py` truth-set comparison and audit utilities.
- `src/semantic_definitions.py` explicit semantic rules and sample-quality thresholds.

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

Per-bar state snapshots (`entry_state_snapshots`):
- `bar_number`, `bar_date`
- `open_return_pct`, `high_return_pct`, `low_return_pct`, `close_return_pct`
- `peak_return_to_date_pct`, `drawdown_from_peak_pct`
- `days_above_trigger_to_date`, `stop_hit_to_date`
- `reached_1r_to_date`, `reached_2r_to_date`
- `close_below_prior_low`, `red_close`, `first_red_close_after_peak`

Truth-set cases (`truth_set_cases`):
- `case_id`, `ticker`, `trade_date`
- expected peak day / stop-hit flags / 1R / 2R / outcome bucket
- optional trader notes and trade-character label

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

## Trust and Validation
This app is descriptive, not predictive. It summarizes what historically happened after matching states; it does not forecast what must happen next.

### Truth set
The truth set is a small hand-checked list of trades you know well. Its job is to challenge whether the engine's semantics match how you interpret path, failure, continuation, giveback, and persistence.

Use the template at `data/truth_set/truth_set_template.csv`. Blank expectation fields are allowed, so a case can validate only the fields you care about.

Recommended workflow for validating 5 known trades:
1. Recompute outcomes after importing watchlist rows and OHLCV.
2. Fill five rows in the truth-set template with the known trade dates and the expectations you trust most.
3. Upload the truth-set CSV on the Validation and Trust page.
4. Review pass/fail mismatches and inspect any disputed trades in the single-entry path audit.
5. Decide whether the disagreement is bad data, a semantic mismatch, or a definition you want to keep as-is.

### Sample quality labels
- `very_thin_sample`: fewer than 10 observations
- `limited_sample`: 10 to 24 observations
- `usable_sample`: 25 or more observations

These labels appear in the expectation panel and grouped analytics so thin samples are visible before you rely on them.

### Semantic definitions
- `stop_hit`: true as soon as any forward daily bar prints `low <= stop_price`. Daily bars do not resolve same-bar path ambiguity, so this is intentionally conservative.
- `days_to_peak`: earliest forward bar whose intrabar high matches the maximum 10-bar high. Tied peaks use the earliest tied bar.
- `higher_high_after_state`: true when a later intrabar high exceeds the best intrabar high already achieved by the current state.
- `drawdown_from_state`: the worst future intrabar low measured from the current state's open return, not from future closes.
- `giveback_from_peak_pct`: percent retracement from the best 10-bar intrabar return to the 10-bar close return.
- `first_red_close_after_peak`: first post-peak bar whose close is below its open; if a new peak forms later, the marker resets to that new peak.
- `outcome_bucket`: determined from the 10-bar metric rules in the engine and shown on the Validation and Trust page in plain text.
- `expectation_bucketing`: conditioned by `setup_type`, `regime_label`, bar-number bucket, and current open-profit bucket in R.

### Daily-bar path limitations
- Intraday order is unknown, so same-bar stop-versus-target ambiguity cannot be resolved.
- State transitions are modeled only from daily OHLCV, not intraday tape.
- Partial future history is surfaced explicitly when fewer than 10 forward bars exist.
- Hand-checked truth sets remain important because semantic trust depends on trader interpretation, not only technical correctness.

## Assumptions and limitations
- Long setups only in MVP.
- Daily OHLCV only (no intraday).
- Expectation outputs remain descriptive summaries of what happened next from matching historical states.
- No transaction cost/slippage modeling.
- This pass assumes daily-bar semantics should favor auditability and conservative stop detection over intraday path inference.

## Suggested v2 priorities
1. Richer state diagnostics and side-by-side state comparisons.
2. Short-side support.
3. Alternate stop models (e.g., ATR or trailing).
4. Richer recent-vs-all-time comparisons.
5. Editable taxonomy management page.
6. Additional persistence diagnostics and charts.
