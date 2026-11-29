# Ratio playbook (Indian listed equities)

| Ratio | What it tells an investor | Good | Caution | Notes |
|---|---|---|---|---|
| ROE % | Return on shareholder money | ≥15 | <10 | Inflated by high debt. Read it with ROCE |
| ROCE % | Return on all capital (debt + equity) | ≥15 | <10 | Best quality signal for capital-heavy auto ancillaries |
| PE | Price per ₹1 of earnings | vs. own 5y median & peers | >60, or negative | Cyclicals look cheap at the peak of the cycle |
| PEG | PE ÷ earnings growth | ≤1 | >2 | `computed` = PE ÷ 3y profit CAGR. Unreliable when growth is lumpy |
| P/B | Price ÷ book value | ≤4 for manufacturers | >8 | Asset-light firms legitimately trade at a high P/B |
| EPS (TTM) | Earnings per share | rising | falling 2+ yrs | A negative EPS makes PE meaningless |
| Promoter % | Skin in the game | ≥50 | <35 or falling | Check the pledge % on Screener's shareholding tab |

## Scoring (config/rules.yaml → stock_scoring)
Points are banded per ratio (max 100). When ratios are missing, the score is rescaled over the ratios
available, so missing data doesn't count as bad. You need ≥3 ratios to get a score.
`STRONG ≥70 · WATCH 45–69 · WEAK <45` · negative earnings → WEAK.

## Context for this portfolio
All 9 stocks are auto components or batteries, so they move together with the auto cycle,
commodity costs (copper, lead) and EV transition news. Compare each stock with its peers
(Screener's *Peers* section), not with the whole market.
