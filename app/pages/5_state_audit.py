from __future__ import annotations

import streamlit as st

from src.database import get_db
from src.expectations import get_state_audit_entry, list_entries_for_audit

st.title("State Audit")
st.caption("Manual QA view for inspecting one entry's forward-bar state calculations.")

db = st.session_state.get("db") or get_db()
entries = list_entries_for_audit(db)

if entries.empty:
    st.info("No entries available yet. Import watchlist rows and recompute outcomes first.")
else:
    labels = entries.apply(
        lambda row: f"{row['trade_date']} | {row['ticker']} | {row['setup_type']} | entry_id={row['entry_id']}",
        axis=1,
    ).tolist()
    entry_map = dict(zip(labels, entries["entry_id"].tolist()))
    selected_label = st.selectbox("Select entry", labels)
    selected_entry_id = int(entry_map[selected_label])

    entry_df, snapshots_df = get_state_audit_entry(db, selected_entry_id)

    if entry_df.empty:
        st.warning("Selected entry could not be loaded.")
    else:
        st.subheader("Entry Summary")
        st.dataframe(entry_df, use_container_width=True)

        st.subheader("Forward State Snapshots")
        st.dataframe(snapshots_df, use_container_width=True)

        if not snapshots_df.empty:
            peak_rows = snapshots_df.loc[
                snapshots_df["high_return_pct"] == snapshots_df["high_return_pct"].max(), ["bar_number", "bar_date"]
            ]
            peak_day_text = "unknown"
            if not peak_rows.empty:
                peak_day = peak_rows.iloc[0]
                peak_day_text = f"bar {int(peak_day['bar_number'])} on {peak_day['bar_date']}"

            st.subheader("QA Checks")
            st.write(f"Peak day: {peak_day_text}")
            st.write(f"Stop hit to date: {bool(snapshots_df['stop_hit_to_date'].iloc[-1])}")
            st.write(
                "Giveback status from final state: "
                f"{float(snapshots_df['drawdown_from_peak_pct'].iloc[-1]):.2f}% from peak"
            )
            st.write(
                "Current bucket classification: "
                f"{snapshots_df['bar_number_bucket'].iloc[-1]} / {snapshots_df['open_profit_bucket'].iloc[-1]}"
            )
