# Investor Copilot: one agent, many skills (Claude Code reference build)

A personal investor utility for a consolidated **ICICI Direct stock** + **Zerodha Coin mutual-fund** portfolio.
Developers: see [docs/DEVELOPER_GUIDE.md](docs/DEVELOPER_GUIDE.md) (architecture, API, enhancement guide, change log).
Users: open the **User manual** page in the dashboard.

It is built as a worked example of the Claude Code building blocks: **agent → skills → scripts → templates → hooks → webhooks**,
running on your local stack plus the Claude API for narration (Python, FastAPI, Streamlit, SQLite, Pydantic, LangChain, LangGraph, Node).

---

## 1. Why "one agent + many skills" (and when not)

| | Many specialised agents | **One agent + skills** (this repo) |
|---|---|---|
| Context | Each agent re-learns the portfolio; hand-offs lose detail | One context, shared facts, no hand-off loss |
| Cost/latency | N system prompts, N tool loops | Skill bodies load **only when needed** (progressive disclosure: ~1 line per skill until invoked) |
| Governance | Hooks/permissions duplicated per agent | One permission set + hooks; skills can add scoped hooks |
| Change | Add a capability = new agent + routing | Add a folder under `.claude/skills/` |

**Still use a subagent** when a task would flood the context (e.g. reading 200 annual reports). Do it with a
skill that sets `context: fork`, so it stays *a skill of the same agent* running in an isolated window, not a
separate persona.

### The layers in this repo
```
User ─▶ portfolio-analyst (the ONE agent, .claude/agents)      ← persona, routing, boundaries
          │ loads on demand
          ├─ skill: portfolio-ingest      ─┐
          ├─ skill: equity-fundamentals    │  SKILL.md = when + how (instructions)
          ├─ skill: mf-review              │  reference.md = domain knowledge
          ├─ skill: portfolio-health       │  allowed-tools = least privilege
          └─ skill: investor-report (/cmd) ─┘
                     │ every skill calls ONE script layer
                     ▼
          python -m investor.cli <cmd>  ── investor/ (Pydantic models, SQLite, Screener, AMFI, rules)
                     ▲                              │
   hooks: SessionStart · UserPromptSubmit ·         ├─ templates/*.j2 → MD / HTML / Excel reports
          PreToolUse · PostToolUse · Stop(http) ────┼─▶ FastAPI /webhooks/claude ─▶ Slack/Teams/Telegram
                                                    └─ LangGraph twin (graph.py) ◀─ FastAPI / Streamlit / cron
```
**Design rule:** the LLM never does arithmetic. Python computes every number. Claude
explains the numbers and prioritises them. `llm.py` even flags any number in the narrative that
isn't in the computed facts.

---

## 2. Setup (≈10 minutes)

> **Windows:** follow [WINDOWS_GUIDE.md](WINDOWS_GUIDE.md). Command Prompt only: `scripts\windows\setup.cmd` → `doctor.cmd` → `start.cmd`.

```bash
# 1. project
unzip investor-copilot.zip && cd investor-copilot
# optional: python -m venv .venv && source .venv/bin/activate   (the Windows scripts use system Python by default)
pip install -r requirements.txt

# 2. secrets
cp .env.example .env        # fill SCREENER_USERNAME / SCREENER_PASSWORD / WEBHOOK_TOKEN / ANTHROPIC_API_KEY
export WEBHOOK_TOKEN=<same value as .env>   # the shell that runs `claude` needs it for HTTP hooks

# 3. Claude API (narrative + Ask tab): set ANTHROPIC_API_KEY in .env
#    optional: CLAUDE_MODEL (default claude-opus-5-5), LLM_TIMEOUT_S (default 120)

# 4. your data
cp /path/to/consolidated.xlsx data/input/
python -m investor.cli ingest data/input/consolidated.xlsx
python -m pytest -q         # uses made-up data in tests/fixtures, never your files in data/input
```

**Screener tip (for PEG / EPS / Promoter holding in one shot):** log in to screener.in → open any company →
*Edit ratios* in the top box → add **PEG Ratio**, **EPS**, **Promoter holding**. Those custom ratios then
appear in `#top-ratios` for your session, and the client reads them directly (`peg_src: screener`).
Without login, PEG is computed as PE ÷ 3-year profit CAGR (`peg_src: computed`).

**Windows note:** you work in cmd. Claude Code runs the hook commands (`python "$CLAUDE_PROJECT_DIR/..."`)
through Git Bash, so install Git for Windows. See WINDOWS_GUIDE.md.

---

## 3. Run it: three ways, same engine

