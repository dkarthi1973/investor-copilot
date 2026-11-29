import os
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

os.environ["INVESTOR_DB"] = str(Path(tempfile.mkdtemp()) / "test.db")

from investor.analytics import analyse, mf_bucket, score_stock, sector_of  # noqa: E402
from investor.ingest import load_workbook, save_upload  # noqa: E402
from investor.models import Fundamentals  # noqa: E402
from investor.names import best_match  # noqa: E402
from investor.mf_nav import load_manual, metrics_from_history  # noqa: E402
from investor.report import inr, write_reports  # noqa: E402
from investor.screener import parse_company  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
# Fixed, made-up workbook (tests/fixtures/make_sample_portfolio.py). Tests never read data/input.
FILE = ROOT / "tests" / "fixtures" / "sample_portfolio.xlsx"

import pytest  # noqa: E402


def holdings():
    return load_workbook(FILE)


def test_ingest_counts_and_totals():
    h = holdings()
    eq = [x for x in h if x.asset_class == "EQUITY"]
    mf = [x for x in h if x.asset_class == "MF"]
    assert len(eq) == 9 and len(mf) == 12
    # hand-checked totals of qty x price in the fixture
    assert round(sum(x.current_value for x in eq), 2) == 162425.0
    assert round(sum(x.current_value for x in mf), 2) == 460500.0
    pricol = next(x for x in eq if x.symbol == "PRILI")
    assert pricol.isin == "INE726V01018" and pricol.qty == 100
    assert next(x for x in eq if x.symbol == "MININD").ltp == 1050.25        # thousands separator


def test_upload_never_overwrites(tmp_path):
    first = save_upload(tmp_path, "book.xlsx", b"january")
    second = save_upload(tmp_path, "book.xlsx", b"february")
    third = save_upload(tmp_path, "book.xlsx", b"march")                   # likely within the same second
    assert len({first, second, third}) == 3 and first.name == "book.xlsx"
    assert [p.read_bytes() for p in (first, second, third)] == [b"january", b"february", b"march"]
    assert save_upload(tmp_path, "book.xlsx", b"january") == first         # identical content is reused
    assert save_upload(tmp_path, "..\\..\\evil.csv", b"x").parent == tmp_path


def test_mf_buckets():
    h = {x.name: x for x in holdings()}
    assert mf_bucket(h["PARAG PARIKH FLEXI CAP FUND - DIRECT PLAN"]) == "Flexi/Multi Cap"
    assert mf_bucket(h["MOTILAL OSWAL NASDAQ 100 FUND OF FUND - DIRECT PLAN"]) == "International"
    assert mf_bucket(h["AXIS NIFTY INDIA DEFENCE INDEX FUND - DIRECT PLAN"]) == "Sectoral/Thematic"
    assert mf_bucket(h["MIRAE ASSET LARGE & MIDCAP FUND - DIRECT PLAN"]) == "Large & Mid Cap"
    assert mf_bucket(h["HDFC MID CAP FUND - DIRECT PLAN"]) == "Mid Cap"


def test_flags_catch_known_issues():
    codes = {f.code for f in analyse(holdings()).flags}
    assert {"SECTOR_CONCENTRATION", "DEEP_LOSS", "TOO_MANY_FUNDS", "THEME_DUPLICATE"} <= codes


def test_screener_parser():
    html = (ROOT / "tests" / "fixtures" / "screener_company.html").read_text()
    f = parse_company(html, "INE726V01018", "PRICOLLTD")
    assert f.price == 711 and f.pe == 40.2 and f.book_value == 104
    assert f.roce == 25.3 and f.roe == 19.6 and f.eps == 17.68
    assert f.promoter_holding == 38.51 and f.profit_cagr_3y == 32
    assert f.peg == round(40.2 / 32, 2) and f.peg_source == "computed"
    assert f.market_cap_cr == 8662 and f.industry.startswith("Auto Components")


def test_score_uses_fundamentals():
    h = next(x for x in holdings() if x.symbol == "PRILI")
    f = parse_company((ROOT / "tests" / "fixtures" / "screener_company.html").read_text(), h.isin)
    s = score_stock(h, f)
    assert s.label in {"STRONG", "WATCH"} and s.score > 45


def test_unmapped_stock_takes_screener_industry():
    h = next(x for x in holdings() if x.symbol == "PRILI")
    f = Fundamentals(isin=h.isin, industry="Pharmaceuticals")
    unmapped = analyse([h.model_copy(update={"category": "Unclassified"})], {h.isin: f})
    assert unmapped.holdings[0]["category"] == "Healthcare"
    assert analyse([h], {h.isin: f}).holdings[0]["category"] == sector_of(h.category)   # curated sector wins


