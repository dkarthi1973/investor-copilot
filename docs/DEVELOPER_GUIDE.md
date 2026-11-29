# Investor Copilot: Developer Guide

_As of 29 Nov 2026. For developers extending the utility. End users: see the **User manual** page in the dashboard._

Related: [README](../README.md) (design rationale, building blocks) · [WINDOWS_GUIDE](../WINDOWS_GUIDE.md) (setup, what fires when).

## 1. Overview

A personal utility that consolidates **ICICI Direct stock holdings** and **Zerodha Coin mutual-fund holdings** from one
workbook, enriches them with Screener.in fundamentals and AMFI / mfapi.in NAV history, applies a rule-book, and writes
an investor report. It never places, changes or simulates broker orders.

| You can use it through | Purpose |
|---|---|
| Claude Code | Questions and reasoning through one agent and its skills |
| Streamlit dashboard | Visual review, monthly review, user manual |
| FastAPI | Automation and webhooks |
| CLI / Windows scripts | Batch and scheduled runs |

## 2. Benefits

| Benefit | How the design delivers it |
|---|---|
| Reproducible numbers | Python computes every figure; the model only explains and prioritises |
| One place to change behaviour | Thresholds live in `config/rules.yaml`, not in prompts |
| Low context cost | One agent; skill bodies load only when needed; the CLI prints compact JSON |
| Same logic everywhere | CLI, dashboard, API and pipeline share the `investor/` package |
| Safety | Hooks block order APIs and secret reads, protect input files and log data operations |
| Graceful failure | A failed fetch becomes an `error` field; a failed LLM call falls back to a deterministic narrative |

## 3. Prerequisites

| Need | Required? | Notes |
|---|---|---|
| Windows 10+ (scripts), or any OS for the Python code | Yes | `.cmd` scripts are Windows only |
| Python 3.11+ | Yes | 3.13.3 in use. This machine uses system Python, with the virtual environment deliberately disabled |
| `pip install -r requirements.txt` | Yes | See tech stack |
| Streamlit | Yes for the UI | 1.67.0 in use. `requirements.txt` allows 1.38+, but the UI is only verified on 1.67.0 |
| Git for Windows | For Claude Code | Hooks and skill commands run through Git Bash |
| Claude Code | For agent and skills | |
| Anthropic API key | Optional | LLM narrative and the Ask tab |
| Screener.in login | Optional | Needed for custom ratios such as PEG Ratio |
| Node.js | Optional | Only `scripts/node_price_alert.mjs` (22.14.0 in use) |
| Playwright + browser | Optional | Only for automated UI screenshots; not in `requirements.txt` |

### Environment variables (`.env`, never commit or print it)

| Variable | Purpose | Default |
|---|---|---|
| `ANTHROPIC_API_KEY` or `ANTHROPIC_KEY` | Claude API | none |
| `CLAUDE_MODEL` | Model for the narrative and Ask | `claude-opus-5-5` |
| `LLM_TIMEOUT_S` | LLM timeout | 120 |
| `SCREENER_USERNAME`, `SCREENER_PASSWORD` | Screener login | none |
| `SCREENER_DELAY_S` | Delay between Screener requests | 2.5 |
| `HTTP_TIMEOUT_S` | HTTP timeout | 20 |
| `CACHE_TTL_HOURS` | Default fetch cache | 24 |
| `WEBHOOK_TOKEN` | Bearer token for webhooks | `change-me` (set your own) |
| `NOTIFY_WEBHOOK_URL` | Outbound Slack / Teams / Chat | none |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | Outbound Telegram | none |
| `INVESTOR_DB`, `INVESTOR_OUTPUT` | Override paths (useful in tests) | under `data/` |

### Quick start

```bat
pip install -r requirements.txt
python -m investor.cli ingest data\input\<file>.xlsx
python -m investor.cli fundamentals
python -m investor.cli mf
python -m investor.cli health
python -m streamlit run app\streamlit_app.py
python -m uvicorn api.main:app --port 8000
python -m pytest -q
```

