"""Mutual-fund data from free, official/open sources.

* AMFI NAVAll.txt  : ISIN -> scheme code, latest NAV (official, daily)
* api.mfapi.in     : full NAV history per scheme code -> returns, volatility, drawdown

Value Research / Tickertape are used as human reference links in the report (their
data sits behind logins/JS, so scraping them is brittle and against the spirit of
their terms). Expense ratios are typed into config/mf_manual.yaml by hand; they are shown in the
CLI output and reports and are not used in any flag or score.
"""
from __future__ import annotations

import math
from bisect import bisect_right
from datetime import datetime, timedelta
from pathlib import Path

import requests
import yaml

from . import db
from .config import ROOT, rules, settings
from .models import MFMetrics

AMFI_URL = "https://www.amfiindia.com/spages/NAVAll.txt"
MFAPI_URL = "https://api.mfapi.in/mf/{code}"
MANUAL_PATH = ROOT / "config" / "mf_manual.yaml"


_AMFI_MEMO: dict | Exception | None = None


def amfi_index(refresh: bool = False) -> dict[str, dict]:
    global _AMFI_MEMO
    if isinstance(_AMFI_MEMO, Exception) and not refresh:
        raise _AMFI_MEMO                      # fail fast for the other 20 funds in this run
    if isinstance(_AMFI_MEMO, dict) and not refresh:
        return _AMFI_MEMO
    if not refresh and (c := db.cache_get("amfi", "navall", ttl_hours=20)):
        _AMFI_MEMO = c
        return c
    try:
        txt = requests.get(AMFI_URL, timeout=settings.http_timeout_s).text
    except Exception as e:
        _AMFI_MEMO = e
        raise
    idx: dict[str, dict] = {}
    for line in txt.splitlines():
        p = line.split(";")
        if len(p) < 6 or not p[0].strip().isdigit():
            continue
        code, isin_g, isin_r, name, nav, date = (x.strip() for x in p[:6])
        for isin in (isin_g, isin_r):
            if isin.startswith("INF"):
                idx[isin] = {"code": code, "name": name, "nav": nav, "date": date}
    db.cache_put("amfi", "navall", idx)
    _AMFI_MEMO = idx
    return idx


def metrics_from_history(isin: str, code: str, name: str, data: list[dict]) -> MFMetrics:
    """data: mfapi format, newest first: [{'date': 'dd-mm-yyyy', 'nav': '12.3'}, ...]"""
    pts = sorted(((datetime.strptime(d["date"], "%d-%m-%Y"), float(d["nav"])) for d in data
                  if d.get("nav") not in (None, "") and float(d["nav"]) > 0), key=lambda x: x[0])
    if not pts:
        return MFMetrics(isin=isin, scheme_code=code, amfi_name=name, error="empty history")
    last_dt, last_nav = pts[-1]

    def nav_at(days: int) -> float | None:
        target = last_dt - timedelta(days=days)
        older = [n for d, n in pts if d <= target]
        return older[-1] if older and pts[0][0] <= target else None

    def cagr(years: int) -> float | None:
        base = nav_at(365 * years)
        return round(100 * ((last_nav / base) ** (1 / years) - 1), 2) if base else None

    dates = [d for d, _ in pts]

    def rolling(years: int) -> tuple[float | None, int]:
        """Mean annualised return of every N-year window ending on each NAV date in the history."""
        span = timedelta(days=365 * years)
        out = []
        for d, n in pts:
            if d - span < dates[0]:
                continue
            base = pts[bisect_right(dates, d - span) - 1][1]
            out.append((n / base) ** (1 / years) - 1)
        if not out or len(out) < rules()["mf_rolling"]["min_windows"]:
            return None, len(out)
        return round(100 * sum(out) / len(out), 2), len(out)

    roll = {}
    for y in (1, 3, 5):
        roll[f"roll_{y}y"], roll[f"roll_{y}y_n"] = rolling(y)

    one_year = [n for d, n in pts if d >= last_dt - timedelta(days=365)]
    rets = [math.log(b / a) for a, b in zip(one_year, one_year[1:]) if a > 0]
    vol = None
    if len(rets) > 30:
        mu = sum(rets) / len(rets)
        vol = round(100 * math.sqrt(sum((r - mu) ** 2 for r in rets) / (len(rets) - 1)) * math.sqrt(250), 2)

    peak, mdd = 0.0, 0.0
    for d, n in pts:
        if d < last_dt - timedelta(days=3 * 365):
            continue
        peak = max(peak, n)
        mdd = min(mdd, n / peak - 1)

    return MFMetrics(isin=isin, scheme_code=code, amfi_name=name, nav=last_nav,
                     nav_date=last_dt.strftime("%Y-%m-%d"), ret_1y=cagr(1), cagr_3y=cagr(3),
                     cagr_5y=cagr(5), volatility_1y=vol, max_drawdown_3y=round(100 * mdd, 2), **roll)


def load_manual(path: Path | None = None) -> dict[str, dict]:
    """ISIN -> {expense_ratio, expense_as_of} for every filled entry. Read fresh so edits apply at once."""
    path = path or MANUAL_PATH
    if not path.exists():
        return {}
    funds = (yaml.safe_load(path.read_text(encoding="utf-8-sig")) or {}).get("funds") or {}
    out = {}
    for isin, entry in funds.items():
        raw = (entry or {}).get("expense_ratio")
        if raw is None or str(raw).strip() == "":
            continue
        try:
            value = float(str(raw).strip().rstrip("%"))
        except ValueError:
            value = -1.0
        if not 0 <= value <= 5:
            raise ValueError(f"{path.name}: expense_ratio for {isin} must be a percent from 0 to 5, got {raw!r}")
        as_of = entry.get("as_of")
        out[isin] = {"expense_ratio": value, "expense_as_of": str(as_of) if as_of else None}
    return out


def apply_manual(isin: str, m: MFMetrics, manual: dict[str, dict]) -> MFMetrics:
    return m.model_copy(update=manual.get(isin, {}))


def fund_metrics(isin: str, refresh: bool = False) -> MFMetrics:
    if not refresh and (c := db.cache_get("mf", isin)):
        return MFMetrics(**c)
    try:
        meta = amfi_index().get(isin)
        if not meta:
            return MFMetrics(isin=isin, error="ISIN not in AMFI NAVAll")
        hist = requests.get(MFAPI_URL.format(code=meta["code"]), timeout=settings.http_timeout_s).json()
        m = metrics_from_history(isin, meta["code"], meta["name"], hist.get("data", []))
    except Exception as e:
        return MFMetrics(isin=isin, error=f"{type(e).__name__}: {e}"[:200])
    db.cache_put("mf", isin, m.model_dump(mode="json"))
    return m


def reference_links(name: str, isin: str) -> dict[str, str]:
    from urllib.parse import quote_plus
    q = quote_plus(name.replace(" - DIRECT PLAN", ""))
    return {
        "valueresearch": f"https://www.valueresearchonline.com/search/?q={q}",
        "tickertape": f"https://www.tickertape.in/search?q={q}",
    }
