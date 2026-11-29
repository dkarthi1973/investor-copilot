"""Dashboard page. Opened through the router: streamlit run app/streamlit_app.py"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from investor import db  # noqa: E402
from investor.analytics import analyse  # noqa: E402
from investor.cli import _cached_fundamentals, _cached_mf  # noqa: E402
from investor.config import ROOT, rules, settings  # noqa: E402
from investor.graph import run as run_graph  # noqa: E402
from investor.ingest import load_workbook, save_upload  # noqa: E402
from investor.llm import ask_claude  # noqa: E402
from investor.mf_nav import fund_metrics  # noqa: E402
from investor.screener import ScreenerClient  # noqa: E402
from investor.screens import attractive_by_sector, best_worst, sector_drilldown, sector_totals  # noqa: E402

st.set_page_config(page_title="Investor Copilot", page_icon="📊", layout="wide")
st.title("📊 Investor Copilot: ICICI stocks + Zerodha MFs")


def missing_data(holdings):
    """Holdings with no saved Screener / fund data from the last 7 days."""
    kind = {"EQUITY": "fundamentals", "MF": "mf"}
    return [h for h in holdings if not db.cache_get(kind[h.asset_class], h.isin, ttl_hours=24 * 7)]


def sector_table(res):
    """Sector totals; clicking a sector opens or closes its stocks inside the same table."""
    open_sectors = st.session_state.setdefault("open_sectors", set())
    version = st.session_state.setdefault("sector_table_version", 0)
    names = [r["sector"] for r in sector_totals(res)[:-1]]
    left, right, _ = st.columns([1, 1, 6])
    if left.button("Expand all"):
        open_sectors.update(names)
    if right.button("Collapse all"):
        open_sectors.clear()

    rows = sector_drilldown(res, open_sectors)
    frame = pd.DataFrame(rows).drop(columns="toggle").astype(
        {"stocks": "Int64", "in_profit": "Int64", "in_loss": "Int64", "pe": "float64"})
    money = {k: st.column_config.NumberColumn(label, format="%.2f") for k, label in {
        "invested": "Invested ₹", "current_value": "Current value ₹", "gains": "Gains ₹",
        "losses": "Losses ₹", "pnl": "Net unrealised ₹", "pnl_pct": "Net %",
        "weight_pct": "% of stock value"}.items()}
    # a new key after each click clears the selection, so the same sector can be clicked again to close it
    picked = st.dataframe(frame, hide_index=True, width="stretch", height=35 * (len(frame) + 1) + 3,
                          key=f"sector_table_{version}", on_select="rerun", selection_mode="single-cell",
                          column_config={"sector": "Sector / stock", "stocks": "Stocks", "in_profit": "In profit",
                                         "in_loss": "In loss",
                                         "pe": st.column_config.NumberColumn("PE (sector row: median)", format="%.1f"),
                                         **money})
    if cells := picked.selection.cells:
        if sector := rows[cells[0][0]]["toggle"]:
            open_sectors.symmetric_difference_update({sector})
            st.session_state["sector_table_version"] = version + 1
            st.rerun()


def fetch_missing(holdings):
    """Fetch only what is missing. Each result is saved at once, so an interrupted run resumes."""
    todo = missing_data(holdings)
    if not todo:
        return
    client, failed = ScreenerClient(), []
    bar = st.progress(0.0, text=f"Fetching data for {len(todo)} holdings…")
    for i, h in enumerate(todo, 1):
        bar.progress((i - 1) / len(todo), text=f"{i} of {len(todo)}: {h.name}")
        r = (client.fundamentals(h.isin, h.name, h.symbol) if h.asset_class == "EQUITY"
             else fund_metrics(h.isin))
        if r.error:
            failed.append(f"{h.name}: {r.error}")
    bar.empty()
    st.session_state["fetch_failed"] = failed


with st.sidebar:
    offline = st.toggle("Offline (skip Screener / AMFI)", value=False)
    up = st.file_uploader("Consolidated holdings (.xlsx / .csv)", type=["xlsx", "csv"])
    if up and st.button("Load as new snapshot", type="primary"):
        dest = save_upload(ROOT / "data" / "input", up.name, up.getvalue())     # never overwrites
        loaded = load_workbook(dest)
        sid = db.save_snapshot(loaded, str(dest))
        for key in ("res", "outputs", "answers", "review", "fetch_failed"):   # drop the previous file's results
            st.session_state.pop(key, None)
        st.success(f"Snapshot #{sid} saved from {dest.name}")
        if not offline:
            fetch_missing(loaded)
    st.divider()
    use_llm = st.toggle(f"LLM narrative ({settings.claude_model})", value=True,
                        help="Sends holding names, values and flags to the Anthropic API (billed per use).")
    go = st.button("Run full analysis")

if go:
    with st.spinner("Fetching fundamentals, NAV history, scoring…"):
        state = run_graph(None, offline=offline, use_llm=use_llm)
    st.session_state["res"] = state["result"]
    st.session_state["res_sid"] = state["snapshot_id"]
    st.session_state["outputs"] = state["outputs"]

holdings, sid = db.load_holdings()
if not holdings:
    st.info("Upload your holdings file in the sidebar to begin.")
    st.stop()
# Before "Run full analysis", show whatever the CLI has already cached (no network calls)
if st.session_state.get("res_sid") != sid:          # a newer snapshot exists: discard the old run
    st.session_state.pop("res", None)
    st.session_state.pop("outputs", None)
if pending := missing_data(holdings):
    st.warning(f"{len(pending)} of {len(holdings)} holdings have no saved data yet, so some columns are blank. "
               "Fetching takes a few seconds per stock.")
    if st.button("Fetch missing data", disabled=offline):
        fetch_missing(holdings)
        st.session_state.pop("res", None)
        st.rerun()
if failed := st.session_state.get("fetch_failed"):
    with st.expander(f"{len(failed)} holdings could not be fetched"):
        st.write("\n".join(f"- {x}" for x in failed))
res = st.session_state.get("res") or analyse(holdings, _cached_fundamentals(holdings), _cached_mf(holdings))
s = res.summary

c1, c2, c3, c4 = st.columns(4)
c1.metric("Current value", f"₹{s.current_value/1e5:,.2f} L")
c2.metric("Invested", f"₹{s.invested/1e5:,.2f} L")
c3.metric("Unrealised P&L", f"₹{s.pnl/1e5:,.2f} L", f"{s.pnl_pct:+.2f}%")
c4.metric("Holdings", f"{s.n_stocks} stocks · {s.n_funds} funds")

tab_over, tab_flags, tab_eq, tab_mf, tab_ask = st.tabs(
    ["Overview", "Flags & actions", "Stocks (ICICI)", "Mutual funds (Zerodha)", "Ask"])

with tab_over:
    a, b = st.columns(2)
    a.subheader("MF buckets (% of MF)")
    a.bar_chart(pd.Series(s.mf_buckets, name="%"), horizontal=True)
    b.subheader("Asset split")
    b.bar_chart(pd.Series(s.allocation, name="%"), horizontal=True)
    st.subheader("Top holdings")
    st.dataframe(pd.DataFrame(s.top_holdings), hide_index=True, width='stretch')
    if res.narrative:
        st.subheader("Analyst narrative")
        st.markdown(res.narrative)

with tab_flags:
    sev_icon = {"HIGH": "🔴", "MEDIUM": "🟠", "LOW": "🔵", "INFO": "⚪"}
    for f in res.flags:
        with st.expander(f"{sev_icon[f.severity]} {f.code}: {f.message[:110]}"):
            st.write(f.message)
            st.caption(f"Suggested: {f.action}")

with tab_eq:
    df = pd.DataFrame([h for h in res.holdings if h["asset_class"] == "EQUITY"])
    if res.fundamentals:
        fd = pd.DataFrame([f.model_dump(mode="json") for f in res.fundamentals.values()])
        df = df.merge(fd[["isin", "industry", "pe", "peg", "roe", "roce", "book_value", "eps", "promoter_holding", "price_to_book"]],
                      on="isin", how="left")
    sc = pd.DataFrame([x.model_dump() for x in res.stock_scores])[["isin", "label", "score"]]
    df = df.merge(sc, on="isin", how="left")
    st.dataframe(df.drop(columns=["asset_class", "source"]), hide_index=True, width='stretch')
    if sector_totals(res):
        st.subheader("Sector-wise invested and gain / loss")
        st.fragment(sector_table)(res)                      # a click redraws only this table
        st.caption("Click any cell in a sector row (▸) to show its stocks; click it again (▾) to hide them. "
                   "Sorting by a column mixes stock rows with sector rows.")
        st.caption("All gains and losses here are unrealised (on shares still held). Realised profit is not "
                   "available: the holdings file has no sale transactions.")

    if not res.fundamentals:
        st.caption("Fundamentals not loaded. Run the full analysis with Offline off.")
    else:
        limits = rules()["stock_screens"]
        screen_cols = {"list": "List", "rank": "#", "sector": "Sector", "name": "Stock", "score": "Score",
                       "label": "Label", "pe": "PE", "sector_median_pe": "Sector median PE", "peg": "PEG",
                       "roe": "ROE %", "roce": "ROCE %", "pnl_pct": "P&L %", "current_value": "Value ₹"}

        st.subheader("Best and worst by fundamentals score")
        if ranked := best_worst(res):
            st.dataframe(pd.DataFrame(ranked), column_config=screen_cols, hide_index=True, width="stretch",
                         height=35 * (len(ranked) + 1) + 3)
        st.caption(f"Top and bottom {limits['best_worst_n']} scores among your stocks. Stocks without enough data "
                   "are left out. The score uses ratios only, not price trend or news.")

        st.subheader("Attractive PE and PEG by sector")
        if picks := attractive_by_sector(res):
            order = ["sector", "name", "pe", "sector_median_pe", "peg", "score", "label", "roe", "roce",
                     "pnl_pct", "current_value"]
            st.dataframe(pd.DataFrame(picks)[order], column_config=screen_cols, hide_index=True, width="stretch",
                         height=35 * (len(picks) + 1) + 3)
        else:
            st.info("No stock passes the screen.")
        st.caption(f"Up to {limits['per_sector']} per sector: PEG above 0 and at most {limits['max_peg']}, PE at most "
                   f"{limits['pe_vs_sector_median']} × the median PE of your stocks in that sector, score at least "
                   f"{limits['min_score']}. Sectors with fewer than {limits['min_sector_stocks']} stocks with a PE "
                   "are skipped. A low PE or PEG can reflect one-off profits or real risk. This is a screen of what "
                   "you hold, to evaluate, not a buy list. Limits: config/rules.yaml.")
        st.caption("Educational analysis, not investment advice.")

with tab_mf:
    df = pd.DataFrame([h for h in res.holdings if h["asset_class"] == "MF"])
    mf_cols = {"nav": "NAV", "nav_date": "NAV date", "expense_ratio": "Expense %", "expense_as_of": "Expense as of",
               "ret_1y": "1y %", "cagr_3y": "3y CAGR %", "cagr_5y": "5y CAGR %", "max_drawdown_3y": "Max DD 3y %",
               "roll_1y": "1y rolling %", "roll_3y": "3y rolling %", "roll_5y": "5y rolling %"}
    if res.mf_metrics:
        mm = pd.DataFrame([m.model_dump() for m in res.mf_metrics.values()])
        df = df.merge(mm[["isin", *mf_cols]], on="isin", how="left")
    # NAV and expense ratio sit next to the fund name so they are visible without scrolling
    first = [c for c in ["name", *mf_cols, "bucket", "current_value", "weight_pct", "pnl_pct"] if c in df]
    df = df[first + [c for c in df if c not in first]]
    st.dataframe(df.drop(columns=["asset_class", "source", "symbol"]), column_config=mf_cols,
                 hide_index=True, width='stretch', height=35 * (len(df) + 1) + 3)   # every fund, no inner scroll
    if not any(m.nav for m in res.mf_metrics.values()):
        st.caption("NAV and returns not loaded. Run `python -m investor.cli mf`, or the full analysis with Offline off.")
    st.caption("Expense % is hand-filled in config/mf_manual.yaml (blank = not filled). "
               "Check the comments there for each figure's source and basis.")

with tab_ask:
    q = st.text_input("Ask about your portfolio (answered by Claude from computed facts only)")
    st.caption("Your question, holding names, values and flags are sent to the Anthropic API.")
    if q:
        facts = json.dumps({"summary": s.model_dump(mode="json"),
                            "flags": [f.model_dump() for f in res.flags],
                            "holdings": [{k: h[k] for k in ("name", "asset_class", "bucket", "current_value", "pnl_pct", "weight_pct")}
                                         for h in res.holdings]}, ensure_ascii=False)
        prompt = f"FACTS:\n{facts}\n\nQUESTION: {q}"
        answers = st.session_state.setdefault("answers", {})      # no repeat API call on each rerun
        try:
            if prompt not in answers:
                with st.spinner("Asking Claude…"):
                    answers[prompt] = ask_claude(
                        "Answer only from FACTS. If not in FACTS, say so. Keep it brief. Not investment advice.", prompt)
            st.markdown(answers[prompt])
        except Exception as e:
            st.error(f"Claude API call failed ({type(e).__name__}): {e}")

if out := st.session_state.get("outputs"):
    st.sidebar.success("Reports written")
    for k, p in out.items():
        st.sidebar.download_button(f"Download {k}", Path(p).read_bytes(), file_name=Path(p).name)