## 4. Tech stack

| Area | Technology |
|---|---|
| Language | Python |
| Data handling | pandas, openpyxl, xlrd |
| Contracts | Pydantic v2 |
| Storage | SQLite (standard library) |
| Fetching / parsing | requests, BeautifulSoup |
| Configuration | YAML (PyYAML), `.env` |
| Templates | Jinja2 (Markdown, HTML); Excel via openpyxl |
| Orchestration | LangGraph |
| LLM | Anthropic Python SDK |
| API | FastAPI, Uvicorn |
| UI | Streamlit (multipage with `st.navigation`) |
| Agent tooling | Claude Code agent, skills, hooks |
| Tests | pytest |

## 5. Architecture

```mermaid
flowchart TD
  U[User] --> CC[Claude Code: portfolio-analyst]
  U --> UI[Streamlit app/]
  CC --> SK[Skills]
  SK --> CLI[investor.cli]
  UI --> G[LangGraph graph.py]
  UI --> E
  API[FastAPI api/main.py] --> G
  API --> E
  CLI --> E[Engine investor/]
  CLI -- run-all --> G
  G --> E
  IN[data/input] --> E
  CFG[config/*.yaml] --> E
  EXT[Screener.in, AMFI, mfapi.in] --> E
  E --> DB[(SQLite)]
  E --> OUT[data/output]
  E -. optional .-> LLM[Claude API]
  HK[Hooks] -. guard and audit .-> CC
```

### Pipeline (`investor/graph.py`)
`ingest → (enrich_equity ∥ enrich_mf) → analyse → narrate → report`

State keys: `file`, `offline`, `use_llm`, `holdings`, `snapshot_id`, `fundamentals`, `mf_metrics`, `result`, `outputs`.

### Repository layout

| Path | Content |
|---|---|
| `investor/` | `ingest`, `screener`, `names`, `mf_nav`, `analytics`, `screens`, `report`, `llm`, `graph`, `db`, `config`, `models`, `cli` |
| `app/streamlit_app.py` | Menu router. **A new page must be listed here** |
| `app/dashboard.py`, `app/pages/` | Dashboard, Monthly review, User manual |
| `api/main.py` | REST and webhooks |
| `config/` | `rules.yaml`, `symbol_map.yaml`, `mf_manual.yaml` |
| `templates/` | Report templates and `scaffold/` blueprints |
| `.claude/` | Agent, skills, hooks, settings, agent memory |
| `scripts/` | `scaffold.py`, price-alert script, `windows/` |
| `tests/` | `test_engine.py`, `test_screens.py`; made-up fixtures with their generator in `fixtures/` |
| `docs/` | This guide |
| `data/` | `input/` (source of truth), `output/`, database, audit log |

### Data model (`investor/models.py`)
`Holding`, `Fundamentals`, `MFMetrics`, `Flag`, `StockScore`, `PortfolioSummary`, `AnalysisResult`.

SQLite tables: `snapshot`, `holding`, `cache`, `flag_history`, `event`, `price_alert` (defined; check usage before relying on it).

### Behaviour worth knowing
- **ISIN is the identity key.** Never merge companies by similar names (Motherson Sumi Wiring and Samvardhana Motherson are different).
- ICICI codes are not NSE symbols. `symbol_map.yaml` pins the Screener slug and sector; otherwise the client searches by ISIN, then by a strict company-name match (`investor/names.py`, single clear winner only). Broker abbreviations it cannot work out go in `name_aliases`.
- A stock without a mapped sector takes Screener's industry once fundamentals are fetched.
- `symbol_map.yaml -> sector_groups` rolls detailed names into broad sectors before the concentration check.
- Screener: the consolidated page is tried first, then the standalone page if there is no price.
- Fetch cache is 24 hours; the dashboard and `health` / `report` display saved data up to 7 days old.
- Rolling return = mean annualised return of all N-year windows; hidden below `mf_rolling.min_windows`.
- `mf_manual.yaml` (expense ratio 0–5%, month) is read fresh, is display only, and affects no flag or score.
- `rules.yaml` and `symbol_map.yaml` are cached in memory: restart long-running processes after edits.
- Holdings have no purchase dates, so there is no XIRR or tax-lot split.

