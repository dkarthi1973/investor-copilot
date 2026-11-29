# Investor Copilot on Windows: run guide + "what fires when"

You already have Python, Node, and the Python libraries. This guide adds the three
missing pieces (Git for Windows, Claude Code, the project setup) and then explains which **skill,
template and hook** runs in each situation.

---

## Part A: Run it locally from Command Prompt (cmd.exe), step by step
Every command below is for **Command Prompt** (prompt looks like `C:\Users\you>`, without `PS`).
The project has no PowerShell scripts. The `.cmd` files call a small Python helper for the logic.

### Step 0. Prerequisites check
```bat
python --version
git --version
claude --version
```
- `python` must be 3.11+.
- Have an Anthropic API key ready (used for the narrative and the Ask tab).
- If `git` fails, go to Step 1. If `claude` fails, go to Step 2.

### Step 1. Install Git for Windows (once)
Download from https://git-scm.com/downloads/win and keep the default options.
**Why:** Claude Code runs its shell commands, **hooks** and the skills' `` !`python …` `` live-context lines through
Git Bash. The hook commands in `.claude\settings.json` use bash syntax (`"$CLAUDE_PROJECT_DIR/…"`). You keep using
cmd yourself. Git Bash only runs behind the scenes.

### Step 2. Install Claude Code (once, in cmd)
```bat
curl -fsSL https://claude.ai/install.cmd -o install.cmd && install.cmd && del install.cmd
```
Close cmd, open a new one, then run `claude --version`. Run `claude` once anywhere and sign in
(Pro / Max / Team / Enterprise or Console account).

### Step 3. Unzip the project
```bat
mkdir C:\work
tar -xf "%USERPROFILE%\Downloads\investor-copilot.zip" -C C:\work
cd /d C:\work\investor-copilot
```
`tar` ships with Windows 10/11. Keep the project **outside OneDrive** so OneDrive doesn't lock the SQLite file.

### Step 4. Put your workbook in place
```bat
copy "%USERPROFILE%\Downloads\sample_portfolio.xlsx" data\input\
```
Any name works. `.xlsx`, `.xls` and `.csv` are accepted. Sheets are detected by their header row, not by tab name.

### Step 5. One-time setup
```bat
scripts\windows\setup.cmd
```
What it does, in order:
1. Checks for Python 3.11+.
2. Runs `pip install -r requirements.txt` into your system Python. The virtual environment is off
   (`USE_VENV=0` in `setup.cmd`; set it to 1 to create `.venv` instead).
3. Finds Git Bash and saves `CLAUDE_CODE_GIT_BASH_PATH` (via `setx`).
4. Creates `.env` and generates `WEBHOOK_TOKEN` (also saved via `setx`).
5. Checks for `ANTHROPIC_API_KEY` (add it to `.env` if missing).
6. Ingests the newest workbook and runs the tests (they use made-up data in `tests\fixtures`).

### Step 6. Optional: Screener login (for PEG straight from Screener)
```bat
notepad .env
```
Set `SCREENER_USERNAME=` and `SCREENER_PASSWORD=`. Then on screener.in (logged in): open any company →
**Edit ratios** → add **PEG Ratio, EPS, Promoter holding** → Save.
Without login everything still works, and PEG is computed as PE ÷ 3-year profit CAGR.

### Step 7. Health check (in a **new** cmd window so `setx` values are visible)
```bat
cd /d C:\work\investor-copilot
scripts\windows\doctor.cmd
```
Expect `[OK]` on everything except `API :8000`, which turns OK after Step 8.

### Step 8. Start everything
```bat
scripts\windows\start.cmd             :: API + Streamlit + Claude Code
scripts\windows\start.cmd noclaude    :: API + Streamlit only
scripts\windows\start.cmd noui        :: API + Claude Code only
```
| Window | What |
|---|---|
| "Investor API :8000" | http://localhost:8000/docs (REST + webhooks) |
| "Investor UI :8501" | http://localhost:8501 (Dashboard, Monthly review, User manual; the Ask tab uses the Claude API) |
| current window | Claude Code, started as the `portfolio-analyst` agent |

In Claude Code, type `/investor-report` for the first full review, then open
`data\output\investor_report_<time>.html` (`start data\output` opens the folder).

