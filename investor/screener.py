"""Screener.in client: resolve ISIN -> company page, parse key ratios.

Data taken from the public company page (and your logged-in session, which lets you
add custom "Quick ratios" such as PEG Ratio / EPS / Promoter holding to the top box):

  #top-ratios          Current Price, Market Cap, Stock P/E, Book Value, ROCE, ROE, (+custom)
  #profit-loss table   "EPS in Rs" (last column = TTM)
  .ranges-table        "Compounded Profit Growth" -> 3 Years  (for computed PEG)
  #shareholding table  "Promoters" (latest quarter)
  #peers               industry breadcrumb links

Personal-use client: one request every SCREENER_DELAY_S seconds, 24h cache in SQLite.
Respect screener.in's terms of use; do not run this against large symbol lists.
"""
from __future__ import annotations

import re
import time
from urllib.parse import quote

import requests
from bs4 import BeautifulSoup

from . import db
from .config import settings, symbol_map
from .models import Fundamentals
from .names import best_match, search_queries

BASE = "https://www.screener.in"
UA = "Mozilla/5.0 (X11; Linux x86_64) investor-copilot/1.0 (personal portfolio review)"


def _num(text: str | None) -> float | None:
    if not text:
        return None
    m = re.search(r"-?[\d,]*\.?\d+", text.replace("₹", ""))
    return float(m.group().replace(",", "")) if m else None


# ---------------------------------------------------------------- parsing (pure)
TOP_RATIO_KEYS = {
    "current price": "price", "market cap": "market_cap_cr", "stock p/e": "pe",
    "book value": "book_value", "roce": "roce", "roe": "roe",
    "peg ratio": "peg", "eps": "eps", "promoter holding": "promoter_holding",
    "debt to equity": "debt_to_equity",
}


def parse_company(html: str, isin: str, slug: str | None = None) -> Fundamentals:
    soup = BeautifulSoup(html, "html.parser")
    f = Fundamentals(isin=isin, slug=slug, source_url=f"{BASE}/company/{slug}/" if slug else None)

    for li in soup.select("#top-ratios li"):
        name = li.select_one(".name")
        if not name:
            continue
        key = TOP_RATIO_KEYS.get(name.get_text(" ", strip=True).lower())
        num = li.select_one(".number")
        if key and num:
            setattr(f, key, _num(num.get_text()))
    if f.peg is not None:
        f.peg_source = "screener"

    pl = soup.select_one("#profit-loss table.data-table")
    if f.eps is None and pl:
        for tr in pl.select("tr"):
            tds = tr.find_all("td")
            if tds and tds[0].get_text(strip=True).lower().startswith("eps in rs"):
                f.eps = _num(tds[-1].get_text())
                break

    for tbl in soup.select("table.ranges-table"):
        th = tbl.find("th")
        if th and "compounded profit growth" in th.get_text(strip=True).lower():
            for tr in tbl.select("tr"):
                tds = tr.find_all("td")
                if len(tds) == 2 and tds[0].get_text(strip=True).lower().startswith("3 years"):
                    f.profit_cagr_3y = _num(tds[1].get_text())

    sh = soup.select_one("#shareholding table")
    if f.promoter_holding is None and sh:
        for tr in sh.select("tr"):
            tds = tr.find_all("td")
            if tds and tds[0].get_text(strip=True).lower().startswith("promoters"):
                f.promoter_holding = _num(tds[-1].get_text())
                break

    links = [a.get_text(strip=True) for a in soup.select("#peers a[href^='/market/']")]
    if links:
        f.industry = links[-1]

    if f.peg is None and f.pe and f.profit_cagr_3y and f.profit_cagr_3y > 0:
        f.peg, f.peg_source = round(f.pe / f.profit_cagr_3y, 2), "computed"
    return f


# ---------------------------------------------------------------- network client
class ScreenerClient:
    def __init__(self) -> None:
        self.s = requests.Session()
        self.s.headers.update({"User-Agent": UA, "Referer": BASE + "/"})
        self._last = 0.0
        self.logged_in = False

    def _get(self, url: str, **kw) -> requests.Response:
        wait = settings.screener_delay_s - (time.time() - self._last)
        if wait > 0:
            time.sleep(wait)
        self._last = time.time()
        r = self.s.get(url, timeout=settings.http_timeout_s, **kw)
        r.raise_for_status()
        return r

    def login(self) -> bool:
        """Optional. Logged-in pages show your custom Quick Ratios (e.g. PEG Ratio)."""
        if self.logged_in or not (settings.screener_user and settings.screener_password):
            return self.logged_in
        page = self._get(f"{BASE}/login/")
        token = BeautifulSoup(page.text, "html.parser").select_one("input[name=csrfmiddlewaretoken]")
        resp = self.s.post(f"{BASE}/login/", timeout=settings.http_timeout_s, data={
            "csrfmiddlewaretoken": token["value"] if token else self.s.cookies.get("csrftoken", ""),
            "username": settings.screener_user, "password": settings.screener_password,
        }, headers={"Referer": f"{BASE}/login/"})
        self.logged_in = resp.ok and "/login/" not in resp.url
        return self.logged_in

    def resolve_slug(self, isin: str, name: str, broker_code: str | None = None) -> str | None:
        hint = symbol_map().get("equity", {}).get(broker_code or "", {}).get("screener")
        if hint:
            return hint
        if cached := db.cache_get("slug", isin, ttl_hours=24 * 90):
            return cached
        for item in self._search(isin):
            if m := re.match(r"^/company/([^/]+)/", item.get("url", "")):
                db.cache_put("slug", isin, m.group(1))
                return m.group(1)
        # ISIN search failed: try the company name, accepting only a single clear match
        aliases = symbol_map().get("name_aliases") or {}
        results: list[dict] = []
        for q in search_queries(name, aliases):
            results += self._search(q)
            if slug := best_match(name, results, aliases):
                db.cache_put("slug", isin, slug)
                return slug
        return None

    def _search(self, query: str) -> list[dict]:
        return self._get(f"{BASE}/api/company/search/", params={"q": query, "v": 3, "fts": 1}).json()

    def fundamentals(self, isin: str, name: str, broker_code: str | None = None,
                     refresh: bool = False) -> Fundamentals:
        if not refresh and (c := db.cache_get("fundamentals", isin)):
            return Fundamentals(**c)
        try:
            self.login()
            slug = self.resolve_slug(isin, name, broker_code)
            if not slug:
                return Fundamentals(isin=isin, error="not found on screener")
            f = None
            # Companies without subsidiaries serve a consolidated page with empty ratios: fall back.
            for path in (f"/company/{quote(slug)}/consolidated/", f"/company/{quote(slug)}/"):
                try:
                    page = parse_company(self._get(BASE + path).text, isin, slug)
                except requests.HTTPError:
                    continue
                if page.price is not None:
                    f, page.source_url = page, BASE + path
                    break
            if f is None:
                return Fundamentals(isin=isin, slug=slug, error="no ratios on company page")
        except Exception as e:  # network, proxy, layout change: degrade, never crash the run
            return Fundamentals(isin=isin, error=f"{type(e).__name__}: {e}"[:200])
        db.cache_put("fundamentals", isin, f.model_dump(mode="json"))
        return f
