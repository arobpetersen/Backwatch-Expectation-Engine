from __future__ import annotations

import streamlit as st

from src.analytics import get_outcome_table
from src.database import get_db
from src.utils import to_csv_bytes

st.title("Outcome Table")
db = st.session_state.get("db") or get_db()

df = get_outcome_table(db)
st.dataframe(df, use_container_width=True)

st.download_button("Export CSV", data=to_csv_bytes(df), file_name="outcome_table.csv", mime="text/csv")
