from pathlib import Path

import pandas as pd

from investor.analytics import analyse
from investor.models import Fundamentals, Holding
from investor.report import write_reports
from investor.screens import attractive_by_sector, best_worst, sector_drilldown, sector_totals


def portfolio(ratios):
    """ratios: name -> (pe, peg, roe). All stocks sit in one sector."""
    holdings = [Holding(asset_class="EQUITY", source="ICICI Direct", symbol=n, name=n, isin=n,
                        category="Pharmaceuticals", qty=1, avg_cost=100, ltp=100) for n in ratios]
    fundamentals = {n: Fundamentals(isin=n, pe=pe, peg=peg, roe=roe, roce=roe, promoter_holding=60)
                    for n, (pe, peg, roe) in ratios.items()}
    return analyse(holdings, fundamentals)


def test_best_worst_has_no_duplicates_and_orders_by_score():
    res = portfolio({"GOOD": (10, 0.5, 30), "MID": (30, 1.4, 16), "BAD": (90, 5.0, 2)})
    rows = best_worst(res)
    names = [r["name"] for r in rows]
    assert names == ["GOOD", "MID", "BAD"] and len(set(names)) == len(names)


def test_attractive_screen_applies_peg_pe_and_score_limits():
    res = portfolio({"CHEAP": (10, 0.5, 30), "DEAR": (60, 0.5, 30), "NEGATIVE": (8, -2.0, 30),
                     "WEAK": (9, 0.9, 1), "AVG": (20, 3.0, 20)})
    picks = attractive_by_sector(res)
    assert [p["name"] for p in picks][0] == "CHEAP"
    assert not {"DEAR", "NEGATIVE", "AVG"} & {p["name"] for p in picks}
    assert picks[0]["sector_median_pe"] == 10


def test_reports_include_the_stock_tables(tmp_path):
    out = write_reports(portfolio({"GOOD": (10, 0.5, 30), "MID": (30, 1.4, 16), "BAD": (90, 5.0, 2)}), tmp_path)
    for kind in ("markdown", "html"):
        text = Path(out[kind]).read_text(encoding="utf-8")
        assert "Attractive PE and PEG by sector" in text and "fundamentals score" in text and "GOOD" in text
    assert {"Sector Totals", "Best and Worst", "Attractive PE PEG"} <= set(pd.ExcelFile(out["excel"]).sheet_names)
    for kind in ("markdown", "html"):
        text = Path(out[kind]).read_text(encoding="utf-8")
        assert "Sector-wise invested and gain / loss" in text and "Realised profit is not available" in text
    assert pd.read_excel(out["excel"], sheet_name="Sector Totals").iloc[-1]["sector"] == "Total"


def test_sector_totals_add_up():
    def stock(name, sector, cost, price):
        return Holding(asset_class="EQUITY", source="ICICI Direct", symbol=name, name=name, isin=name,
                       category=sector, qty=10, avg_cost=cost, ltp=price)
    rows = sector_totals(analyse([stock("A", "Pharmaceuticals", 100, 150), stock("B", "Hospital", 100, 60),
                                  stock("C", "Paints", 100, 100)]))
    health, durables, total = rows
    assert health["sector"] == "Healthcare" and health["stocks"] == 2
    assert (health["invested"], health["current_value"], health["pnl"]) == (2000, 2100, 100)
    assert (health["gains"], health["losses"], health["pnl_pct"], health["weight_pct"]) == (500, -400, 5.0, 67.74)
    assert (durables["pnl"], durables["in_profit"], durables["in_loss"]) == (0, 0, 0)
    assert total["sector"] == "Total" and (total["invested"], total["current_value"]) == (3000, 3100)
    assert sector_totals(analyse([])) == []


def test_sector_drilldown_opens_only_the_chosen_sector():
    def stock(name, sector, price):
        return Holding(asset_class="EQUITY", source="ICICI Direct", symbol=name, name=name, isin=name,
                       category=sector, qty=10, avg_cost=100, ltp=price)
    res = analyse([stock("SMALL", "Hospital", 60), stock("BIG", "Pharmaceuticals", 150), stock("P", "Paints", 100)])
    closed = sector_drilldown(res, set())
    assert [r["sector"] for r in closed] == ["▸ Healthcare", "▸ Consumer Durables", "Total"]
    rows = sector_drilldown(res, {"Healthcare"})
    assert [r["sector"].strip() for r in rows] == ["▾ Healthcare", "BIG", "SMALL", "▸ Consumer Durables", "Total"]
    assert [r["toggle"] for r in rows] == ["Healthcare", None, None, "Consumer Durables", None]
    assert sum(r["invested"] for r in rows[1:3]) == rows[0]["invested"]
    assert sum(r["current_value"] for r in rows[1:3]) == rows[0]["current_value"]
    assert sector_drilldown(analyse([]), set()) == []


def test_sector_drilldown_shows_pe_per_stock_and_median_on_sector_row():
    def stock(name, price):
        return Holding(asset_class="EQUITY", source="ICICI Direct", symbol=name, name=name, isin=name,
                       category="Pharmaceuticals", qty=10, avg_cost=100, ltp=price)
    holdings = [stock("A", 140), stock("B", 130), stock("LOSS", 120), stock("NOFUND", 110)]
    fundamentals = {"A": Fundamentals(isin="A", pe=10), "B": Fundamentals(isin="B", pe=30),
                    "LOSS": Fundamentals(isin="LOSS", pe=-5)}          # NOFUND has no fundamentals at all
    res = analyse(holdings, fundamentals)

    rows = sector_drilldown(res, {"Healthcare"})
    sector_row, *stock_rows, total = rows
    assert sector_row["pe"] == 20                                       # median of the positive PEs 10 and 30
    assert {r["sector"].strip(): r["pe"] for r in stock_rows} == {"A": 10, "B": 30, "LOSS": None, "NOFUND": None}
    assert total["pe"] is None
    assert sector_drilldown(res, set())[0]["pe"] == 20                  # sector row shows PE while closed too

    only_losses = analyse([stock("X", 100)], {"X": Fundamentals(isin="X", pe=-3)})
    assert sector_drilldown(only_losses, set())[0]["pe"] is None        # no positive PE, no median


def test_attractive_screen_skips_thin_sectors():
    assert attractive_by_sector(portfolio({"A": (10, 0.5, 30), "B": (12, 0.6, 30)})) == []
