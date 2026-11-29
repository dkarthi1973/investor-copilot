---
name: equity-fundamentals
description: Fetch and interpret Screener.in fundamentals for held stocks: current price, book value, PE, EPS, ROCE, ROE, promoter holding, PEG ratio, 3y profit CAGR. Use for "how is <stock> doing fundamentally", "check ratios", "is PRICOL overvalued", or a stock-score refresh.
argument-hint: "[ISIN | ICICI code | all]"
allowed-tools: Bash(python -m investor.cli fundamentals *), Bash(python -m investor.cli stock *), Bash(python3 -m investor.cli *), Read, WebFetch(domain:www.screener.in), WebFetch(domain:www.tickertape.in)
hooks:
  PreToolUse:
    - matcher: "WebFetch"
      hooks:
        - type: command
          command: python "${CLAUDE_PROJECT_DIR}/.claude/hooks/domain_allowlist.py"
---

# Equity fundamentals (Screener.in)

Target: `$ARGUMENTS` (default `all`).

## Steps
1. One stock:
   ```bash
   python -m investor.cli stock <ISIN-or-ICICI-code>
   ```
   All stocks:
   ```bash
   python -m investor.cli fundamentals          # add --refresh to bypass the 24h cache
   ```
2. If a row has `error`:
   - `not found on screener` → add the slug to `config/symbol_map.yaml` (`screener: SLUG`) and retry.
   - network or proxy error → tell the user. As a fallback you MAY WebFetch
     `https://www.screener.in/company/<SLUG>/consolidated/` and read the top ratios. Label those
     numbers "read from page, not cached".
3. Interpret with [reference.md](reference.md). Always show the table first:
   `Stock | Price | PE | PEG (src) | ROE | ROCE | P/B | EPS | Promoter % | Score`.
4. Give a verdict per stock in investor language: *quality* (ROE/ROCE), *valuation* (PE/PEG/PB),
   *governance* (promoter %, and its trend if you know it). Say which of these drives the label.

## Login (for PEG ratio)
Screener only shows custom ratios such as **PEG Ratio** in the top box when you are logged in and have
added them under *Edit ratios*. Credentials come from `.env` (`SCREENER_USERNAME`,
`SCREENER_PASSWORD`), which the CLI reads. Never ask for them or print them. If you are not logged in,
PEG is computed as `PE / 3y profit CAGR` and tagged `peg_src: computed`.

## Rate & terms
One request every 2.5 s with a 24 h cache. This is for personal use on your own holdings only. Don't scrape screens or indices.
