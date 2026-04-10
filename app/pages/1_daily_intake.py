from __future__ import annotations

import pandas as pd
import streamlit as st

from src.config import CATALYST_TYPES, REGIME_LABELS, SETUP_TYPES
from src.database import get_db
from src.importers import import_ohlcv_csv, import_watchlist_csv
from src.metrics import recompute_all_outcomes

st.title("Daily Intake")
db = st.session_state.get("db") or get_db()

st.subheader("Watchlist CSV Import")
watchlist_file = st.file_uploader("Upload watchlist CSV", type=["csv"], key="watchlist_upload")
if watchlist_file:
    df = pd.read_csv(watchlist_file)
    res = import_watchlist_csv(db, df, watchlist_file.name)
    if res.ok:
        st.success(f"Imported {res.rows_inserted} watchlist rows")
    else:
        st.error("; ".join(res.errors))

st.subheader("OHLCV CSV Import")
ohlcv_file = st.file_uploader("Upload OHLCV CSV", type=["csv"], key="ohlcv_upload")
if ohlcv_file:
    df = pd.read_csv(ohlcv_file)
    res = import_ohlcv_csv(db, df, ohlcv_file.name)
    if res.ok:
        st.success(f"Imported {res.rows_inserted} OHLCV rows")
    else:
        st.error("; ".join(res.errors))

st.subheader("Manual Entry")
with st.form("manual_entry"):
    c1, c2, c3 = st.columns(3)
    trade_date = c1.date_input("Date")
    ticker = c2.text_input("Ticker").upper()
    theme = c3.text_input("Theme", value="general")
    setup_type = st.selectbox("Setup Type", options=SETUP_TYPES)
    catalyst_type = st.selectbox("Catalyst Type", options=CATALYST_TYPES)
    regime_label = st.selectbox("Regime Label", options=REGIME_LABELS)
    c4, c5 = st.columns(2)
    trigger_price = c4.number_input("Trigger Price", min_value=0.01, step=0.01)
    stop_price = c5.number_input("Stop Price", min_value=0.01, step=0.01)
    notes = st.text_area("Notes")
    submitted = st.form_submit_button("Save Entry")

if submitted:
    row = pd.DataFrame(
        [
            {
                "date": trade_date,
                "ticker": ticker,
                "setup_type": setup_type,
                "catalyst_type": catalyst_type,
                "theme": theme,
                "trigger_price": trigger_price,
                "stop_price": stop_price,
                "regime_label": regime_label,
                "notes": notes,
            }
        ]
    )
    res = import_watchlist_csv(db, row, "manual_entry")
    if res.ok:
        st.success("Manual entry saved")
    else:
        st.error("; ".join(res.errors))

if st.button("Recompute Outcomes"):
    count = recompute_all_outcomes(db)
    st.success(f"Recomputed outcomes for {count} entries")

st.subheader("Recent Entries")
with db.connect() as conn:
    recent = conn.execute("SELECT * FROM watchlist_entries ORDER BY trade_date DESC LIMIT 20").df()
st.dataframe(recent, use_container_width=True)

st.info(
    "Required watchlist columns: date, ticker, setup_type, catalyst_type, theme, trigger_price, stop_price. "
    "Required OHLCV columns: ticker, date, open, high, low, close, volume."
)
