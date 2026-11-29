"""Deterministic analytics. The LLM never computes numbers; it only explains these."""
from __future__ import annotations

from collections import defaultdict

from .config import rules, symbol_map
from .mf_nav import apply_manual, load_manual
from .models import (AnalysisResult, Flag, Fundamentals, Holding, MFMetrics,
                     PortfolioSummary, StockScore)


def mf_bucket(h: Holding) -> str:
    text = f"{h.name} {h.category}".upper()
    for rule in rules()["mf_buckets"]:
        if any(k in text for k in rule["any"]) and not any(k in text for k in rule.get("none", [])):
            return rule["bucket"]
    return "Other"


def mf_themes(h: Holding) -> list[str]:
    text = h.name.upper()
    return [t for t, keys in rules()["mf_themes"].items() if any(k in text for k in keys)]


def sector_of(name: str) -> str:
    """Broad sector for a detailed sector / industry name (config/symbol_map.yaml -> sector_groups)."""
    def key(s: str) -> str:
        return " ".join(s.split()).upper()
    for group, members in (symbol_map().get("sector_groups") or {}).items():
        if key(name) in {key(m) for m in [group, *members]}:
            return group
    return name


def _pct(part: float, whole: float) -> float:
    return round(100 * part / whole, 2) if whole else 0.0


def summarise(holdings: list[Holding]) -> PortfolioSummary:
    inv = sum(h.invested for h in holdings)
    cur = sum(h.current_value for h in holdings)
    eq = [h for h in holdings if h.asset_class == "EQUITY"]
    mf = [h for h in holdings if h.asset_class == "MF"]
    eq_v, mf_v = sum(h.current_value for h in eq), sum(h.current_value for h in mf)

    buckets, sectors = defaultdict(float), defaultdict(float)
    for h in mf:
        buckets[mf_bucket(h)] += h.current_value
    for h in eq:
        sectors[h.category or "Unclassified"] += h.current_value

    top = sorted(holdings, key=lambda h: h.current_value, reverse=True)[:10]
    return PortfolioSummary(
        invested=round(inv, 2), current_value=round(cur, 2), pnl=round(cur - inv, 2),
        pnl_pct=_pct(cur - inv, inv), equity_value=round(eq_v, 2), mf_value=round(mf_v, 2),
        n_stocks=len(eq), n_funds=len(mf),
        allocation={"Direct equity (ICICI)": _pct(eq_v, cur), "Mutual funds (Zerodha)": _pct(mf_v, cur)},
        mf_buckets={k: _pct(v, mf_v) for k, v in sorted(buckets.items(), key=lambda x: -x[1])},
        equity_sectors={k: _pct(v, eq_v) for k, v in sorted(sectors.items(), key=lambda x: -x[1])},
        top_holdings=[{"name": h.name, "class": h.asset_class, "value": h.current_value,
                       "weight_pct": _pct(h.current_value, cur), "pnl_pct": h.pnl_pct} for h in top],
    )


def _points(value: float | None, bands: list[dict]) -> int:
    if value is None:
        return 0
    for b in bands:
        if ("min" in b and value >= b["min"]) or ("max" in b and 0 < value <= b["max"]):
            return b["pts"]
    return 0


def score_stock(h: Holding, f: Fundamentals | None) -> StockScore:
    cfg = rules()["stock_scoring"]
    if not f or f.error:
        return StockScore(isin=h.isin, name=h.name, score=0, label="NO DATA",
                          reasons=[f"fundamentals unavailable ({f.error if f else 'not fetched'})"])
    fields = {"roe": f.roe, "roce": f.roce, "peg": f.peg, "promoter_holding": f.promoter_holding,
              "pe": f.pe, "profit_cagr_3y": f.profit_cagr_3y, "price_to_book": f.price_to_book}
    present = {k: v for k, v in fields.items() if v is not None}
    if len(present) < cfg["min_fields_for_score"]:
        return StockScore(isin=h.isin, name=h.name, score=0, label="NO DATA",
                          reasons=[f"only {len(present)} ratios available"])
    total, reasons = 0, []
    for k, v in present.items():
        pts = _points(v, cfg[k])
        total += pts
        max_pts = max(b["pts"] for b in cfg[k])
        reasons.append(f"{k}={v} -> {pts}/{max_pts}")
    # rescale when some fields are missing so missing data isn't punished as "bad"
    possible = sum(max(b["pts"] for b in cfg[k]) for k in present)
    score = round(100 * total / possible) if possible else 0
    lab = cfg["labels"]
    label = "STRONG" if score >= lab["strong"] else "WATCH" if score >= lab["watch"] else "WEAK"
    if f.pe is not None and f.pe <= 0:
        reasons.append("negative/zero earnings")
        label = "WEAK"
    return StockScore(isin=h.isin, name=h.name, score=score, label=label, reasons=reasons)


