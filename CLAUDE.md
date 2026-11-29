# Investor Copilot: project memory for Claude Code

## What this repo is
A personal investor utility that consolidates **ICICI Direct stock holdings** and **Zerodha Coin
mutual-fund holdings** from one workbook. It enriches the holdings with Screener.in fundamentals and
AMFI/mfapi NAV history, applies a rule-book, and writes an investor report.

## Architecture: ONE agent, MANY skills
- Agent: `.claude/agents/portfolio-analyst.md`. This is the only persona, and it is the default via `settings.json → "agent"`.
- Skills (`.claude/skills/*`) are capabilities the agent loads on demand:
  `portfolio-ingest` · `equity-fundamentals` · `mf-review` · `portfolio-health` · `investor-report`
- Scripts: every skill calls the single CLI `python -m investor.cli <cmd>`. That CLI is the only code path that touches data.
- Hooks (`.claude/hooks/*`): guard rails + audit + session context. HTTP hook → FastAPI `/webhooks/claude`.
- Headless twin: `investor/graph.py` (LangGraph) runs the same engine for FastAPI/Streamlit/cron.

## Non-negotiable rules
1. **Numbers come from the CLI or SQLite, never from your own arithmetic or memory.** If a figure
   is missing, say "not available" and give the command that would fetch it.
2. **Never place, modify or simulate broker orders.** There are no trading APIs in this repo, and the hooks block them.
3. `data/input/` is the read-only source of truth. Never edit the user's holdings files.
4. Thresholds live in `config/rules.yaml`. Change behaviour there, not in prompts.
5. Every recommendation is framed as "evaluate" with the reason and the rule that fired. Add:
   *Educational analysis, not investment advice.*
6. Do not read `.env` (it holds the Screener credentials).

## Commands
```bash
python -m investor.cli ingest data/input/<file>.xlsx
python -m investor.cli fundamentals [--isin INE...] [--refresh]
python -m investor.cli mf [--refresh]
python -m investor.cli health
python -m investor.cli report --llm
python -m investor.cli stock <ISIN|ICICI-code>
pytest -q
```

## Data notes
- ICICI codes (AMARAJ, PRILI…) are NOT NSE symbols. Map them in `config/symbol_map.yaml`.
- The Zerodha MF sheet has a blank first column and uses "Previous Closing Price" as the NAV.
- Holdings files have no purchase dates, so there is no XIRR or tax-lot split until a tradebook is added.
- A stock's sector is saved at ingest. After editing `config/symbol_map.yaml`, ingest the file again (new snapshot) to see it.
- `fundamentals --isin` takes one ISIN per call. Loop over ISINs instead of repeating the flag.
- The dashboard's Stocks tab sector table shows PE: per stock, and the median positive PE on each sector row.
- Restart the Streamlit server after editing anything under `investor/`; a running server keeps the old modules.
- Run this repo's Python without `-I` (it breaks the pydantic import here).
