---
name: portfolio-health
description: Run the rule-book on the consolidated portfolio (allocation, sector concentration, single-stock weight, deep losses, big winners, fund overlap) and turn the flags into a prioritised investor action list. Use for "what's wrong with my portfolio", "risks", "rebalance", "health check".
allowed-tools: Bash(python -m investor.cli health), Bash(python3 -m investor.cli health), Read
---

# Portfolio health

## Current state (injected live when this skill loads)
!`python -m investor.cli health`

## Steps
1. Read the JSON above. If it says "No snapshot", run the `portfolio-ingest` skill first.
2. Group the flags into three themes:
   - **Concentration**: SECTOR_CONCENTRATION, STOCK_CONCENTRATION, FUND_CONCENTRATION
   - **Clutter / overlap**: TOO_MANY_FUNDS, BUCKET_OVERLAP, THEME_DUPLICATE, TINY_POSITIONS
   - **Position review**: DEEP_LOSS, BIG_WINNER, WEAK_FUNDAMENTALS, MF_LAGGARD
3. Produce at most **3 actions**, ranked by ₹ impact (value of the positions affected), each with:
   `Action · Why (flag + number) · Cost/risk of acting · How to do it gradually`.
4. Prefer **flow-based fixes** (redirect SIPs and new money) over selling. Selling triggers tax and exit loads.
5. To tune a threshold, the user edits `config/rules.yaml` and re-runs this skill. Never hard-code limits in your answer.

## Guard rails
- No trade execution, and no named new stocks or funds to buy. Category-level guidance only ("a large-cap index fund").
- If the equity book is <10% of the portfolio, say so. The stock-level issues matter less than MF structure.
