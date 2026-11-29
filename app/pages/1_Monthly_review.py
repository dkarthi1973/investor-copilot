"""Monthly review: the dashboard version of the /investor-report workflow (same LangGraph pipeline)."""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from investor import db  # noqa: E402
from investor.config import settings  # noqa: E402
from investor.graph import run as run_graph  # noqa: E402

st.set_page_config(page_title="Monthly review", page_icon="🗓️", layout="wide")
st.title("🗓️ Monthly review")

holdings, sid = db.load_holdings()
if not holdings:
    st.info("No holdings loaded yet. Upload your file on the main dashboard page first.")
    st.stop()

history = db.snapshot_history()
latest = next(h for h in history if h["id"] == sid)

st.subheader("Step 1: check the holdings being reviewed")
st.write(f"Snapshot **#{sid}**, loaded {latest['created_at'].replace('T', ' ')} from "
         f"`{Path(latest['source_file']).name}`.")
st.caption("For a newer month, first upload the new file on the main dashboard page and click "
           "'Load as new snapshot'.")

st.subheader("Step 2: run the review")
offline = st.toggle("Offline (skip Screener / AMFI)", value=False,
                    help="Faster, but the report will have no fundamentals, NAV or fund returns.")
use_llm = st.toggle(f"LLM narrative ({settings.claude_model})", value=False,
                    help="Sends holding names, values and flags to the Anthropic API (billed per use).")
st.caption("Running writes a new Markdown, HTML and Excel report to data/output. "
           "Fund data and fundamentals saved within the cache period are reused.")

if st.button("Run monthly review", type="primary"):
    try:
        with st.spinner("Fetching data, applying rules, writing reports…"):
            state = run_graph(None, offline=offline, use_llm=use_llm)
        st.session_state["review"] = {"res": state["result"], "outputs": state["outputs"],
                                      "snapshot": state["snapshot_id"], "offline": offline}
    except Exception as e:
        st.error(f"Review failed ({type(e).__name__}): {e}")

review = st.session_state.get("review")
if review and review["snapshot"] == sid:
    res, s = review["res"], review["res"].summary

    st.subheader("Step 3: bottom line")
    c1, c2, c3 = st.columns(3)
    c1.metric("Current value", f"₹{s.current_value/1e5:,.2f} L")
    c2.metric("Invested", f"₹{s.invested/1e5:,.2f} L")
    c3.metric("Unrealised P&L", f"₹{s.pnl/1e5:,.2f} L", f"{s.pnl_pct:+.2f}%")

    st.subheader("Step 4: flags to act on first")
    urgent = [f for f in res.flags if f.severity in ("HIGH", "MEDIUM")]
    for f in urgent[:3]:
        st.markdown(f"**{f.severity} · {f.code}**: {f.message}")
        st.caption(f"Evaluate: {f.action}")
    st.caption(f"First 3 of {len(urgent)} HIGH/MEDIUM flags, in severity order. They are not ranked by "
               "rupee impact. See the 'Flags & actions' tab or the report for the full list.")
    if res.narrative:
        with st.expander("Narrative", expanded=True):
            st.markdown(res.narrative)

    st.subheader("Step 5: data gaps")
    if review["offline"]:
        st.warning("Offline run: fundamentals, NAV and fund returns were not loaded.")
    else:
        names = {h["isin"]: h["name"] for h in res.holdings}
        gaps = [{"holding": names.get(i, i), "gap": f"fundamentals: {f.error}"}
                for i, f in res.fundamentals.items() if f.error]
        gaps += [{"holding": names.get(i, i), "gap": f"fund data: {m.error}"}
                 for i, m in res.mf_metrics.items() if m.error]
        gaps += [{"holding": names.get(i, i), "gap": "expense ratio not filled"}
                 for i, m in res.mf_metrics.items() if m.expense_ratio is None]
        if gaps:
            st.dataframe(pd.DataFrame(gaps), hide_index=True, width="stretch")
        else:
            st.success("No fetch errors or missing expense ratios.")

    st.subheader("Step 6: download the reports")
    for kind, path in review["outputs"].items():
        p = Path(path)
        if p.exists():
            st.download_button(f"Download {kind}: {p.name}", p.read_bytes(), file_name=p.name, key=kind)

st.subheader("Snapshot history")
st.dataframe(
    pd.DataFrame(history)[["id", "created_at", "source_file", "invested", "current_value"]]
    .assign(source_file=lambda d: d.source_file.map(lambda x: Path(x).name))
    .sort_values("id", ascending=False),
    column_config={"id": "Snapshot", "created_at": "Loaded at", "source_file": "File",
                   "invested": st.column_config.NumberColumn("Invested ₹", format="%.2f"),
                   "current_value": st.column_config.NumberColumn("Current value ₹", format="%.2f")},
    hide_index=True, width="stretch")
st.caption("A change between snapshots includes new money added and money withdrawn, not only market movement.")
st.caption("Educational analysis, not investment advice.")
