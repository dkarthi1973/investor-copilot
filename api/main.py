"""FastAPI service: REST API for the utility + webhook endpoints.

Every /api/* and /webhooks/* route needs the header  Authorization: Bearer <WEBHOOK_TOKEN>.
Only GET /health is open.

Inbound webhooks
  POST /webhooks/claude        <- Claude Code HTTP hooks (Stop, PostToolUse on report)
  POST /webhooks/price-alert   <- any external alert source (TradingView, cron, n8n, Node script)
Outbound
  notify() -> NOTIFY_WEBHOOK_URL (Slack / Teams / Google Chat "text" JSON) and/or Telegram

Run:  uvicorn api.main:app --reload --port 8000
"""
from __future__ import annotations

import hmac
import os
from pathlib import Path

import requests
from fastapi import APIRouter, BackgroundTasks, Depends, FastAPI, File, Header, HTTPException, UploadFile
from pydantic import BaseModel

from investor import db
from investor.analytics import analyse
from investor.config import ROOT, settings
from investor.graph import run as run_graph

app = FastAPI(title="Investor Copilot API", version="1.0")
INPUT = ROOT / "data" / "input"


def auth(authorization: str = Header(default="")) -> None:
    token = (settings.webhook_token or "").strip()
    if token in ("", "change-me") or token.startswith("generate-"):          # public placeholder values
        raise HTTPException(503, "set your own WEBHOOK_TOKEN in .env, then restart the API")
    if not hmac.compare_digest(authorization.encode(), f"Bearer {token}".encode()):
        raise HTTPException(401, "bad token")


# every route added to this router is authenticated
rest = APIRouter(prefix="/api", dependencies=[Depends(auth)])


def notify(text: str) -> None:
    """Fan-out to whatever channels are configured. Silent no-op if none."""
    if url := os.getenv("NOTIFY_WEBHOOK_URL"):
        try:
            requests.post(url, json={"text": text}, timeout=10)
        except requests.RequestException:
            pass
    tok, chat = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if tok and chat:
        try:
            requests.post(f"https://api.telegram.org/bot{tok}/sendMessage",
                          json={"chat_id": chat, "text": text[:4000]}, timeout=10)
        except requests.RequestException:
            pass
    db.log_event("outbound", "notify", {"text": text})


# ------------------------------------------------------------------ REST
@app.get("/health")
def health():
    return {"ok": True, "snapshot": db.latest_snapshot_id()}


@rest.post("/ingest")
def ingest(file: UploadFile = File(...)):
    from investor.ingest import load_workbook, save_upload
    if Path(file.filename or "").suffix.lower() not in (".xlsx", ".xls", ".csv"):
        raise HTTPException(400, "upload an .xlsx, .xls or .csv file")
    dest = save_upload(INPUT, file.filename, file.file.read())              # never overwrites
    h = load_workbook(dest)
    return {"snapshot_id": db.save_snapshot(h, str(dest)), "holdings": len(h), "saved_as": dest.name}


@rest.post("/analyze")
def analyze(offline: bool = False, llm: bool = True):
    st = run_graph(None, offline=offline, use_llm=llm)
    res = st["result"]
    high = [f.message for f in res.flags if f.severity == "HIGH"]
    if high:
        notify("📊 Portfolio review: " + " | ".join(high))
    return {"outputs": st["outputs"], "result": res.model_dump(mode="json")}


@rest.get("/summary")
def summary():
    h, _ = db.load_holdings()
    if not h:
        raise HTTPException(404, "no snapshot")
    r = analyse(h)
    return {"summary": r.summary.model_dump(mode="json"), "flags": [f.model_dump() for f in r.flags]}


@rest.get("/history")
def history():
    return db.snapshot_history()


app.include_router(rest)


# ------------------------------------------------------------------ webhooks
@app.post("/webhooks/claude", dependencies=[Depends(auth)])
async def claude_hook(payload: dict, bg: BackgroundTasks):
    """Receives Claude Code hook events. Must answer fast. Heavy work goes to the background.
    An empty 2xx body = 'no decision', so Claude Code just continues."""
    kind = payload.get("hook_event_name", "unknown")
    db.log_event("claude", kind, payload)
    if kind == "Stop":
        last = (payload.get("last_assistant_message") or "")[:1500]
        if any(k in last for k in ("HIGH", "DEEP_LOSS", "CONCENTRATION")):
            bg.add_task(notify, f"🤖 Claude portfolio session finished:\n{last}")
    elif kind == "PostToolUse":
        bg.add_task(notify, "📄 New investor report generated in data/output/")
    return {}


class PriceAlert(BaseModel):
    symbol: str            # ICICI code, NSE symbol or ISIN
    price: float
    source: str = "external"


@app.post("/webhooks/price-alert", dependencies=[Depends(auth)])
def price_alert(a: PriceAlert):
    h, _ = db.load_holdings()
    x = next((y for y in h if a.symbol.upper() in (y.symbol.upper(), y.isin.upper())), None)
    if not x:
        db.log_event("inbound", "price-alert-unmatched", a.model_dump())
        return {"matched": False}
    move = round(100 * (a.price / x.avg_cost - 1), 2) if x.avg_cost else None
    msg = (f"🔔 {x.name}: ₹{a.price} ({move:+}% vs your avg ₹{x.avg_cost}). "
           f"Position {x.qty:g} units ≈ ₹{x.qty * a.price:,.0f}.")
    db.log_event("inbound", "price-alert", {**a.model_dump(), "isin": x.isin, "vs_cost_pct": move})
    notify(msg)
    return {"matched": True, "isin": x.isin, "vs_cost_pct": move}