| Mode | Command | Use for |
|---|---|---|
| **Claude Code** (interactive analyst) | `claude` in the repo (auto-starts as `portfolio-analyst`) | questions, reasoning, what-ifs |
| **Streamlit** dashboard | `python -m streamlit run app/streamlit_app.py` | Dashboard, Monthly review, User manual; Q&A via the Claude API |
| **FastAPI** + webhooks | `uvicorn api.main:app --port 8000` | automation, alerts, Claude hooks endpoint |
| Headless batch | `python -m investor.cli run-all data/input/x.xlsx --llm` | cron / Task Scheduler monthly run |

Example prompts in Claude Code:
- "Load the new file in data/input" → **portfolio-ingest**
- "Check PRICOL and Exide fundamentals: PE, PEG, ROE, ROCE, promoter holding" → **equity-fundamentals**
- "I have 21 funds. Which ones overlap, and what would a 10-fund version look like?" → **mf-review**
- "What are the three most important fixes?" → **portfolio-health**
- `/investor-report data/input/x.xlsx` → full pipeline (user-invoked only)

**Run Claude Code itself on Ollama (optional, fully local):** Ollama ≥0.14 speaks the Anthropic Messages API:
```bash
export ANTHROPIC_AUTH_TOKEN=ollama ANTHROPIC_BASE_URL=http://localhost:11434 ANTHROPIC_API_KEY=""
claude --model qwen3-coder        # needs a tool-calling model with a large context; small models struggle with skills
```
Privacy: the app's narrative and Streamlit Q&A send holding names, values and flags to the Anthropic API.
If you point Claude Code at Ollama as above, don't export those variables in the shell that runs the app.

### What the dashboard and reports show

| Area | Content |
|---|---|
| **Dashboard** | Overview, flags, stocks, mutual funds, Ask. Loading a file fetches missing data; **Fetch missing data** resumes it |
| Stocks tab | Ratios, broad sector and industry, score, **best and worst** list, **attractive PE and PEG by sector** |
| Mutual funds tab | NAV, expense ratio, returns, drawdown, 1 / 3 / 5-year rolling returns |
| **Monthly review** | Guided run: bottom line, first flags, data gaps, report downloads, snapshot history |
| **User manual** | Architecture and day-to-day use |
| Reports | Markdown, HTML and Excel, including the sector-wise table and both stock screens |

### Configuration files

| File | Controls |
|---|---|
| `config/rules.yaml` | Flag limits, stock scoring, `stock_screens`, `mf_rolling`, fund buckets and themes |
| `config/symbol_map.yaml` | Screener codes, `name_aliases`, `sector_groups` |
| `config/mf_manual.yaml` | Hand-filled expense ratios (percent, 0 to 5). Display only |

Stocks are matched to Screener by saved code, then ISIN, then a strict company-name match, so a new upload normally
needs no change to the workbook. Restart the dashboard after editing `rules.yaml` or `symbol_map.yaml`.

---

## 4. How to CREATE each building block (step by step)

### 4.1 Agent (`.claude/agents/<name>.md`)
1. `python scripts/scaffold.py agent research-analyst --desc "..." --skill equity-fundamentals`
   (or type `/agents` in Claude Code to use the interactive wizard).
2. Frontmatter fields used here: `name`, `description` (when to delegate), `tools` (allow-list),
   `model`, `skills` (**preloaded** into the agent), `memory: project`, `initialPrompt`, `hooks`.
3. Body = system prompt: routing table → facts-first rule → answer shape → boundaries.
4. Make it the session default with `"agent": "portfolio-analyst"` in `.claude/settings.json`, or run it ad hoc
   with `claude --agent portfolio-analyst`.

### 4.2 Skill (`.claude/skills/<name>/SKILL.md` + supporting files)
1. `python scripts/scaffold.py skill tax-harvest --desc "..." --trigger "tax loss harvesting" --cli tax`
2. Write the **description** carefully. It is the only part Claude sees until the skill is used, so front-load the trigger words.
3. Key frontmatter:
   | Field | Used in | Why |
   |---|---|---|
   | `allowed-tools` | all | Pre-approve exactly the CLI sub-command (least privilege) |
   | `argument-hint` + `$ARGUMENTS` | ingest, report | `/portfolio-ingest data/input/x.xlsx` |
   | `disable-model-invocation: true` | investor-report | Side-effecting workflow → only you trigger it |
   | `` !`command` `` (dynamic context) | portfolio-health | Live JSON injected **before** Claude reads the skill |
   | `hooks:` | equity-fundamentals | Skill-scoped WebFetch domain allow-list |
   | `context: fork` + `agent:` | (template) | Heavy research in an isolated window |
