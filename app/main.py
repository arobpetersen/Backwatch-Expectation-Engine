from __future__ import annotations

import streamlit as st

from src.database import get_db

st.set_page_config(page_title="Backwatch Expectation Engine", layout="wide")

st.title("Backwatch Expectation Engine")
st.caption("Local-first objective research journal for observed setup outcomes.")

db = get_db()
st.session_state["db"] = db

st.markdown(
    """
### Quick Start
1. Go to **Daily Intake** to import watchlist and OHLCV CSV files.
2. Click **Recompute Outcomes** after imports to rebuild outcome metrics and state snapshots.
3. Explore **Outcome Table**, **Setup Analytics**, **Market Behavior**, **State Audit**, and **Validation and Trust** pages.

Assumption: this MVP computes **long-only** outcomes from trigger and stop.
"""
)
