from __future__ import annotations

import plotly.express as px
import streamlit as st

from src.analytics import grouped_setup_analytics
from src.database import get_db

st.title("Setup Analytics")
db = st.session_state.get("db") or get_db()

group_by = st.selectbox("Group by", ["setup_type", "catalyst_type", "regime_label", "theme"])
df = grouped_setup_analytics(db, group_by)
st.dataframe(df, use_container_width=True)

if not df.empty:
    st.caption("Sample quality labels: very_thin_sample < 10, limited_sample 10-24, usable_sample 25+.")
    fig = px.bar(df, x="grp", y="median_peak_return", title=f"Median Peak Return by {group_by}")
    st.plotly_chart(fig, use_container_width=True)
