from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

from src.database import get_db
from src.expectations import list_entries_for_audit
from src.importers import import_truth_set_csv
from src.semantic_definitions import SEMANTIC_DEFINITIONS
from src.utils import to_csv_bytes
from src.validation import compare_truth_set_cases, definition_rows, get_truth_set_cases, get_validation_audit_entry, partial_data_status

st.title("Validation and Trust")
st.caption("Truth-set checks, path audit, and explicit rule definitions for the current descriptive engine.")

db = st.session_state.get("db") or get_db()

st.subheader("Truth-Set Workflow")
template_path = Path("data") / "truth_set" / "truth_set_template.csv"
if template_path.exists():
    template_df = pd.read_csv(template_path)
    st.download_button(
        "Download Truth-Set Template",
        data=to_csv_bytes(template_df),
        file_name="truth_set_template.csv",
        mime="text/csv",
    )

truth_set_file = st.file_uploader("Upload truth-set CSV", type=["csv"], key="truth_set_upload")
if truth_set_file:
    upload_df = pd.read_csv(truth_set_file)
    result = import_truth_set_csv(db, upload_df, truth_set_file.name)
    if result.ok:
        st.success(f"Imported {result.rows_inserted} truth-set rows")
    else:
        st.error("; ".join(result.errors))

truth_df = get_truth_set_cases(db)
comparison_df = compare_truth_set_cases(db)

if truth_df.empty:
    st.info("No truth-set cases loaded yet. Add 15-25 hand-checked examples to validate the semantics you care about.")
else:
    st.markdown("### Loaded Truth-Set Cases")
    st.dataframe(truth_df, use_container_width=True)

    st.markdown("### Truth-Set Comparison")
    st.dataframe(comparison_df, use_container_width=True)
    if not comparison_df.empty:
        st.write(f"Cases compared: {len(comparison_df)}")
        st.write(f"Cases passing all checked fields: {int((comparison_df['validation_status'] == 'pass').sum())}")
        st.write(f"Cases with mismatches: {int((comparison_df['validation_status'] == 'fail').sum())}")
        st.write(f"Cases missing a matching entry: {int((comparison_df['validation_status'] == 'missing_entry').sum())}")

st.subheader("Single-Entry Path Audit")
entries = list_entries_for_audit(db)
if entries.empty:
    st.info("No entries available yet. Import watchlist rows and recompute outcomes first.")
else:
    labels = entries.apply(
        lambda row: f"{row['trade_date']} | {row['ticker']} | {row['setup_type']} | entry_id={row['entry_id']}",
        axis=1,
    ).tolist()
    entry_map = dict(zip(labels, entries["entry_id"].tolist()))
    selected_label = st.selectbox("Select entry for audit", labels)
    selected_entry_id = int(entry_map[selected_label])

    entry_df, audit_df = get_validation_audit_entry(db, selected_entry_id)
    if entry_df.empty:
        st.warning("Selected entry could not be loaded.")
    else:
        st.dataframe(entry_df, use_container_width=True)
        if not audit_df.empty:
            st.write(f"Future-data status: {partial_data_status(audit_df)}")
        st.dataframe(audit_df, use_container_width=True)

st.subheader("Definition Visibility")
for _, row in definition_rows().iterrows():
    with st.expander(str(row["definition"])):
        st.write(str(row["rule"]))
