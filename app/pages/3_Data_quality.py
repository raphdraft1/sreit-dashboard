"""Pipeline health and data quality issues."""
import json

import streamlit as st

from data import last_run, query, sgs_source

st.set_page_config(page_title="Data quality", page_icon=":office:", layout="wide")
st.title("Data quality and pipeline runs")

run = last_run()
if run is None:
    st.info("No pipeline run recorded yet.")
    st.stop()
summary = json.loads(run["summary"] or "{}")
c1, c2, c3 = st.columns(3)
c1.metric("Last run status", run["status"])
c2.metric("Warnings", summary.get("dq_warnings", 0))
c3.metric("Errors", summary.get("dq_errors", 0))
label = {"mas_daily": "MAS daily benchmark yields"}
st.caption(f"Run {run['run_id']} finished {run['finished_at']} UTC. "
           f"10-year SGS source in use: {label.get(sgs_source(), sgs_source())}.")

st.subheader("Sources in the last run")
st.dataframe(query("SELECT source, ok, rows, message FROM source_status WHERE run_id = ? ORDER BY ok, source",
                   (run["run_id"],)), hide_index=True, use_container_width=True)

st.subheader("Data quality issues in the last run")
issues = query("SELECT severity, check_name, ticker, date, message FROM dq_issues WHERE run_id = ? "
               "ORDER BY severity, check_name, ticker", (run["run_id"],))
if issues.empty:
    st.success("No issues found.")
else:
    st.dataframe(issues, hide_index=True, use_container_width=True)

st.subheader("Recent runs")
st.dataframe(query("SELECT run_id, started_at, finished_at, status FROM pipeline_runs "
                   "ORDER BY started_at DESC LIMIT 30"), hide_index=True, use_container_width=True)
