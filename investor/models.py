"""Pydantic contracts shared by CLI, skills, LangGraph, FastAPI and Streamlit."""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, computed_field

AssetClass = Literal["EQUITY", "MF"]
Severity = Literal["HIGH", "MEDIUM", "LOW", "INFO"]


class Holding(BaseModel):
    asset_class: AssetClass
    source: str                      # "ICICI Direct" | "Zerodha Coin"
    symbol: str                      # broker code (ICICI) or scheme name (Zerodha)
    name: str
    isin: str
    category: str = ""               # MF category / stock sector
    qty: float
    avg_cost: float
    ltp: float
    day_change_pct: float | None = None

    @computed_field
    @property
    def invested(self) -> float:
        return round(self.qty * self.avg_cost, 2)

    @computed_field
    @property
    def current_value(self) -> float:
        return round(self.qty * self.ltp, 2)

    @computed_field
    @property
    def pnl(self) -> float:
        return round(self.current_value - self.invested, 2)

    @computed_field
    @property
    def pnl_pct(self) -> float:
        return round(100 * self.pnl / self.invested, 2) if self.invested else 0.0


class Fundamentals(BaseModel):
    isin: str
    slug: str | None = None
    source_url: str | None = None
    price: float | None = None
    market_cap_cr: float | None = None
    pe: float | None = None
    book_value: float | None = None
    eps: float | None = None
    roce: float | None = None
    roe: float | None = None
    promoter_holding: float | None = None
    peg: float | None = None
    peg_source: Literal["screener", "computed", "n/a"] = "n/a"
    profit_cagr_3y: float | None = None
    debt_to_equity: float | None = None
    industry: str | None = None
    fetched_at: datetime = Field(default_factory=datetime.now)
    error: str | None = None

    @computed_field
    @property
    def price_to_book(self) -> float | None:
        if self.price and self.book_value:
            return round(self.price / self.book_value, 2)
        return None


class MFMetrics(BaseModel):
    isin: str
    scheme_code: str | None = None
    amfi_name: str | None = None
    nav: float | None = None
    nav_date: str | None = None
    ret_1y: float | None = None
    cagr_3y: float | None = None
    cagr_5y: float | None = None
    volatility_1y: float | None = None
    max_drawdown_3y: float | None = None
    roll_1y: float | None = None          # average annualised return over all rolling windows
    roll_3y: float | None = None
    roll_5y: float | None = None
    roll_1y_n: int = 0                    # number of windows behind each average
    roll_3y_n: int = 0
    roll_5y_n: int = 0
    expense_ratio: float | None = None    # %, hand-filled in config/mf_manual.yaml
    expense_as_of: str | None = None
    error: str | None = None


class Flag(BaseModel):
    severity: Severity
    code: str
    scope: str                       # "PORTFOLIO" | isin | bucket name
    message: str
    action: str = ""


class StockScore(BaseModel):
    isin: str
    name: str
    score: int                       # 0-100
    label: Literal["STRONG", "WATCH", "WEAK", "NO DATA"]
    reasons: list[str] = []


class PortfolioSummary(BaseModel):
    as_of: datetime = Field(default_factory=datetime.now)
    invested: float
    current_value: float
    pnl: float
    pnl_pct: float
    equity_value: float
    mf_value: float
    n_stocks: int
    n_funds: int
    allocation: dict[str, float]           # asset class -> %
    mf_buckets: dict[str, float]           # bucket -> % of MF
    equity_sectors: dict[str, float]       # sector -> % of direct equity
    top_holdings: list[dict]


class AnalysisResult(BaseModel):
    summary: PortfolioSummary
    flags: list[Flag]
    stock_scores: list[StockScore]
    holdings: list[dict]
    fundamentals: dict[str, Fundamentals] = {}
    mf_metrics: dict[str, MFMetrics] = {}
    narrative: str | None = None