### Stock screens (`investor/screens.py`)
Limits are in `rules.yaml -> stock_screens`. Used by the dashboard, both report templates and Excel.

| Screen | Rule |
|---|---|
| Sector totals (`sector_totals`) | Invested, value, gains, losses and net unrealised P&L per broad sector, plus a Total row. Dashboard, reports and Excel; no realised P&L without a trade book |
| Best and worst | Highest and lowest `best_worst_n` scores (ties by ROE); no stock appears twice; NO DATA excluded |
| Attractive by sector | `0 < PEG <= max_peg`, `0 < PE <= sector median x pe_vs_sector_median`, `score >= min_score` (70); `per_sector` rows; sectors with fewer than `min_sector_stocks` PE values skipped |

The median is taken over held stocks only. The screens do not detect one-off profits and do not treat banks or REITs differently.

`sector_totals` row keys: `sector`, `stocks`, `invested`, `current_value`, `gains`, `losses`, `pnl`, `pnl_pct`,
`weight_pct`, `in_profit`, `in_loss`. The last row is always `Total`, so consumers that chart or re-sum the rows must
skip it. It does not need fundamentals.

**Expandable table.** `screens.sector_drilldown(res, open_sectors)` returns the rows (stock rows follow their open
sector; `toggle` is set only on sector rows). `dashboard.sector_table` runs as a `st.fragment`, uses
`on_select="rerun"` with `selection_mode="single-cell"`, keeps open sectors in `st.session_state`, and changes the
table key after each click to clear the selection. The reports use `sector_totals` only.

### Report contents (`investor/report.py`, `templates/`)

| Output | Content |
|---|---|
| HTML and Markdown | Snapshot, narrative (optional), flags, stocks, **sector-wise table**, **best and worst**, **attractive PE and PEG**, mutual funds, rolling returns |
| Excel | `Consolidated`, `Flags`, `Fundamentals`, `MF Metrics`, `Stock Scores`, `Sector Totals`, `Best and Worst`, `Attractive PE PEG` (data sheets are left out when empty) |
| `latest.json` | The `AnalysisResult`; the three stock tables are derived at render time and are not stored in it |

To add a report table: compute it in the engine → add it to `report.context()` → both templates → the Excel loop →
a test in `tests/test_screens.py`.

### Testing

`python -m pytest -q`. Tests use made-up fixtures and temporary folders. Rebuild the workbook fixture with
`python tests/fixtures/make_sample_portfolio.py`; if you change it, update the hand-checked totals in
`test_engine.py`. Restart the dashboard after code or YAML changes, then check the page, because the tests do not
exercise the Streamlit screens.

### Dashboard data flow
- Opening the dashboard shows saved data without network calls.
- Loading a file clears the earlier results and fetches only missing data (unless Offline). Each result is saved at once.
- A run held in session state is discarded when a newer snapshot exists.

## 6. Agent

File: `.claude/agents/portfolio-analyst.md`, the default through `settings.json → "agent"`.

| Setting | Value |
|---|---|
| Model | `sonnet` |
| Tools | Read, Grep, Glob, Bash, Write, WebFetch, Skill |
| Preloaded skills | ingest, fundamentals, mf-review, health |
| Memory | Project scope |
| Hooks | WebFetch domain allow-list |

Rules: route to one skill; facts from the CLI first; at most 3 actions ordered by money impact; no trades, stock tips
or tax filing advice; end with *Educational analysis, not investment advice.*

## 7. Skills