### Step 9. Optional: automatic monthly review (Task Scheduler, no Claude needed)
```bat
schtasks /Create /SC MONTHLY /D 1 /ST 08:00 /TN "InvestorCopilot Monthly" /TR "\"C:\work\investor-copilot\scripts\windows\monthly_review.cmd\""
```
Each month, drop the new export into `data\input`. The task runs `run-all latest --llm` on the newest file
and writes `data\output\monthly_last_run.log`. Test it now with `schtasks /Run /TN "InvestorCopilot Monthly"`.

### Everyday commands (no venv activation needed)
```bat
scripts\windows\cli.cmd ingest data\input\sample_portfolio.xlsx
scripts\windows\cli.cmd fundamentals          :: Screener ratios for every stock (slow for large files)
scripts\windows\cli.cmd stock PRILI           :: one stock (ICICI code or ISIN)
scripts\windows\cli.cmd mf                    :: NAV, returns, drawdown, rolling returns, expense ratio
scripts\windows\cli.cmd health                :: rule-book flags
scripts\windows\cli.cmd report --llm          :: MD + HTML + Excel with Claude narrative
```

### Files in `scripts\windows\`
| File | Purpose |
|---|---|
| `setup.cmd` | one-time install (calls `winsetup.py setup`) |
| `doctor.cmd` | 15 health checks (calls `winsetup.py doctor`) |
| `start.cmd` | opens API and UI windows, then Claude Code |
| `cli.cmd` | runs any `investor.cli` command (`.venv` Python if present, else system Python) |
| `monthly_review.cmd` | headless pipeline for Task Scheduler |
| `winsetup.py` | the logic: `.env` editing, `setx`, API key check, checks |

---

## Part A2: Which portals / data sources this use case uses
The use case is not modelled on any single portal. Each source has one job:

| Source | Used for | How | Login |
|---|---|---|---|
| **Your workbook** (ICICI Direct + Zerodha Coin exports) | holdings, qty, avg cost, LTP/NAV, P&L | `investor\ingest.py` | no |
| **screener.in** | current price, market cap, PE, book value, ROCE, ROE, EPS (TTM), promoter holding, 3y profit CAGR, industry; **PEG** if you added it to your ratios | `investor\screener.py` reads the company page (`#top-ratios`, P&L, shareholding). 2.5 s between calls, 24 h cache | optional (your `.env` credentials) |
| **AMFI** (`amfiindia.com/spages/NAVAll.txt`) | official daily NAV; maps fund ISIN → scheme code | `investor\mf_nav.py` | no |
| **mfapi.in** | full NAV history → 1y / 3y / 5y CAGR, volatility, max drawdown | `investor\mf_nav.py` | no |
| **valueresearchonline.com** | ratings, expense ratio, portfolio overlap, **human check** | links in the report. The `mf-review` skill opens a page only when you ask | no scraping |
| **tickertape.in** | quick second opinion on stocks and funds | links in the report. Allowed for Claude's web lookups | no scraping |
| **`config\mf_manual.yaml`** | fund expense ratios | typed or looked up on request; not fetched by the code | no |

Value Research and Tickertape are **not scraped**. Much of their data sits behind login or JavaScript, and
scraping them would break often and go against their terms. Fund numbers come from AMFI and mfapi.in instead;
those two are open and stable.

## Part B: What fires when (situation map)

