"""Single CLI = the 'scripts' layer every Claude Code skill calls.

Each command prints a COMPACT JSON summary on stdout (what Claude reads) and writes
full detail to SQLite / data/output (what humans read). Keeps the agent's context small.

  python -m investor.cli ingest data/input/portfolio.xlsx
  python -m investor.cli fundamentals [--isin INE...] [--refresh]
  python -m investor.cli mf [--refresh]
  python -m investor.cli health
  python -m investor.cli report [--llm] [--offline]
  python -m investor.cli run-all FILE [--offline] [--llm]
  python -m investor.cli stock INE726V01018        # one-stock deep dive
"""
from __future__ import annotations

import argparse
import json
import sys

# Windows consoles default to cp1252, which cannot print ₹. Force UTF-8 so Claude Code reads clean JSON.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

from . import db  # noqa: E402
from .analytics import analyse  # noqa: E402
from .config import settings  # noqa: E402


def _out(obj) -> None:
    print(json.dumps(obj, indent=1, ensure_ascii=False, default=str))


def _cached_fundamentals(holdings):
    from .models import Fundamentals
    out = {}
    for h in holdings:
        if h.asset_class == "EQUITY" and (c := db.cache_get("fundamentals", h.isin, ttl_hours=24 * 7)):
            out[h.isin] = Fundamentals(**c)
    return out


def _cached_mf(holdings):
    from .models import MFMetrics
    out = {}
    for h in holdings:
        if h.asset_class == "MF" and (c := db.cache_get("mf", h.isin, ttl_hours=24 * 7)):
            out[h.isin] = MFMetrics(**c)
    return out


def cmd_ingest(a):
    from .ingest import load_workbook
    h = load_workbook(a.file)
    sid = db.save_snapshot(h, a.file)
    eq = [x for x in h if x.asset_class == "EQUITY"]
    mf = [x for x in h if x.asset_class == "MF"]
    _out({"snapshot_id": sid, "stocks": len(eq), "funds": len(mf),
          "invested": round(sum(x.invested for x in h), 2),
          "current_value": round(sum(x.current_value for x in h), 2),
          "unmapped_stocks": [x.symbol for x in eq if x.category == "Unclassified"]})


def cmd_fundamentals(a):
    from .screener import ScreenerClient
    h, _ = db.load_holdings()
    cli = ScreenerClient()
    rows = []
    for x in h:
        if x.asset_class != "EQUITY" or (a.isin and x.isin != a.isin):
            continue
        f = cli.fundamentals(x.isin, x.name, x.symbol, refresh=a.refresh)
        rows.append({"symbol": x.symbol, "slug": f.slug, "price": f.price, "pe": f.pe, "peg": f.peg,
                     "peg_src": f.peg_source, "roe": f.roe, "roce": f.roce, "bv": f.book_value,
                     "eps": f.eps, "promoter": f.promoter_holding, "error": f.error})
    _out({"logged_in": cli.logged_in, "fetched": rows})


def cmd_mf(a):
    from .mf_nav import apply_manual, fund_metrics, load_manual
    h, _ = db.load_holdings()
    manual = load_manual()
    rows = []
    for x in h:
        if x.asset_class == "MF":
            m = apply_manual(x.isin, fund_metrics(x.isin, refresh=a.refresh), manual)
            rows.append({"fund": x.name[:45], "1y": m.ret_1y, "3y": m.cagr_3y, "5y": m.cagr_5y,
                         "mdd3y": m.max_drawdown_3y, "nav": m.nav, "roll1y": m.roll_1y, "roll3y": m.roll_3y,
                         "roll5y": m.roll_5y, "expense_ratio": m.expense_ratio, "error": m.error})
    _out(rows)


def _analysis():
    h, sid = db.load_holdings()
    if not h:
        sys.exit("No snapshot. Run: python -m investor.cli ingest <file>")
    res = analyse(h, _cached_fundamentals(h), _cached_mf(h))
    db.save_flags(sid, res.flags)
    return res


def cmd_health(a):
    res = _analysis()
    s = res.summary
    _out({"value": s.current_value, "invested": s.invested, "pnl_pct": s.pnl_pct,
          "allocation": s.allocation, "mf_buckets": s.mf_buckets, "equity_sectors": s.equity_sectors,
          "flags": [f"{f.severity} {f.code}: {f.message}" for f in res.flags],
          "stock_scores": [f"{x.name}: {x.label} {x.score}" for x in res.stock_scores]})


def cmd_report(a):
    from .llm import narrate
    from .report import write_reports
    res = _analysis()
    if a.llm:
        text, unverified = narrate(res)
        if unverified:
            text += f"\n\n> ⚠️ Numbers not found in computed facts (verify): {', '.join(unverified)}"
        res.narrative = text
    _out(write_reports(res))


def _newest_input() -> str | None:
    from .config import ROOT
    files = [p for p in (ROOT / "data" / "input").glob("*") if p.suffix.lower() in (".xlsx", ".xls", ".csv")]
    return str(max(files, key=lambda p: p.stat().st_mtime)) if files else None


def cmd_run_all(a):
    from .graph import run
    file = _newest_input() if a.file == "latest" else a.file     # `run-all latest` = newest in data/input
    st = run(file, offline=a.offline, use_llm=a.llm)
    _out({"outputs": st["outputs"], "flags_high": [f.message for f in st["result"].flags if f.severity == "HIGH"]})


def cmd_stock(a):
    from .analytics import score_stock
    from .screener import ScreenerClient
    h, _ = db.load_holdings()
    x = next((y for y in h if y.isin == a.isin or y.symbol == a.isin), None)
    if not x:
        sys.exit(f"{a.isin} not in latest snapshot")
    f = ScreenerClient().fundamentals(x.isin, x.name, x.symbol, refresh=a.refresh)
    _out({"holding": x.model_dump(), "fundamentals": f.model_dump(mode="json"),
          "score": score_stock(x, f).model_dump()})


def main(argv=None):
    p = argparse.ArgumentParser(prog="investor")
    sp = p.add_subparsers(dest="cmd", required=True)
    s = sp.add_parser("ingest"); s.add_argument("file"); s.set_defaults(fn=cmd_ingest)
    s = sp.add_parser("fundamentals"); s.add_argument("--isin"); s.add_argument("--refresh", action="store_true"); s.set_defaults(fn=cmd_fundamentals)
    s = sp.add_parser("mf"); s.add_argument("--refresh", action="store_true"); s.set_defaults(fn=cmd_mf)
    s = sp.add_parser("health"); s.set_defaults(fn=cmd_health)
    s = sp.add_parser("report"); s.add_argument("--llm", action="store_true"); s.set_defaults(fn=cmd_report)
    s = sp.add_parser("run-all"); s.add_argument("file", nargs="?"); s.add_argument("--offline", action="store_true"); s.add_argument("--llm", action="store_true"); s.set_defaults(fn=cmd_run_all)
    s = sp.add_parser("stock"); s.add_argument("isin"); s.add_argument("--refresh", action="store_true"); s.set_defaults(fn=cmd_stock)
    a = p.parse_args(argv)
    _ = settings
    a.fn(a)


if __name__ == "__main__":
    main()
