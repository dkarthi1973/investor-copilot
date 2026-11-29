"""LangGraph runtime pipeline (used by FastAPI / Streamlit / cron, NOT by Claude Code).

Claude Code drives the same engine through skills -> CLI. This graph is the headless twin,
so the utility works without Claude Code running (e.g. a nightly job on your laptop).

  ingest -> (enrich_equity || enrich_mf) -> analyse -> narrate -> report
"""
from __future__ import annotations

from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from . import db
from .analytics import analyse
from .ingest import load_workbook
from .llm import narrate
from .mf_nav import fund_metrics
from .models import AnalysisResult, Fundamentals, Holding, MFMetrics
from .report import write_reports
from .screener import ScreenerClient


class State(TypedDict, total=False):
    file: str | None
    offline: bool
    use_llm: bool
    holdings: list[Holding]
    snapshot_id: int
    fundamentals: dict[str, Fundamentals]
    mf_metrics: dict[str, MFMetrics]
    result: AnalysisResult
    outputs: dict[str, str]


def n_ingest(st: State) -> State:
    if st.get("file"):
        h = load_workbook(st["file"])
        return {"holdings": h, "snapshot_id": db.save_snapshot(h, st["file"])}
    h, sid = db.load_holdings()
    if not h:
        raise ValueError("No snapshot in DB. Pass a file first.")
    return {"holdings": h, "snapshot_id": sid}


def n_equity(st: State) -> State:
    if st.get("offline"):
        return {"fundamentals": {}}
    cli = ScreenerClient()
    return {"fundamentals": {h.isin: cli.fundamentals(h.isin, h.name, h.symbol)
                             for h in st["holdings"] if h.asset_class == "EQUITY"}}


def n_mf(st: State) -> State:
    if st.get("offline"):
        return {"mf_metrics": {}}
    return {"mf_metrics": {h.isin: fund_metrics(h.isin) for h in st["holdings"] if h.asset_class == "MF"}}


def n_analyse(st: State) -> State:
    res = analyse(st["holdings"], st.get("fundamentals"), st.get("mf_metrics"))
    db.save_flags(st["snapshot_id"], res.flags)
    return {"result": res}


def n_narrate(st: State) -> State:
    res = st["result"]
    if st.get("use_llm", True):
        text, unverified = narrate(res)
        if unverified:
            text += f"\n\n> ⚠️ Numbers not found in computed facts (verify): {', '.join(unverified)}"
        res.narrative = text
    return {"result": res}


def n_report(st: State) -> State:
    return {"outputs": write_reports(st["result"])}


def build():
    g = StateGraph(State)
    for name, fn in [("ingest", n_ingest), ("enrich_equity", n_equity), ("enrich_mf", n_mf),
                     ("analyse", n_analyse), ("narrate", n_narrate), ("report", n_report)]:
        g.add_node(name, fn)
    g.add_edge(START, "ingest")
    g.add_edge("ingest", "enrich_equity")        # fan-out: both enrichers run in parallel
    g.add_edge("ingest", "enrich_mf")
    g.add_edge(["enrich_equity", "enrich_mf"], "analyse")   # fan-in
    g.add_edge("analyse", "narrate")
    g.add_edge("narrate", "report")
    g.add_edge("report", END)
    return g.compile()


def run(file: str | None = None, offline: bool = False, use_llm: bool = True) -> State:
    return build().invoke({"file": file, "offline": offline, "use_llm": use_llm})
