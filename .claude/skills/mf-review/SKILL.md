---
name: mf-review
description: Review the Zerodha Coin mutual-fund book: 1y/3y/5y returns, volatility and max drawdown (AMFI + mfapi.in), category buckets, duplicate index/theme funds, and a consolidation shortlist. Use for "too many funds", "which funds overlap", "how are my MFs doing", "consolidate SIPs".
argument-hint: "[fund name | all]"
allowed-tools: Bash(python -m investor.cli mf *), Bash(python -m investor.cli health), Bash(python3 -m investor.cli *), Read, WebFetch(domain:www.valueresearchonline.com), WebFetch(domain:www.tickertape.in)
---

# Mutual-fund review

## Steps
1. Fetch the metrics (cached 24 h):
   ```bash
   python -m investor.cli mf
   ```
2. Get the buckets and the overlap flags:
   ```bash
   python -m investor.cli health
   ```
   Look at the flags `TOO_MANY_FUNDS`, `BUCKET_OVERLAP`, `THEME_DUPLICATE`, `THEMATIC_HEAVY`,
   `INTERNATIONAL_HEAVY` and `MF_LAGGARD`.
3. Build a **consolidation table**: `Bucket | Funds held | Keep (proposed) | Stop SIP / exit later | Why`.
   Rules for choosing:
   - Two funds tracking the **same index** (e.g. two Nifty India Defence index funds): keep the one with the lower
     tracking error and expense ratio. Use the Value Research link in the report to check.
   - Active funds in the same bucket: prefer the better 3y/5y CAGR **and** the smaller max drawdown. A single
     year's return doesn't count.
   - Thematic/sectoral funds are a satellite: they belong in a combined cap (rules.yaml), not one per theme.
   - Tiny holdings (<0.5% of the portfolio): consolidate them unless the user is still building them via SIP.
4. Mention **exit cost** for every proposed exit: exit load (usually 1% within 1 year for equity funds) and
   LTCG/STCG. Suggest *stopping the SIP first and redirecting it*, rather than selling.

## Data sources
- AMFI `NAVAll.txt`: ISIN → scheme code and the official latest NAV.
- `api.mfapi.in/mf/<code>`: full NAV history, used to compute CAGR, volatility and drawdown.
- Value Research and Tickertape are for *human* checks (ratings, expense ratio, portfolio overlap). The report
  links each fund. Only WebFetch them when the user asks for a specific fund.
