"""Render the investor report (Markdown + HTML) and a consolidated Excel workbook."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pandas as pd
from jinja2 import Environment, FileSystemLoader, select_autoescape

from .config import ROOT, rules, settings
from .mf_nav import reference_links
from .models import AnalysisResult
from .screens import attractive_by_sector, best_worst, sector_totals

env = Environment(loader=FileSystemLoader(ROOT / "templates"),
                  autoescape=select_autoescape(["html"]), trim_blocks=True, lstrip_blocks=True)


def inr(v) -> str:
    """Indian digit grouping: 12,34,567.89"""
    if v is None:
        return "-"
    neg, v = v < 0, abs(float(v))
    whole, frac = f"{v:.2f}".split(".")
    head, tail = whole[:-3], whole[-3:]
    groups = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    if head:
        groups.insert(0, head)
    s = ",".join(groups + [tail]) if groups else tail
    return f"{'-' if neg else ''}₹{s}.{frac}"


def fmt(v, suffix="") -> str:
    return "-" if v is None else f"{v:,.2f}{suffix}"


env.filters["inr"] = inr
env.filters["fmt"] = fmt


def context(res: AnalysisResult) -> dict:
    eq = [h for h in res.holdings if h["asset_class"] == "EQUITY"]
    mf = [h for h in res.holdings if h["asset_class"] == "MF"]
    scores = {s.isin: s for s in res.stock_scores}
    for h in mf:
        h["links"] = reference_links(h["name"], h["isin"])
    return {"r": res, "s": res.summary, "eq": sorted(eq, key=lambda x: -x["current_value"]),
            "mf": sorted(mf, key=lambda x: -x["current_value"]), "scores": scores,
            "fund": res.fundamentals, "mfm": res.mf_metrics,
            "totals": sector_totals(res), "ranked": best_worst(res), "picks": attractive_by_sector(res), "screen": rules()["stock_screens"],
            "generated": datetime.now().strftime("%d %b %Y %H:%M")}


def write_reports(res: AnalysisResult, out_dir: Path | None = None) -> dict[str, str]:
    out = Path(out_dir or settings.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M")
    ctx = context(res)
    md = out / f"investor_report_{stamp}.md"
    md.write_text(env.get_template("report.md.j2").render(**ctx), encoding="utf-8")
    html = out / f"investor_report_{stamp}.html"
    html.write_text(env.get_template("report.html.j2").render(**ctx), encoding="utf-8")

    xl = out / f"consolidated_{stamp}.xlsx"
    with pd.ExcelWriter(xl, engine="openpyxl") as w:
        hold = pd.DataFrame(res.holdings)
        hold.to_excel(w, sheet_name="Consolidated", index=False)
        pd.DataFrame([f.model_dump() for f in res.flags]).to_excel(w, sheet_name="Flags", index=False)
        if res.fundamentals:
            pd.DataFrame([f.model_dump(mode="json") for f in res.fundamentals.values()]).to_excel(
                w, sheet_name="Fundamentals", index=False)
        if res.mf_metrics:
            pd.DataFrame([m.model_dump() for m in res.mf_metrics.values()]).to_excel(
                w, sheet_name="MF Metrics", index=False)
        pd.DataFrame([s.model_dump() for s in res.stock_scores]).to_excel(w, sheet_name="Stock Scores", index=False)
        for sheet, rows in (("Sector Totals", ctx["totals"]), ("Best and Worst", ctx["ranked"]), ("Attractive PE PEG", ctx["picks"])):
            if rows:
                pd.DataFrame(rows).to_excel(w, sheet_name=sheet, index=False)
    (out / "latest.json").write_text(res.model_dump_json(indent=1), encoding="utf-8")
    return {"markdown": str(md), "html": str(html), "excel": str(xl), "json": str(out / "latest.json")}