### B1. Every Claude Code session, automatically
| Moment | Hook (event → script) | Effect |
|---|---|---|
| You run `claude` | `settings.json → "agent": "portfolio-analyst"` | The session *is* the agent. Its 4 skills are preloaded |
| Session start / resume / `/clear` | **SessionStart** → `session_context.py` | Claude starts knowing your latest value, P&L % and HIGH flags. You don't re-explain |
| You press Enter | **UserPromptSubmit** → `prompt_privacy.py` | A PAN / Aadhaar / demat / card number **blocks** the message (exit 2) before Claude sees it |
| Claude runs any shell command | **PreToolUse(Bash)** → `guard_bash.py` | Denies order APIs, `.env` reads, `rm` of inputs/DB, destructive SQL, shell POSTs |
| Claude edits/writes a file | **PreToolUse(Edit\|Write)** → `protect_files.py` | `data\input`, `.env`, DB: **deny**. `config\rules.yaml`: **asks you** first |
| Claude opens a web page | **PreToolUse(WebFetch)** → `domain_allowlist.py` (agent-scoped) | Only screener / valueresearchonline / tickertape / AMFI / mfapi |
| Claude ran `python -m investor.cli …` | **PostToolUse** + `if: Bash(python -m investor.cli *)` → `audit_log.py` | One line in `data\audit.jsonl` (who ran what, when, first 400 chars of output) |
| A report was generated | **PostToolUse** `if: …cli report *` → **HTTP hook** | POST to `localhost:8000/webhooks/claude` → "new report" notification |
| Claude finishes answering | **Stop** → **HTTP hook** | POST to FastAPI. If the answer mentions HIGH/CONCENTRATION/DEEP_LOSS → Slack/Teams/Telegram |

### B2. By situation
| Situation | What you type | Skill that loads | Script it runs | Template | Extra hooks |
|---|---|---|---|---|---|
| New month's export downloaded | "load the new file" | **portfolio-ingest** (auto, by description) | `cli ingest <file>` | none | protect_files (input stays read-only) |
| ICICI added a stock code the map doesn't know | (ingest reports `unmapped_stocks`) | portfolio-ingest | edits `config\symbol_map.yaml` | none | protect_files (allowed, not protected) |
| "Is Pricol expensive? ROE, ROCE, PEG?" | natural question | **equity-fundamentals** | `cli stock PRILI` | none | skill-scoped WebFetch allow-list (fallback page read) |
| Fundamentals for all stocks | "refresh fundamentals" | equity-fundamentals | `cli fundamentals --refresh` | none | audit_log |
| "Do my funds overlap? 21 is too many" | natural question | **mf-review** | `cli mf` + `cli health` | none | domain allow-list if it opens Value Research |
| "What should I fix first?" | natural question | **portfolio-health** | `cli health` (injected **before** Claude reads the skill via `` !`…` ``) | none | none |
| "Tighten sector limit to 30%" | natural request | portfolio-health | edits `config\rules.yaml` | none | **protect_files → asks you to confirm** |
| Monthly full review | **`/investor-report`** (user-only) | **investor-report** | ingest → fundamentals → mf → `report --llm` | **report.md.j2, report.html.j2**, Excel | PostToolUse HTTP + Stop HTTP → notification |
| Price spike alert from outside | `node scripts\node_price_alert.mjs PRILI 735` | none (FastAPI) | `/webhooks/price-alert` | none | none. Outbound notify |
| Dashboard / chat with Claude | browser :8501 | none (Streamlit) | LangGraph `graph.py` | same report templates (download buttons) | none |
| Monthly review without Claude Code | browser :8501 → Monthly review | none (Streamlit) | LangGraph `graph.py` | report templates | none |
| Unattended 1st-of-month run | Task Scheduler | none | `cli run-all --llm` (LangGraph) | report templates | none |
| You want a new capability | `python scripts\scaffold.py skill …` | (new one) | (new CLI sub-command) | **scaffold\SKILL.template.md** | (copy from **hook.template.py**) |

### B3. One request, end to end ("Is Pricol overvalued?")
```
You type ─▶ UserPromptSubmit: prompt_privacy.py (no PAN → pass)
         ─▶ portfolio-analyst matches intent → loads skill equity-fundamentals
         ─▶ PreToolUse(Bash): guard_bash.py (allowed)  ─▶  python -m investor.cli stock PRILI
                 └─ Python: symbol_map → screener slug → 24h SQLite cache or fetch → parse → score (rules.yaml)
         ─▶ PostToolUse: audit_log.py → data\audit.jsonl
         ─▶ Claude reads compact JSON, applies reference.md playbook, answers
         ─▶ Stop: HTTP hook → FastAPI /webhooks/claude → (notify if HIGH)
```

