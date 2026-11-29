"""SQLite persistence: snapshots, caches, flags history, webhook + audit events."""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta

from .config import settings

SCHEMA = """
CREATE TABLE IF NOT EXISTS snapshot (
  id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT, source_file TEXT,
  invested REAL, current_value REAL);
CREATE TABLE IF NOT EXISTS holding (
  snapshot_id INTEGER, asset_class TEXT, source TEXT, symbol TEXT, name TEXT, isin TEXT,
  category TEXT, qty REAL, avg_cost REAL, ltp REAL, invested REAL, current_value REAL,
  pnl REAL, pnl_pct REAL, PRIMARY KEY (snapshot_id, isin));
CREATE TABLE IF NOT EXISTS cache (
  kind TEXT, key TEXT, payload TEXT, fetched_at TEXT, PRIMARY KEY (kind, key));
CREATE TABLE IF NOT EXISTS flag_history (
  snapshot_id INTEGER, severity TEXT, code TEXT, scope TEXT, message TEXT);
CREATE TABLE IF NOT EXISTS event (
  id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT, channel TEXT, kind TEXT, payload TEXT);
CREATE TABLE IF NOT EXISTS price_alert (
  id INTEGER PRIMARY KEY AUTOINCREMENT, isin TEXT, rule TEXT, threshold REAL,
  active INTEGER DEFAULT 1, created_at TEXT);
"""


@contextmanager
def conn():
    c = sqlite3.connect(settings.db_path)
    c.row_factory = sqlite3.Row
    try:
        c.executescript(SCHEMA)
        yield c
        c.commit()
    finally:
        c.close()


def save_snapshot(holdings, source_file: str) -> int:
    with conn() as c:
        inv = sum(h.invested for h in holdings)
        cur = sum(h.current_value for h in holdings)
        sid = c.execute(
            "INSERT INTO snapshot(created_at, source_file, invested, current_value) VALUES (?,?,?,?)",
            (datetime.now().isoformat(timespec="seconds"), source_file, inv, cur)).lastrowid
        c.executemany(
            "INSERT INTO holding VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            [(sid, h.asset_class, h.source, h.symbol, h.name, h.isin, h.category, h.qty,
              h.avg_cost, h.ltp, h.invested, h.current_value, h.pnl, h.pnl_pct) for h in holdings])
        return sid


def latest_snapshot_id() -> int | None:
    with conn() as c:
        r = c.execute("SELECT MAX(id) AS id FROM snapshot").fetchone()
        return r["id"] if r else None


def load_holdings(snapshot_id: int | None = None):
    from .models import Holding
    sid = snapshot_id or latest_snapshot_id()
    if sid is None:
        return [], None
    with conn() as c:
        rows = c.execute("SELECT * FROM holding WHERE snapshot_id=?", (sid,)).fetchall()
    keep = {"asset_class", "source", "symbol", "name", "isin", "category", "qty", "avg_cost", "ltp"}
    return [Holding(**{k: r[k] for k in keep}) for r in rows], sid


def cache_get(kind: str, key: str, ttl_hours: int | None = None):
    ttl = ttl_hours if ttl_hours is not None else settings.cache_ttl_hours
    with conn() as c:
        r = c.execute("SELECT payload, fetched_at FROM cache WHERE kind=? AND key=?", (kind, key)).fetchone()
    if not r:
        return None
    if datetime.fromisoformat(r["fetched_at"]) < datetime.now() - timedelta(hours=ttl):
        return None
    return json.loads(r["payload"])


def cache_put(kind: str, key: str, payload) -> None:
    with conn() as c:
        c.execute("INSERT OR REPLACE INTO cache VALUES (?,?,?,?)",
                  (kind, key, json.dumps(payload, default=str), datetime.now().isoformat()))


def save_flags(snapshot_id: int, flags) -> None:
    with conn() as c:
        c.execute("DELETE FROM flag_history WHERE snapshot_id=?", (snapshot_id,))
        c.executemany("INSERT INTO flag_history VALUES (?,?,?,?,?)",
                      [(snapshot_id, f.severity, f.code, f.scope, f.message) for f in flags])


def log_event(channel: str, kind: str, payload: dict) -> None:
    with conn() as c:
        c.execute("INSERT INTO event(at, channel, kind, payload) VALUES (?,?,?,?)",
                  (datetime.now().isoformat(timespec="seconds"), channel, kind,
                   json.dumps(payload, default=str)[:20000]))


def snapshot_history() -> list[dict]:
    with conn() as c:
        return [dict(r) for r in c.execute("SELECT * FROM snapshot ORDER BY id").fetchall()]