4. Put long domain knowledge in `reference.md` and link it. Keep SKILL.md short.
5. Add the CLI sub-command in `investor/cli.py`, then a test in `tests/`.
6. Optional: list it under `skills:` in the agent to preload it.

### 4.3 Scripts (`investor/cli.py`)
One CLI, many sub-commands, **compact JSON on stdout** (what Claude reads) and full detail in SQLite and
`data/output/` (what you read). This keeps the agent's context small and the numbers reproducible.

### 4.4 Templates
- `templates/report.md.j2` and `report.html.j2`: investor report (Jinja2, Indian ₹ grouping filter).
- `templates/scaffold/*`: blueprints for new skills, agents and hooks (used by `scripts/scaffold.py`).

### 4.5 Hooks (`.claude/settings.json` + `.claude/hooks/*.py`)
| Event | Script | Behaviour |
|---|---|---|
| `SessionStart` | `session_context.py` | Injects the latest snapshot value and HIGH flags as `additionalContext` |
| `UserPromptSubmit` | `prompt_privacy.py` | **exit 2** blocks prompts containing PAN/Aadhaar/demat/card numbers |
| `PreToolUse` Bash | `guard_bash.py` | JSON `permissionDecision: deny` for order APIs, `.env` reads, destructive SQL, shell POSTs |
| `PreToolUse` Edit/Write | `protect_files.py` | Deny edits to `data/input`, `.env`, DB; **ask** for `config/rules.yaml` |
| `PreToolUse` WebFetch | `domain_allowlist.py` | Agent- and skill-scoped: only screener / valueresearch / tickertape / AMFI / mfapi |
| `PostToolUse` Bash (`if: Bash(python -m investor.cli *)`) | `audit_log.py` | Appends to `data/audit.jsonl` |
| `PostToolUse` (`if: ...report *`) + `Stop` | **type: http** | POSTs the event to FastAPI `/webhooks/claude` with a Bearer token |

Create a new one with `python scripts/scaffold.py hook <name> --event PreToolUse --desc "..."`, register it in
settings.json, then check it with `/hooks` in Claude Code. You can test any hook offline:
```bash
echo '{"tool_input":{"command":"cat .env"}}' | python .claude/hooks/guard_bash.py
```

### 4.6 Webhooks (FastAPI `api/main.py`)
- **Inbound from Claude Code:** `/webhooks/claude` (HTTP hooks). It replies instantly (an empty body means "no decision"),
  does the work in the background, and notifies when the session ends with HIGH findings.
- **Inbound from anything:** `/webhooks/price-alert`, e.g. `node scripts/node_price_alert.mjs PRILI 735.5`,
  TradingView alerts, or n8n. It matches against your holdings and reports the move vs your average cost.
- **REST (`/api/*`):** needs the same header, `Authorization: Bearer <WEBHOOK_TOKEN>`. `/health` is open.
- **Outbound:** `NOTIFY_WEBHOOK_URL` (Slack/Teams/Google Chat) and/or Telegram bot.
- `allowedHttpHookUrls` in settings.json restricts where hooks may POST, and `allowedEnvVars` restricts which env vars headers can read.

---

## 5. Example: what the utility found on the original sample file (offline run, before fundamentals)
_Historical illustration. Your current file will give different findings._

| Sev | Finding |
|---|---|
| HIGH | 100% of direct equity is auto components / batteries, a single-sector bet |
| HIGH | WardWizard is down 94% and needs a thesis review (tiny ₹ impact, possible loss set-off) |
| MED | 21 funds; 3 mid-cap, 3 international; **2 identical Nifty India Defence index funds**; 2 tech/digital funds; 2 US-equity FoFs |
| MED | Thematic/sectoral is 23.7% of MF (guide ≤20%) |
| MED | Pricol 29.6% and Motherson 24.6% of the stock book |
| INFO | Equity is only 5.8% of the portfolio, so MF structure matters far more than stock picking |

---

## 6. Extending (each is a new skill, not a new agent)
- `tax-harvest`: needs tradebook import (buy dates) → LTCG/STCG lots, ₹1.25 L LTCG exemption usage.
- `sip-planner`: redirect SIPs from duplicate funds into target buckets.
- `annual-report-reader`: `context: fork` skill that reads PDFs and returns a 10-line summary.
- MCP: expose `investor.cli` as an MCP server so other tools and agents can reuse the same engine.

*Educational tooling. Not investment advice. Use the Screener/Value Research/Tickertape data in line with their terms, for your own holdings.*