@pytest.mark.parametrize("broker, screener", [
    ("PROCTER AND GAMBLE HYGIENE HEA", "Procter & Gamble Hygiene and Health Care Ltd"),
    ("APOLLO HOSPITALS ENTERPRISES L", "Apollo Hospitals Enterprise Ltd"),
    ("BROOKFIELD IND REAL EST TRUST", "Brookfield India Real Estate Trust"),
    ("HEALTHCARE GLOBAL ENTP LTD", "Healthcare Global Enterprises Ltd"),
    ("VSTTILLERS TRACTORS LTD", "VST Tillers Tractors Ltd"),
    ("AVENUE SUPERMARTS LTD DMART", "Avenue Supermarts Ltd"),
    ("KPR MILL LTD", "K P R Mill Ltd"),
])
def test_name_match_handles_broker_abbreviations(broker, screener):
    assert best_match(broker, [{"name": screener, "url": "/company/X/"}]) == "X"


@pytest.mark.parametrize("broker, other", [
    ("TATA MOTORS LIMITED", "Tata Motors Passenger Vehicles Ltd"),
    ("TATA POWER CO LTD", "Tata Steel Ltd"),
    ("MOTHERSON SUMI WIRING IND LTD", "Samvardhana Motherson International Ltd"),
    ("RELIANCE POWER LTD", "Reliance Industries Ltd"),
])
def test_name_match_rejects_other_companies(broker, other):
    assert best_match(broker, [{"name": other, "url": "/company/X/"}]) is None


def test_name_match_needs_a_single_winner():
    twins = [{"name": "Control Print Ltd", "url": f"/company/{s}/"} for s in ("A", "B")]
    assert best_match("CONTROL PRINT (INDIA) LTD", twins) is None


def test_sector_names_are_grouped_before_the_concentration_check():
    base = next(x for x in holdings() if x.symbol == "PRILI")
    mix = [base.model_copy(update={"isin": f"INE{i}", "category": c}) for i, c in enumerate(
        ["Auto Components", "Auto Components & Equipments", "Tyres  & Rubber Products", "Something New"])]
    res = analyse(mix)
    assert res.summary.equity_sectors == {"Automobile & Auto Components": 75.0, "Something New": 25.0}
    assert any(f.code == "SECTOR_CONCENTRATION" and f.scope == "Automobile & Auto Components" for f in res.flags)


def test_mf_metrics_math():
    end = datetime(2026, 11, 27)
    # NAV doubling over exactly 5 years -> 5y CAGR ~14.87%
    data = [{"date": (end - timedelta(days=d)).strftime("%d-%m-%Y"),
             "nav": str(20 / (2 ** (d / (5 * 365))))} for d in range(0, 5 * 365 + 5, 1)]
    m = metrics_from_history("INF000", "1", "x", data)
    assert abs(m.cagr_5y - 14.87) < 0.1 and m.max_drawdown_3y == 0


def test_mf_rolling_returns():
    end = datetime(2026, 11, 27)
    # constant 10% a year -> every window returns 10%; 4 years of history cannot give a 5y window
    data = [{"date": (end - timedelta(days=d)).strftime("%d-%m-%Y"),
             "nav": str(100 * 1.1 ** (-d / 365))} for d in range(0, 4 * 365 + 1)]
    m = metrics_from_history("INF000", "1", "x", data)
    assert abs(m.roll_1y - 10) < 0.01 and abs(m.roll_3y - 10) < 0.01
    assert m.roll_3y_n == 366 and m.roll_5y is None and m.roll_5y_n == 0


def test_mf_metrics_skip_zero_nav():
    end = datetime(2026, 11, 27)
    data = [{"date": (end - timedelta(days=d)).strftime("%d-%m-%Y"),
             "nav": "0.00000" if d == 700 else "10"} for d in range(0, 800)]
    m = metrics_from_history("INF000", "1", "x", data)
    assert m.roll_1y == 0 and m.max_drawdown_3y == 0


def test_mf_manual_expense_ratio(tmp_path):
    p = tmp_path / "mf_manual.yaml"
    p.write_text("funds:\n  INFA: {expense_ratio: 0.45, as_of: '2026-10'}\n  INFB: {expense_ratio: null}\n")
    assert load_manual(p) == {"INFA": {"expense_ratio": 0.45, "expense_as_of": "2026-10"}}
    p.write_text("funds:\n  INFA: {expense_ratio: 45}\n")
    with pytest.raises(ValueError):
        load_manual(p)


def test_inr_format_and_reports(tmp_path):
    assert inr(5038769.39) == "₹50,38,769.39"
    out = write_reports(analyse(holdings()), tmp_path)
    assert Path(out["html"]).stat().st_size > 5000
    assert "PRICOL" in Path(out["markdown"]).read_text()
