from __future__ import annotations

import pandas as pd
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
bar_number_bucket = st.selectbox("Bar Number Bucket", ["day_1", "day_2", "day_3_to_5", "day_6_plus"])

snap = expectation_snapshot(db, setup, regime, profit_bucket, bar_number_bucket)
st.dataframe(snap, use_container_width=True)
if not snap.empty:
    st.caption(
        "Sample quality labels: very_thin_sample < 10, limited_sample 10-24, usable_sample 25+. "
        "Partial future data means some matched entries had fewer than 10 forward bars available."
    )
    st.info(expectation_summary_text(snap.iloc[0]))
    recent_observations = snap.iloc[0]["recent_observations"]
    st.write(f"Recent observations: {0 if pd.isna(recent_observations) else int(recent_observations)}")
    st.write(str(snap.iloc[0]["sample_quality_note"]))
    st.write(f"Future-data completeness: {snap.iloc[0]['partial_future_data_label']}")