| Skill | Trigger | CLI commands | Notes |
|---|---|---|---|
| `portfolio-ingest` | New holdings file | `ingest` | May edit `symbol_map.yaml` |
| `equity-fundamentals` | Stock ratios | `fundamentals`, `stock` | Has `reference.md`; scoped WebFetch hook |
| `mf-review` | Fund returns, overlap | `mf`, `health` | Value Research / Tickertape for human checks |
| `portfolio-health` | Risks, rebalance | `health` | Injects live health JSON on load |
| `investor-report` | `/investor-report` | `ingest`, `fundamentals`, `mf`, `report --llm` | User-invoked only |

## 8. Hooks

| Event | Script | Behaviour |
|---|---|---|
| SessionStart | `session_context.py` | Adds latest snapshot status |
| UserPromptSubmit | `prompt_privacy.py` | Blocks PAN, Aadhaar, demat and bank numbers |
| PreToolUse (Bash) | `guard_bash.py` | Blocks order calls, secret reads, destructive data operations |
| PreToolUse (Edit/Write) | `protect_files.py` | Protects inputs; asks before rule-book changes |
| PreToolUse (WebFetch) | `domain_allowlist.py` | Only approved research domains |
| PostToolUse (CLI) | `audit_log.py` | Appends the audit log |
| PostToolUse (report), Stop | HTTP | Posts to `/webhooks/claude` |

## 9. API details

### CLI (`python -m investor.cli <cmd>`)

| Command | Options | Output |
|---|---|---|
| `ingest <file>` | | Snapshot id, counts, totals, unmapped stocks |
| `fundamentals` | `--isin`, `--refresh` | Ratios per stock |
| `mf` | `--refresh` | NAV, returns, drawdown, rolling returns, expense ratio |
| `health` | | Summary, flags, stock scores |
| `report` | `--llm` | Paths of Markdown, HTML, Excel, JSON |
| `run-all <file\|latest>` | `--offline`, `--llm` | Output paths and HIGH flags |
| `stock <ISIN\|code>` | `--refresh` | Holding, fundamentals, score |

### REST (FastAPI, port 8000; interactive docs at `/docs`)

| Method and path | Auth | Input | Returns |
|---|---|---|---|
| `GET /health` | none | | `{ok, snapshot}` |
| `POST /api/ingest` | Bearer `WEBHOOK_TOKEN` | multipart `file` (.xlsx, .xls, .csv) | `{snapshot_id, holdings, saved_as}`; never overwrites |
| `POST /api/analyze` | Bearer `WEBHOOK_TOKEN` | query `offline=false`, `llm=true` | `{outputs, result}`; notifies on HIGH flags |
| `GET /api/summary` | Bearer `WEBHOOK_TOKEN` | | `{summary, flags}` |
| `GET /api/history` | Bearer `WEBHOOK_TOKEN` | | Snapshot list |
| `POST /webhooks/claude` | Bearer `WEBHOOK_TOKEN` | Claude Code hook JSON | `{}` (no decision) |
| `POST /webhooks/price-alert` | Bearer `WEBHOOK_TOKEN` | `{symbol, price, source}` | `{matched, isin, vs_cost_pct}` |

> **Security:** all `/api/*` and `/webhooks/*` routes need `Authorization: Bearer <WEBHOOK_TOKEN>`; only
> `/health` and the API docs pages are open. Placeholder tokens get HTTP 503. Add new REST routes to the `rest`
> router so they are protected. One shared token, no TLS or rate limit: keep the server on localhost.
> `/api/analyze` uses the LLM by default.

```bat
curl -H "Authorization: Bearer %WEBHOOK_TOKEN%" http://localhost:8000/api/summary
```

### Calling the API

**1. Start the API** from the project folder (`scripts\windows\start.cmd` also starts it):

```bat
python -m uvicorn api.main:app --port 8000
```

**2. Have a token.** `WEBHOOK_TOKEN` in `.env` must be your own value; `scripts\windows\setup.cmd` generates one and
saves it for new command windows. Keep it private. After changing it, restart the API and open a new command window.