def build_flags(holdings: list[Holding], s: PortfolioSummary, scores: list[StockScore],
                mf_metrics: dict[str, MFMetrics]) -> list[Flag]:
    r = rules()["portfolio"]
    flags: list[Flag] = []
    eq = [h for h in holdings if h.asset_class == "EQUITY"]
    mf = [h for h in holdings if h.asset_class == "MF"]

    # sector families: "Auto Components" and "Auto Components - Batteries" roll up together
    fam = defaultdict(float)
    for sec, pct in s.equity_sectors.items():
        fam[sec.split(" - ")[0]] += pct
    for f_, pct in fam.items():
        if pct > r["max_sector_pct_of_equity"]:
            flags.append(Flag(severity="HIGH", code="SECTOR_CONCENTRATION", scope=f_,
                              message=f"{round(pct, 1)}% of direct equity is in '{f_}' (limit {r['max_sector_pct_of_equity']}%).",
                              action="The stock book is effectively a single-sector bet. Direct new equity money to other sectors, or let the diversified MFs carry breadth."))

    for h in eq:
        w = _pct(h.current_value, s.equity_value)
        if w > r["max_single_stock_pct_of_equity"]:
            flags.append(Flag(severity="MEDIUM", code="STOCK_CONCENTRATION", scope=h.isin,
                              message=f"{h.name} is {w}% of the direct-equity book.",
                              action="Cap further buying; review position size against conviction."))
    for h in holdings:
        if h.pnl_pct <= r["deep_loss_pct"]:
            flags.append(Flag(severity="HIGH", code="DEEP_LOSS", scope=h.isin,
                              message=f"{h.name} is down {h.pnl_pct}% (₹{h.pnl:,.0f}).",
                              action="Re-check the original thesis. If it is broken, exiting frees capital and may book a capital loss to set off gains (verify with your CA)."))
        elif h.pnl_pct >= r["big_winner_pct"]:
            flags.append(Flag(severity="LOW", code="BIG_WINNER", scope=h.isin,
                              message=f"{h.name} is up {h.pnl_pct}%; it now has a larger weight than you originally sized it.",
                              action="Check that its weight still fits your plan; partial rebalancing is an option, not an obligation."))
    tiny = [f"{h.name} ({_pct(h.current_value, s.current_value)}%)" for h in holdings
            if _pct(h.current_value, s.current_value) < r["tiny_position_pct_of_total"]]
    if tiny:
        flags.append(Flag(severity="LOW", code="TINY_POSITIONS", scope="PORTFOLIO",
                          message=f"{len(tiny)} positions are each < {r['tiny_position_pct_of_total']}% of the portfolio: " + "; ".join(tiny),
                          action="Positions this small cannot move the outcome. Either scale them up to a meaningful size or consolidate them away."))

    if len(mf) > r["max_funds"]:
        flags.append(Flag(severity="MEDIUM", code="TOO_MANY_FUNDS", scope="PORTFOLIO",
                          message=f"{len(mf)} mutual funds held (guide: ≤{r['max_funds']}).",
                          action="Consolidate into 1 core per bucket; fewer funds = less overlap, easier tracking."))
    by_bucket = defaultdict(list)
    for h in mf:
        by_bucket[mf_bucket(h)].append(h.name)
    for b, names in by_bucket.items():
        if len(names) > r["max_funds_per_bucket"] and b != "Sectoral/Thematic":
            flags.append(Flag(severity="MEDIUM", code="BUCKET_OVERLAP", scope=b,
                              message=f"{len(names)} funds in {b}: " + "; ".join(names),
                              action=f"Keep the best 1-2 {b} funds (consistency, cost, AUM); stop SIPs in the rest."))
    by_theme = defaultdict(list)
    for h in mf:
        for t in mf_themes(h):
            by_theme[t].append(h.name)
    for t, names in by_theme.items():
        if len(names) > 1:
            flags.append(Flag(severity="MEDIUM", code="THEME_DUPLICATE", scope=t,
                              message=f"{len(names)} funds give the same '{t}' exposure: " + "; ".join(names),
                              action="Same index or theme twice adds cost without diversification; keep one."))

    them = s.mf_buckets.get("Sectoral/Thematic", 0)
    if them > r["max_thematic_pct_of_mf"]:
        flags.append(Flag(severity="MEDIUM", code="THEMATIC_HEAVY", scope="Sectoral/Thematic",
                          message=f"{them}% of MF money is in sectoral/thematic funds (guide ≤{r['max_thematic_pct_of_mf']}%).",
                          action="Thematic funds are tactical. Treat them as a satellite and fund SIPs into core buckets."))
    intl = s.mf_buckets.get("International", 0)
    if intl > r["max_international_pct_of_mf"]:
        flags.append(Flag(severity="LOW", code="INTERNATIONAL_HEAVY", scope="International",
                          message=f"{intl}% of MF money is international (guide ≤{r['max_international_pct_of_mf']}%).",
                          action="This gives good USD diversification, but check the concentration in US mega-cap tech and the debt-like tax treatment of FoFs."))
    small = s.mf_buckets.get("Small Cap", 0)
    if small > r["max_smallcap_pct_of_mf"]:
        flags.append(Flag(severity="MEDIUM", code="SMALLCAP_HEAVY", scope="Small Cap",
                          message=f"{small}% of MF in small caps.", action="Make sure your risk appetite and time horizon (7y+) fit this."))
    for h in mf:
        w = _pct(h.current_value, s.mf_value)
        if w > r["max_single_fund_pct_of_mf"]:
            flags.append(Flag(severity="LOW", code="FUND_CONCENTRATION", scope=h.isin,
                              message=f"{h.name} is {w}% of the MF book.", action="Fine for a diversified core fund, but risky for a thematic or FoF."))
    for sc in scores:
        if sc.label == "WEAK":
            flags.append(Flag(severity="MEDIUM", code="WEAK_FUNDAMENTALS", scope=sc.isin,
                              message=f"{sc.name} fundamentals score {sc.score}/100.", action="; ".join(sc.reasons)))
    for isin, m in mf_metrics.items():
        if m.cagr_3y is not None and m.cagr_3y < 10:
            flags.append(Flag(severity="LOW", code="MF_LAGGARD", scope=isin,
                              message=f"{m.amfi_name}: 3y CAGR {m.cagr_3y}%.", action="Compare against its category average on Value Research before acting."))

    flags.append(Flag(severity="INFO", code="NO_TXN_DATES", scope="PORTFOLIO",
                      message="Holdings files carry no purchase dates, so XIRR and LTCG/STCG split are not computed.",
                      action="Export the ICICI trade book or Zerodha tradebook to enable XIRR and tax-lot analysis."))
    order = {"HIGH": 0, "MEDIUM": 1, "LOW": 2, "INFO": 3}
    return sorted(flags, key=lambda f: order[f.severity])


