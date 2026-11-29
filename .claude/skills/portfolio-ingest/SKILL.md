---
name: portfolio-ingest
description: Load a consolidated holdings workbook (ICICI Direct stocks sheet + Zerodha Coin mutual-fund sheet) into SQLite as a new snapshot. Use when the user shares or updates a portfolio/holdings file, or says "load", "import", "refresh holdings".
argument-hint: "[path-to-xlsx-or-csv]"
allowed-tools: Bash(python -m investor.cli ingest *), Bash(python3 -m investor.cli ingest *), Read, Edit(config/symbol_map.yaml)
---

# Portfolio ingest

File to load: `$ARGUMENTS` (default: newest file in `data/input/`).

## Steps
1. If no path was given, list `data/input/` and pick the newest `.xlsx`/`.csv`.
2. Run:
   ```bash
   python -m investor.cli ingest "<path>"
   ```
3. Read the JSON output and check:
   - `stocks` and `funds` counts match what the user expects.
   - `unmapped_stocks` is empty. If it isn't, add each ICICI code to `config/symbol_map.yaml` with its
     `sector`. Add the `screener` slug only if you are sure of it; otherwise leave it out so the client
     resolves it by ISIN. Then re-run step 2.
4. Reply with: snapshot id, invested vs current value (₹ lakh), stock and fund counts, and any rows
   that were skipped.

## How sheets are recognised (no renaming needed)
| Broker | Header row must contain | Notes |
|---|---|---|
| ICICI Direct equity | `Stock Symbol`, `ISIN Code` | Codes like `PRILI` are ICICI codes, not NSE |
| Zerodha Coin MF | `ISIN`, `Quantity Available` | Blank first column; NAV = `Previous Closing Price` |

The parser scans the first 20 rows for the header, so banner rows are fine. A duplicate ISIN is kept once.

## Never
- Edit files in `data/input/`. They are the user's source of truth, and a hook blocks it anyway.