**3. Call it** from a command window where `WEBHOOK_TOKEN` is set:

```bat
curl http://localhost:8000/health
curl -H "Authorization: Bearer %WEBHOOK_TOKEN%" http://localhost:8000/api/summary
curl -H "Authorization: Bearer %WEBHOOK_TOKEN%" http://localhost:8000/api/history
curl -H "Authorization: Bearer %WEBHOOK_TOKEN%" -F "file=@C:\path\to\holdings.xlsx" http://localhost:8000/api/ingest
curl -X POST -H "Authorization: Bearer %WEBHOOK_TOKEN%" "http://localhost:8000/api/analyze?offline=false&llm=false"
```

`ingest` saves a new snapshot. `analyze` writes reports and can send a notification when there are HIGH flags.
Leave `llm=false` unless you want holdings sent to the Anthropic API (the default is `true`).

| Response | Meaning | Fix |
|---|---|---|
| 401 `bad token` | Header missing or token differs | Send `Authorization: Bearer <token>`; open a new window; restart the API |
| 503 `set your own WEBHOOK_TOKEN` | Token is blank or a placeholder | Set it in `.env` (or run `setup.cmd`), restart the API |
| 400 on `ingest` | Not an `.xlsx`, `.xls` or `.csv` file | Send a supported file |
| 422 | A required field is missing, such as `file` | Check the request |
| 500 on `ingest` | The workbook sheets were not recognised, or the file is damaged | Check the headers and ISIN columns |
| Connection refused | API not running | Start it (step 1) |

`/health` is the only data route that works without a token. An upload never replaces a file in `data\input`: a
different file with the same name is saved with the date and time added (`saved_as` in the reply).

A 500 can leave the uploaded file in `data\input` even though no snapshot was created.

### External services

| Service | Used for | Code |
|---|---|---|
| `screener.in` (login, search, company pages) | Fundamentals | `screener.py` |
| `amfiindia.com/spages/NAVAll.txt` | ISIN to scheme code, NAV | `mf_nav.py` |
| `api.mfapi.in/mf/<code>` | NAV history | `mf_nav.py` |
| Anthropic API | Narrative, Ask | `llm.py` |

Respect each site's terms. Holding names, values and flags leave the machine when the LLM is used.

## 10. How to enhance

| Task | Steps |
|---|---|
| New rule or flag | Add the threshold to `rules.yaml` → add the check in `analytics.build_flags` → test |
| New metric | Field in `models.py` → compute in the engine → CLI output → both templates → dashboard → test |
| New CLI command | `cmd_*` and sub-parser in `cli.py` → test |
| New skill | `python scripts/scaffold.py skill <name> --desc "..." --trigger "..." --cli <cmd>` |
| New hook | `python scripts/scaffold.py hook <name> --event PreToolUse --desc "..."`, register in `settings.json` |
| New dashboard page | Add under `app/pages/` → list it in `app/streamlit_app.py` |
| New REST route | Declare it with `@rest.get` / `@rest.post` in `api/main.py` (never `@app` for data routes), **above** `app.include_router(rest)` → `tests/test_api.py` checks that it needs the token |
| New broker format | Header spellings and a parser in `ingest.py`; add a fixture |

Checklist for every change: numbers come from code, thresholds from config, `data/input` stays untouched by tooling,
no trading calls, `python -m pytest -q` run.

### Runbook: fix a missing stock or fund

All commands run from the project folder.

**Step 1: find what is missing.** The dashboard lists failures under *"holdings could not be fetched"* after a fetch.
From the project folder you can also run:

```bat
python -m investor.cli fundamentals
```

Look for rows with an `error`, and note the ICICI code (`symbol`, for example `ASIPAI`).

| Message or symptom | Meaning | Go to |
|---|---|---|
| `not found on screener` | No saved code, and ISIN and name search found nothing | Step 2 |
| `no ratios on company page` | The code is wrong, or Screener shows no price for it | Step 2 |
| `ConnectionError`, `Timeout`, `HTTPError` | Network, proxy or Screener limit | Wait, then run Step 4 again |
| Wrong company's figures | A bad match | Step 2: a saved code overrides the match |
| Blank PE or PEG only | Screener gives no value (for example losses) | Nothing to fix |

