"""Best / worst and sector-wise PE-PEG screens over the stocks already held. Limits: rules.yaml -> stock_screens."""
from __future__ import annotations

from statistics import median

from .config import rules
from .models import AnalysisResult


def _rows(res: AnalysisResult) -> list[dict]:
    """Held stocks that have a score, joined with their ratios."""
    scores = {s.isin: s for s in res.stock_scores if s.label != "NO DATA"}
    rows = []
    for h in res.holdings:
        sc, f = scores.get(h["isin"]), res.fundamentals.get(h["isin"])
        if h["asset_class"] != "EQUITY" or not sc or not f:
            continue
        rows.append({"name": h["name"], "sector": h["category"], "score": sc.score, "label": sc.label,
                     "pe": f.pe, "peg": f.peg, "roe": f.roe, "roce": f.roce,
                     "pnl_pct": h["pnl_pct"], "current_value": h["current_value"]})
    return rows


def sector_totals(res: AnalysisResult) -> list[dict]:
    """Per sector: invested, current value and UNREALISED gain/loss of the stocks held, plus a Total row.

    Realised (booked) profit cannot be computed: the holdings file has no sale transactions.
    """
    stocks = [h for h in res.holdings if h["asset_class"] == "EQUITY"]
    if not stocks:
        return []
    book = sum(h["current_value"] for h in stocks)

    def row(sector: str, items: list[dict]) -> dict:
        invested = sum(h["invested"] for h in items)
        value = sum(h["current_value"] for h in items)
        return {"sector": sector, "stocks": len(items), "invested": round(invested, 2),
                "current_value": round(value, 2),
                "gains": round(sum(h["pnl"] for h in items if h["pnl"] > 0), 2),
                "losses": round(sum(h["pnl"] for h in items if h["pnl"] < 0), 2),
                "pnl": round(value - invested, 2),
                "pnl_pct": round(100 * (value - invested) / invested, 2) if invested else None,
                "weight_pct": round(100 * value / book, 2) if book else 0.0,
                "in_profit": sum(h["pnl"] > 0 for h in items), "in_loss": sum(h["pnl"] < 0 for h in items)}

    sectors: dict[str, list[dict]] = {}
    for h in stocks:
        sectors.setdefault(h["category"] or "Unclassified", []).append(h)
    rows = sorted((row(s, items) for s, items in sectors.items()), key=lambda r: -r["current_value"])
    return rows + [row("Total", stocks)]


def sector_drilldown(res: AnalysisResult, open_sectors: set[str]) -> list[dict]:
    """sector_totals with the stocks of every opened sector listed under its row (largest value first).

    `toggle` holds the sector name on a sector row and None on stock and Total rows.
    """
    totals = sector_totals(res)
    if not totals:
        return []
    book = totals[-1]["current_value"]

    def pe_of(h: dict) -> float | None:
        f = res.fundamentals.get(h["isin"])
        return f.pe if f and f.pe is not None and f.pe > 0 else None   # loss-making (PE <= 0) shows blank

    out = []
    for i, r in enumerate(totals):
        if i == len(totals) - 1:                                    # Total row
            out.append({**r, "pe": None, "toggle": None})
            continue
        stocks = [h for h in res.holdings
                  if h["asset_class"] == "EQUITY" and (h["category"] or "Unclassified") == r["sector"]]
        pes = [p for p in map(pe_of, stocks) if p is not None]
        is_open = r["sector"] in open_sectors
        out.append({**r, "pe": round(median(pes), 2) if pes else None,   # sector row: median PE of its stocks
                    "sector": f"{'▾' if is_open else '▸'} {r['sector']}", "toggle": r["sector"]})
        if not is_open:
            continue
        for h in sorted(stocks, key=lambda x: -x["current_value"]):
            out.append({"sector": f"\u2003\u2003{h['name']}", "toggle": None, "stocks": None, "pe": pe_of(h),
                        "invested": h["invested"], "current_value": h["current_value"],
                        "gains": h["pnl"] if h["pnl"] > 0 else 0, "losses": h["pnl"] if h["pnl"] < 0 else 0,
                        "pnl": h["pnl"], "pnl_pct": h["pnl_pct"],
                        "weight_pct": round(100 * h["current_value"] / book, 2) if book else 0.0,
                        "in_profit": None, "in_loss": None})
    return out


def best_worst(res: AnalysisResult) -> list[dict]:
    """One list: the highest scores first, then the lowest. A stock never appears twice."""
    n = rules()["stock_screens"]["best_worst_n"]
    ranked = sorted(_rows(res), key=lambda r: (-r["score"], -(r["roe"] if r["roe"] is not None else -1e9), r["name"]))
    best = ranked[:n]
    worst = ranked[len(best):][-n:][::-1]
    return [{"list": tag, "rank": i, **r} for tag, group in (("Best", best), ("Worst", worst))
            for i, r in enumerate(group, 1)]


def attractive_by_sector(res: AnalysisResult) -> list[dict]:
    """Per sector: low PEG, PE no higher than the sector median of your holdings, and an acceptable score."""
    cfg = rules()["stock_screens"]
    sectors: dict[str, list[dict]] = {}
    for r in _rows(res):
        sectors.setdefault(r["sector"], []).append(r)
    out = []
    for sector in sorted(sectors):
        pes = [r["pe"] for r in sectors[sector] if r["pe"] is not None and r["pe"] > 0]
        if len(pes) < cfg["min_sector_stocks"]:
            continue
        mid = median(pes)
        hits = [r for r in sectors[sector]
                if r["peg"] is not None and 0 < r["peg"] <= cfg["max_peg"]
                and r["pe"] is not None and 0 < r["pe"] <= mid * cfg["pe_vs_sector_median"]
                and r["score"] >= cfg["min_score"]]
        hits.sort(key=lambda r: (r["peg"], r["pe"]))
        out += [{**r, "sector_median_pe": round(mid, 2)} for r in hits[:cfg["per_sector"]]]
    return out