def analyse(holdings: list[Holding], fundamentals: dict[str, Fundamentals] | None = None,
            mf_metrics: dict[str, MFMetrics] | None = None) -> AnalysisResult:
    fundamentals, mf_metrics = fundamentals or {}, mf_metrics or {}
    # Stocks without a sector in config/symbol_map.yaml take Screener's industry once it is fetched
    holdings = [h.model_copy(update={"category": f.industry})
                if h.asset_class == "EQUITY" and h.category == "Unclassified"
                and (f := fundamentals.get(h.isin)) and f.industry else h
                for h in holdings]
    holdings = [h.model_copy(update={"category": sector_of(h.category)}) if h.asset_class == "EQUITY" else h
                for h in holdings]
    manual = load_manual()
    mf_metrics = dict(mf_metrics)
    for h in holdings:
        if h.asset_class == "MF" and (h.isin in mf_metrics or h.isin in manual):
            mf_metrics[h.isin] = apply_manual(h.isin, mf_metrics.get(h.isin) or MFMetrics(isin=h.isin), manual)
    s = summarise(holdings)
    scores = [score_stock(h, fundamentals.get(h.isin)) for h in holdings if h.asset_class == "EQUITY"]
    flags = build_flags(holdings, s, scores, mf_metrics)
    rows = []
    for h in holdings:
        d = h.model_dump()
        d["weight_pct"] = _pct(h.current_value, s.current_value)
        d["bucket"] = mf_bucket(h) if h.asset_class == "MF" else h.category
        rows.append(d)
    return AnalysisResult(summary=s, flags=flags, stock_scores=scores, holdings=rows,
                          fundamentals=fundamentals, mf_metrics=mf_metrics)