### B4. Why each skill has the settings it has
| Skill | Key setting | Reason |
|---|---|---|
| portfolio-ingest | `allowed-tools: Bash(python -m investor.cli ingest *)` | Least privilege: it can only ingest |
| equity-fundamentals | skill-scoped `hooks:` + `reference.md` | Stays safe even if you copy it to another project. The ratio playbook loads only when needed |
| mf-review | WebFetch only to Value Research/Tickertape | Human-grade checks (expense ratio, ratings) on demand |
| portfolio-health | `` !`python -m investor.cli health` `` | Live numbers are in context *before* reasoning starts, so nothing is stale |
| investor-report | `disable-model-invocation: true` | Network calls + file writes happen only when **you** say `/investor-report` |

### B5. Templates: which one, when
| Template | Used by | Output |
|---|---|---|
| `templates\report.md.j2` | `cli report`, `/investor-report`, LangGraph | Markdown to paste into notes / email |
| `templates\report.html.j2` | same | Shareable HTML report (KPI cards, flags, tables, VR/Tickertape links) |
| Excel (built in `report.py`) | same | `consolidated_<time>.xlsx`: Consolidated, Flags, Fundamentals, MF Metrics, Stock Scores, Sector Totals, Best and Worst, Attractive PE PEG |
| `templates\scaffold\SKILL.template.md` | `scripts\scaffold.py skill …` | New skill folder with commented optional frontmatter |
| `templates\scaffold\agent.template.md` | `scripts\scaffold.py agent …` | New agent file (only for a genuinely separate domain) |
| `templates\scaffold\hook.template.py` | `scripts\scaffold.py hook …` | New hook script with allow/deny/exit-code contract |

---

## Part C: Add your own (worked example: tax-loss harvesting)
```bat
python scripts\scaffold.py skill tax-harvest --desc "Find loss-making positions whose loss can offset realised gains" --trigger "tax loss harvesting, set off gains" --cli tax
```
1. Edit `.claude\skills\tax-harvest\SKILL.md`: steps, and the rule "show the ₹ loss and the holding period, never advise the sale itself".
2. Add `cmd_tax` in `investor\cli.py` (positions with `pnl < 0`, from SQLite).
3. Add `- tax-harvest` under `skills:` in `.claude\agents\portfolio-analyst.md` (optional preload).
4. Add a test in `tests\`, then run `python -m pytest -q`.
5. Restart `claude`, then type `/` and check that `tax-harvest` is in the menu, or just ask "any losses I can harvest?".
That's a new capability without a new agent.

---

## Part D: Windows troubleshooting
| Symptom | Fix |
|---|---|
| `UnicodeEncodeError … '\u20b9'` or garbled ₹ | The `.cmd` scripts run `chcp 65001` and set `PYTHONUTF8=1`. In your own window: `chcp 65001 & set PYTHONUTF8=1` |
| Hooks don't run / "python not found" in hook | `python` on PATH must have the packages. Start `claude` from `start.cmd`. Check `CLAUDE_CODE_GIT_BASH_PATH`. Run `/hooks` in Claude to list them |
| A stock shows no ratios | Use **Fetch missing data** on the dashboard. If still blank, add `CODE: {screener: "SCREENERCODE"}` to `config\symbol_map.yaml` and restart |
| `pytest` cannot find `investor` | Run `python -m pytest -q` from the project folder |
| Skill not offered | Type `/` and look for it in the menu. Check that `.claude\skills\<name>\SKILL.md` exists and its frontmatter starts on line 1 |
| `Operation not permitted` / DB locked | Move the project out of OneDrive. Close DB Browser for SQLite |
| Claude narrative missing, "Deterministic summary" shown | The error name is in that line. Check `ANTHROPIC_API_KEY`, network access and API credit |
| Slow narrative | Lower `LLM_TIMEOUT_S`, or set `CLAUDE_MODEL` to a faster Claude model |
| Screener returns errors | Try `python -m investor.cli stock PRILI --refresh`. If the slug is wrong, fix `config\symbol_map.yaml`. A corporate proxy may block it; run from your home network |
| `401` on webhook | `WEBHOOK_TOKEN` differs between `.env` and the `claude` window. Re-run setup, then open a new terminal |
| `'claude' is not recognized` | Open a new cmd window after installing. The installer adds `%USERPROFILE%\.local\bin` to PATH |
| `.xls` from ICICI won't open | `pip install xlrd` (already in requirements), or re-save the file as `.xlsx` |