**Step 2: get the Screener code.** Search the company on screener.in and open its page. The code is the part of the
address after `/company/`:

| Page address | Code |
|---|---|
| `https://www.screener.in/company/ASIANPAINT/consolidated/` | `ASIANPAINT` |
| `https://www.screener.in/company/541865/` | `541865` (BSE number) |

Check that it is the same company. Similar names can be different companies.

**Step 3: edit `config\symbol_map.yaml`.** Add one line under `equity:`, indented two spaces. The left side is the
ICICI code from your file. Do not add a second line for a code that is already there; change the existing one.

```yaml
equity:
  ASIPAI: {screener: "ASIANPAINT"}      # Asian Paints Ltd
```

Optional, for many stocks with the same abbreviation, add the word under `name_aliases:` instead:

```yaml
name_aliases:
  PAX: PASSENGER                        # broker word: full word
```

**Step 4: fetch and verify** (replace `ASIPAI` with your code):

```bat
python -m investor.cli stock ASIPAI --refresh
```

Check that `slug` is the code you entered, `error` is `null`, and the Screener `price` is close to the price in your file.

**Step 5: refresh the results.** Restart the dashboard (it reads the YAML files only at start): close its command window,
then run:

```bat
python -m streamlit run app\streamlit_app.py
```

Open the **Stocks (ICICI)** tab. For reports, run `python -m investor.cli report`. You do **not** need to change or
re-upload the Excel file, and the saved line works for future uploads.

**New or odd sector.** If a stock shows a sector of its own, add its industry name to a group under `sector_groups:`
in the same file, then restart. (A `sector:` written on an `equity:` line is applied only when a file is loaded, so load
the file again after adding one.)

**A stock or fund is missing from the list altogether.** This is a workbook problem, not a matching problem:
the row needs an ISIN; the sheet needs its usual header row (`Stock Symbol` and `ISIN Code` for ICICI, `ISIN` and
`Quantity Available` for Zerodha); fund ISINs start with `INF`; and a repeated ISIN is counted only once (first row).

**Mutual funds**

| Problem | Fix |
|---|---|
| NAV or returns blank | `python -m investor.cli mf --refresh` |
| `ISIN not in AMFI NAVAll` | Check the ISIN in the workbook |
| Expense ratio blank (new fund) | Add the ISIN to `config\mf_manual.yaml` (see below), then run `python -m investor.cli report` |
| Fund in the wrong bucket or `Other` | Add a keyword under `mf_buckets` in `config\rules.yaml`, then restart |

```yaml
funds:
  INF000000000:          # fund name (use the real ISIN)
    expense_ratio: null  # replace with the percent, 0 to 5
    as_of: null          # month, for example "2026-11"
```

**How matching works (for code changes).** `screener.ScreenerClient.resolve_slug`: saved code in `symbol_map.yaml` →
cached slug (90 days) → ISIN search → `names.best_match` (single clear winner). Failed fetches are not cached, so a
retry is always safe. If a naming pattern fails repeatedly, extend `investor/names.py` and add both a positive and a
"must not match" case to `tests/test_engine.py`, then run `python -m pytest -q`.

## 11. Known issues and technical debt

