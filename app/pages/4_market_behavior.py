from __future__ import annotations

import streamlit as st

from src.analytics import market_behavior_windows
from src.config import REGIME_LABELS, SETUP_TYPES
from src.database import get_db
from src.expectations import expectation_snapshot, expectation_summary_text

st.title("Market Behavior & Expectations")
db = st.session_state.get("db") or get_db()

st.subheader("Recent Market Behavior")
windows = market_behavior_windows(db)
for window, df in windows.items():
    st.markdown(f"### Last {window} trading days")
    st.dataframe(df, use_container_width=True)

st.subheader("State-Based Expectation Panel")
setup = st.selectbox("Setup Type", SETUP_TYPES)
regime = st.selectbox("Regime", REGIME_LABELS)
profit_bucket = st.selectbox("Current Open Profit Bucket", ["below_0r", "zero_to_1r", "one_to_2r", "above_2r"])
days_bucket = st.selectbox("Days Since Trigger Bucket", ["day_1", "day_2", "day_3_to_5", "day_6_plus"])

snap = expectation_snapshot(db, setup, regime, profit_bucket, days_bucket)
st.dataframe(snap, use_container_width=True)
if not snap.empty:
    st.info(expectation_summary_text(snap.iloc[0]))
