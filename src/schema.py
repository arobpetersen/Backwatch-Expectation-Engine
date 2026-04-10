SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS watchlist_entries (
    entry_id BIGINT PRIMARY KEY,
    trade_date DATE NOT NULL,
    ticker VARCHAR NOT NULL,
    setup_type VARCHAR NOT NULL,
    catalyst_type VARCHAR NOT NULL,
    theme VARCHAR NOT NULL,
    trigger_price DOUBLE NOT NULL,
    stop_price DOUBLE NOT NULL,
    regime_label VARCHAR DEFAULT 'unknown',
    relative_volume_bucket VARCHAR,
    atr_at_setup DOUBLE,
    market_cap_bucket VARCHAR,
    notes VARCHAR,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(trade_date, ticker, setup_type, catalyst_type, trigger_price)
);

CREATE SEQUENCE IF NOT EXISTS watchlist_entry_seq START 1;

CREATE TABLE IF NOT EXISTS price_history (
    ticker VARCHAR NOT NULL,
    date DATE NOT NULL,
    open DOUBLE NOT NULL,
    high DOUBLE NOT NULL,
    low DOUBLE NOT NULL,
    close DOUBLE NOT NULL,
    volume BIGINT NOT NULL,
    source VARCHAR DEFAULT 'csv',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (ticker, date)
);

CREATE TABLE IF NOT EXISTS outcome_metrics (
    entry_id BIGINT NOT NULL,
    window_bars INTEGER NOT NULL,
    risk_pct DOUBLE,
    peak_return_pct DOUBLE,
    adverse_return_pct DOUBLE,
    close_return_pct DOUBLE,
    stop_hit BOOLEAN,
    days_to_peak INTEGER,
    days_above_trigger INTEGER,
    giveback_from_peak_pct DOUBLE,
    persistence_days_to_peak INTEGER,
    persistence_days_above_trigger INTEGER,
    persistence_until_first_close_below_prior_low INTEGER,
    persistence_until_first_red_close_after_peak INTEGER,
    reached_1r BOOLEAN,
    reached_2r BOOLEAN,
    gave_back_below_half_r_after_1r BOOLEAN,
    outcome_bucket VARCHAR,
    computed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (entry_id, window_bars),
    FOREIGN KEY (entry_id) REFERENCES watchlist_entries(entry_id)
);

CREATE TABLE IF NOT EXISTS entry_state_snapshots (
    entry_id BIGINT NOT NULL,
    bar_number INTEGER NOT NULL,
    bar_date DATE NOT NULL,
    open_return_pct DOUBLE,
    high_return_pct DOUBLE,
    low_return_pct DOUBLE,
    close_return_pct DOUBLE,
    peak_return_to_date_pct DOUBLE,
    drawdown_from_peak_pct DOUBLE,
    days_above_trigger_to_date INTEGER,
    stop_hit_to_date BOOLEAN,
    reached_1r_to_date BOOLEAN,
    reached_2r_to_date BOOLEAN,
    close_below_prior_low BOOLEAN,
    red_close BOOLEAN,
    first_red_close_after_peak BOOLEAN,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (entry_id, bar_number),
    FOREIGN KEY (entry_id) REFERENCES watchlist_entries(entry_id)
);

CREATE TABLE IF NOT EXISTS truth_set_cases (
    case_id VARCHAR PRIMARY KEY,
    ticker VARCHAR NOT NULL,
    trade_date DATE NOT NULL,
    expected_peak_day INTEGER,
    expected_stop_hit_within_3d BOOLEAN,
    expected_stop_hit_within_5d BOOLEAN,
    expected_reached_1r BOOLEAN,
    expected_reached_2r BOOLEAN,
    expected_outcome_bucket VARCHAR,
    expected_trade_character VARCHAR,
    notes VARCHAR,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS app_lookup_values (
    lookup_type VARCHAR NOT NULL,
    lookup_value VARCHAR NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (lookup_type, lookup_value)
);

CREATE TABLE IF NOT EXISTS import_log (
    import_id BIGINT PRIMARY KEY,
    import_type VARCHAR NOT NULL,
    file_name VARCHAR,
    rows_received INTEGER,
    rows_inserted INTEGER,
    rows_failed INTEGER,
    imported_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE SEQUENCE IF NOT EXISTS import_log_seq START 1;
"""