| Priority | Item | Suggested fix |
|---|---|---|
| Medium | One shared token for REST and webhooks; no TLS or rate limit | Separate tokens; put behind a proxy if exposed |
| Low | A new Screener industry counts as its own sector until added to `sector_groups` | Warn about ungrouped names |
| Medium | Fetching many stocks is sequential and slow; the UI waits | Background job with status |
| Medium | `MF_LAGGARD` 10% cut-off is hard-coded | Move to `rules.yaml` |
| Medium | Expense ratios are manual; 4 funds were blank on 29 Nov; values are base ratios from Tickertape | Find a licensed source; store the basis as a field |
| Medium | Stock screens apply company ratios to banks and REITs | Sector-specific rules in `stock_screens` |
| Medium | PE / PEG can reflect one-off profits | Add an earnings-quality check (for example the ROE to ROCE gap) |
| Low | Dashboard imports private helpers from `cli.py` | Move them into a shared module |
| Medium | No realised P&L: holdings files have no sale transactions | Import the ICICI trade book / capital gains statement |
| Low | The dashboard once stopped responding after a restart on 29 Nov (cause not established) | Start with `--server.headless true`; capture the console output if it recurs |
| Low | A running Streamlit server reloads `app/*.py` but keeps old `investor/*` modules in memory, so a dashboard edit that depends on a changed `investor/` function raises a `KeyError` until the server is restarted | Restart the server after editing anything under `investor/` |
| Low | No automated tests for the Streamlit pages | Add `streamlit.testing` smoke tests with a temporary database |

## 12. Change log

### 29 Nov 2026

| Area | Change | Main files |
|---|---|---|
| Mutual funds | NAV and NAV date in reports; hand-filled expense ratio; 1 / 3 / 5-year rolling returns; zero NAV values skipped | `mf_nav.py`, `models.py`, `mf_manual.yaml`, templates |
| Dashboard | Menu router; Dashboard, Monthly review and User manual pages; all fund columns; saved data shown on open | `app/` |
| Upload | Old results cleared; missing data fetched with progress; **Fetch missing data** button | `app/dashboard.py` |
| Screener | Standalone page fallback; company-name match; saved codes and aliases | `screener.py`, `names.py`, `symbol_map.yaml` |
| Sectors | Screener industry fallback; broad `sector_groups` | `analytics.py`, `symbol_map.yaml` |
| Screens | Sector totals, best / worst and attractive PE-PEG on the dashboard and in reports | `screens.py`, `report.py`, templates, `rules.yaml` |
| Upload safety | Dashboard uploads never replace a file in `data/input` | `ingest.py`, `app/dashboard.py` |
| API | `/api/*` require the token; placeholder tokens refused; `/api/ingest` never overwrites | `api/main.py`, `tests/test_api.py` |
| Tests | Fixed made-up workbook replaces the dependency on `data/input` | `tests/` |
| Stock tables | Sector-wise invested and unrealised gain / loss added to the Stocks tab, HTML, Markdown and Excel | `screens.py`, `app/dashboard.py`, `report.py`, templates |
| Sector drill-down | Click a sector to show or hide its stocks in the same table; expand / collapse all | `screens.py`, `app/dashboard.py` |
| Sector drill-down PE | PE column on the Stocks tab sector table: each stock shows its PE (blank if loss-making or no fundamentals); a sector row shows the median of its positive PEs; Total is blank. Test added | `screens.py`, `app/dashboard.py`, `tests/test_screens.py` |
| Symbol map | `PIIND` (P I Industries) and `TUBIN` (Tube Investments) pinned with sectors. Stored snapshots keep "Unclassified" until the holdings file is ingested again | `symbol_map.yaml` |
| Documents | This guide, user manual, README and Windows guide updated | `docs/`, `README.md`, `WINDOWS_GUIDE.md` |
| Documents | Plain-English one-page use case for non-technical readers | `docs/USE_CASE_ONE_PAGER.md` |

## 13. Enhancement ideas

| Idea | Needs |
|---|---|
| XIRR and tax lots (`tax-harvest` skill) | ICICI trade book and Zerodha tradebook import |
| SIP planner | SIP data; target allocation in `rules.yaml` |
| Month-on-month review | Compare snapshots, separating new money from market movement |
| Fund holdings overlap and tracking error | A reliable data source |
| Annual report reader | A forked-context skill |
| MCP server over `investor.cli` | Wrapper exposing the commands |

---
_Educational tooling. Not investment advice._
