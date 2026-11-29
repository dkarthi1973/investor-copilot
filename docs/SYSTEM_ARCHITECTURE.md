# Investor Copilot: System Architecture

A personal investor utility. It consolidates **ICICI Direct stock holdings** and **Zerodha Coin
mutual-fund holdings** from one workbook, enriches them with **Screener.in** fundamentals and
**AMFI / mfapi.in** NAV history, applies a rule-book (`config/rules.yaml`) and produces a
prioritised investor report.

**Design principle: ONE agent, MANY skills, ONE CLI.** Claude reasons and explains; the CLI is the
only code path that touches data and computes numbers.

Legend used in all diagrams: 🟣 Agent · 🟢 Skills · 🟠 Hooks / guard rails · 🔵 Deterministic engine · ⚪ Data & external.

---

## 1. High-level system architecture

```mermaid
flowchart TB
    USER(["👤 Investor"])

    subgraph CLAUDE["Claude Code runtime (interactive path)"]
        direction TB
        AGENT["🟣 AGENT: portfolio-analyst<br/>single persona · default via settings.json<br/>routes intent → one skill<br/>facts first · max 3 actions · HIGH/MEDIUM/LOW"]

        subgraph SKILLS["🟢 SKILLS (loaded on demand)"]
            direction LR
            S1["portfolio-ingest<br/>load holdings file"]
            S2["equity-fundamentals<br/>Screener ratios & score"]
            S3["mf-review<br/>returns, overlap, consolidation"]
            S4["portfolio-health<br/>rule-book flags → actions"]
            S5["investor-report<br/>full monthly write-up<br/>(user-invoked)"]
        end

        MEM[("🟣 Agent memory<br/>.claude/agent-memory<br/>user · feedback · project")]

        subgraph HOOKS["🟠 HOOKS (guard rails · audit · context)"]
            direction LR
            H1["SessionStart<br/>session_context"]
            H2["UserPromptSubmit<br/>prompt_privacy"]
            H3["PreToolUse<br/>guard_bash · protect_files"]
            H4["PostToolUse<br/>audit_log"]
            H5["Stop / report<br/>HTTP webhook"]
        end

        PERM["🟠 Permissions (settings.json)<br/>allow: investor.cli, pytest<br/>deny: read .env, write data/input"]
    end

    subgraph ENGINE["🔵 Deterministic engine: python -m investor.cli"]
        direction TB
        CLI["cli.py<br/>ingest · fundamentals · mf · health<br/>report · stock · run-all"]
        ING["ingest.py"]
        SCR["screener.py + screens.py"]
        MFN["mf_nav.py"]
        ANA["analytics.py<br/>rule-book engine"]
        REP["report.py + templates/*.j2"]
        LLM["llm.py<br/>narrate (optional)"]
    end

    subgraph CFG["⚪ Config (behaviour lives here, not in prompts)"]
        direction LR
        RULES["rules.yaml<br/>thresholds"]
        SYMS["symbol_map.yaml<br/>ICICI code → NSE"]
        MFM["mf_manual.yaml"]
    end

    subgraph DATA["⚪ Data"]
        direction LR
        INPUT[/"data/input/*.xlsx<br/>READ-ONLY source of truth"/]
        DB[("SQLite<br/>data/investor.db<br/>snapshots")]
        OUT[/"data/output/<br/>report.md · report.html"/]
        AUDIT[/"data/audit.jsonl"/]
    end

    subgraph EXT["⚪ External sources"]
        direction LR
        SCRN(("Screener.in"))
        AMFI(("AMFI / mfapi.in"))
        ANTH(("Anthropic API"))
    end

    subgraph HEADLESS["🔵 Headless twin (no Claude Code needed)"]
        direction LR
        GRAPH["graph.py<br/>LangGraph pipeline"]
        API["FastAPI api/main.py<br/>/api · /webhooks"]
        UI["Streamlit app/<br/>dashboard · monthly review"]
        CRON["cron / Task Scheduler<br/>monthly_review.cmd"]
    end

    USER -->|"asks in plain English"| AGENT
    AGENT -->|"routes by intent"| SKILLS
    AGENT <--> MEM
    S1 & S2 & S3 & S4 & S5 -->|"run CLI, read JSON"| CLI
    HOOKS -. "wrap every tool call" .-> AGENT
    PERM -. "enforces" .-> AGENT

    CLI --> ING & SCR & MFN & ANA & REP
    REP --> LLM
    ING --> DB
    ING -. reads .-> INPUT
    SCR --> SCRN
    MFN --> AMFI
    LLM --> ANTH
    ANA --> DB
    ANA -. thresholds .-> RULES
    ING -. mapping .-> SYMS
    MFN -.-> MFM
    REP --> OUT
    H4 --> AUDIT
    H5 -->|"POST /webhooks/claude"| API

    CRON --> GRAPH
    UI --> GRAPH
    API --> GRAPH
    GRAPH -->|"same engine"| ENGINE

    classDef agent fill:#7c3aed,stroke:#4c1d95,color:#fff,stroke-width:3px;
    classDef skill fill:#16a34a,stroke:#14532d,color:#fff,stroke-width:2px;
    classDef hook fill:#f97316,stroke:#7c2d12,color:#fff;
    classDef engine fill:#2563eb,stroke:#1e3a8a,color:#fff;
    classDef data fill:#e5e7eb,stroke:#6b7280,color:#111;
    class AGENT,MEM agent;
    class S1,S2,S3,S4,S5 skill;
    class H1,H2,H3,H4,H5,PERM hook;
    class CLI,ING,SCR,MFN,ANA,REP,LLM,GRAPH,API,UI,CRON engine;
    class RULES,SYMS,MFM,INPUT,DB,OUT,AUDIT,SCRN,AMFI,ANTH data;
```

---

## 2. Agent → skill routing

```mermaid
flowchart LR
    Q(["User intent"]) --> A{{"🟣 portfolio-analyst<br/>route by intent"}}
    A -->|"new / updated holdings file"| S1["🟢 portfolio-ingest<br/>cli ingest"]
    A -->|"stock ratios, 'is X ok?'"| S2["🟢 equity-fundamentals<br/>cli fundamentals / stock"]
    A -->|"fund returns, overlap,<br/>'too many funds'"| S3["🟢 mf-review<br/>cli mf"]
    A -->|"risks, allocation,<br/>'what to fix'"| S4["🟢 portfolio-health<br/>cli health"]
    A -->|"full write-up /<br/>monthly review"| S5["🟢 investor-report<br/>user runs /investor-report<br/>cli report --llm"]

    S1 & S2 & S3 & S4 & S5 --> J[("JSON facts<br/>from CLI / SQLite")]
    J --> N["🟣 Agent narrates:<br/>Bottom line → Evidence table →<br/>≤3 actions tagged HIGH / MEDIUM / LOW<br/>+ rule that fired"]

    classDef agent fill:#7c3aed,stroke:#4c1d95,color:#fff,stroke-width:3px;
    classDef skill fill:#16a34a,stroke:#14532d,color:#fff,stroke-width:2px;
    class A,N agent;
    class S1,S2,S3,S4,S5 skill;
```

---

## 3. Request lifecycle with guard rails (sequence)

```mermaid
sequenceDiagram
    autonumber
    actor U as Investor
    participant SS as 🟠 SessionStart hook
    participant PP as 🟠 prompt_privacy hook
    participant AG as 🟣 Agent (portfolio-analyst)
    participant SK as 🟢 Skill (e.g. portfolio-health)
    participant GB as 🟠 guard_bash / protect_files
    participant CLI as 🔵 investor.cli
    participant DB as SQLite + rules.yaml
    participant AL as 🟠 audit_log
    participant WH as FastAPI webhook

    SS-->>AG: latest snapshot summary (context)
    U->>PP: "What's wrong with my portfolio?"
    PP-->>AG: prompt screened (no secrets / PII leak)
    AG->>SK: route by intent, load skill
    SK->>GB: python -m investor.cli health
    GB-->>SK: allowed (only investor.cli is whitelisted)
    SK->>CLI: execute
    CLI->>DB: read snapshot, apply rule-book
    DB-->>CLI: flags + scores
    CLI-->>AG: JSON (facts)
    AL-->>AL: append to data/audit.jsonl
    AG-->>U: Bottom line · Evidence · ≤3 actions (HIGH/MED/LOW)
    Note over AG,U: Educational analysis, not investment advice
    AG->>WH: Stop hook → POST /webhooks/claude
```

---

## 4. Headless twin (LangGraph pipeline)

The same engine runs without Claude Code, for FastAPI, Streamlit and scheduled jobs.

```mermaid
flowchart LR
    START((start)) --> N1["ingest<br/>load_workbook / latest snapshot"]
    N1 --> N2["enrich_equity<br/>Screener.in"]
    N1 --> N3["enrich_mf<br/>AMFI / mfapi"]
    N2 --> N4["analyse<br/>rule-book"]
    N3 --> N4
    N4 --> N5["narrate<br/>optional LLM"]
    N5 --> N6["report<br/>md + html"]
    N6 --> END((end))

    classDef engine fill:#2563eb,stroke:#1e3a8a,color:#fff;
    class N1,N2,N3,N4,N5,N6 engine;
```

---

## 5. Component reference

| Layer | Component | Location | Responsibility |
|---|---|---|---|
| 🟣 Agent | `portfolio-analyst` | `.claude/agents/portfolio-analyst.md` | Single persona; routes intent, explains results, enforces answer shape and boundaries |
| 🟣 Agent memory | user / feedback / project notes | `.claude/agent-memory/portfolio-analyst/` | Persists preferences and project gotchas across sessions |
| 🟢 Skill | `portfolio-ingest` | `.claude/skills/portfolio-ingest/` | Load ICICI + Zerodha workbook into a new SQLite snapshot |
| 🟢 Skill | `equity-fundamentals` | `.claude/skills/equity-fundamentals/` | Screener.in PE, ROCE, ROE, promoter holding, PEG, 3y CAGR, score |
| 🟢 Skill | `mf-review` | `.claude/skills/mf-review/` | 1y/3y/5y returns, volatility, drawdown, overlap, consolidation shortlist |
| 🟢 Skill | `portfolio-health` | `.claude/skills/portfolio-health/` | Rule-book flags to a prioritised action list |
| 🟢 Skill | `investor-report` | `.claude/skills/investor-report/` | Full monthly write-up (user-invoked `/investor-report`) |
| 🟠 Hooks | `session_context`, `prompt_privacy`, `guard_bash`, `protect_files`, `audit_log`, `domain_allowlist` | `.claude/hooks/` | Session context, privacy, blocking unsafe commands/edits, audit trail |
| 🟠 Permissions | allow / ask / deny | `.claude/settings.json` | Whitelist `investor.cli` and `pytest`; deny `.env` reads and `data/input` writes; ask before editing `rules.yaml` |
| 🔵 Engine | CLI + modules | `investor/` | Only code path that touches data; deterministic numbers |
| 🔵 Headless | LangGraph, FastAPI, Streamlit | `investor/graph.py`, `api/`, `app/` | Run the same engine without Claude Code |
| ⚪ Config | `rules.yaml`, `symbol_map.yaml`, `mf_manual.yaml` | `config/` | Thresholds and mappings; change behaviour here, not in prompts |
| ⚪ Data | SQLite, output, audit | `data/` | Snapshots, generated reports, audit log. `data/input/` is read-only |

---

## 6. Value addition of the Claude agent and skills

### 6.1 Why an agent

| Value | How it shows up here |
|---|---|
| **Intent routing in plain English** | "Is PRICOL overvalued?", "too many funds?", "what should I fix?" each map to the right skill and CLI command. No menus or flags to remember. |
| **Facts first, opinion second** | The agent must run the CLI and read its JSON before writing anything. Numbers never come from model memory or its own arithmetic (non-negotiable rule 1). |
| **Investor-grade explanation** | Turns 100+ raw flags into: bottom line, evidence table, then at most 3 actions ranked by money impact (HIGH/MEDIUM/LOW), each citing the `rules.yaml` rule that fired. |
| **Judgement across signals** | Reads context a rule engine cannot, for example a stock down about 49% that still scores STRONG on fundamentals versus one down 53% that scores WEAK. Each is treated differently. |
| **Consistent persona and boundaries** | One agent, one voice. No trades, no stock tips, no tax advice; always framed as "evaluate" with the disclaimer. |
| **Persistent memory** | Remembers preferences (for example "no unrequested questions") and project gotchas (system Python, one ISIN per call) so users do not repeat themselves. |
| **Self-correcting stale context** | Cross-checks session-start hints against live CLI output (the hook said "no HIGH flags"; `health` showed 18). |

### 6.2 Why skills

| Value | How it shows up here |
|---|---|
| **One capability per skill** | Ingest, fundamentals, MF review, health and report are separate, testable units. Adding a capability is a new folder, not a rewrite of the agent. |
| **Loaded on demand** | Only the instructions needed for the current task enter context, which keeps token cost and noise low even with a large portfolio. |
| **Thin wrapper over one CLI** | Every skill calls `python -m investor.cli <cmd>`. The same logic serves Claude, FastAPI, Streamlit and cron, so results are identical everywhere. |
| **Behaviour lives in config** | Thresholds sit in `config/rules.yaml`, so tuning a rule (for example "too many funds > 10") needs no prompt edits and is reviewable in version control. |
| **Reusable and shareable** | Skills are plain Markdown in the repo and travel with it on GitHub. A new teammate gets the full workflow on clone. |
| **User-invoked workflows** | Heavy or side-effecting work (`/investor-report`) is started by the user, not by the model's own initiative. |

### 6.3 Why hooks and permissions around them

| Value | How it shows up here |
|---|---|
| **Secrets protection** | `.env` (Screener credentials) is unreadable by the agent; the hook blocks even indirect access, as seen when a command mentioning it was refused. |
| **Source data integrity** | `data/input/` is write-protected; the user's holdings files are never edited. |
| **No trading, ever** | No broker APIs exist in the repo, and hooks block order-style commands. |
| **Auditability** | Every `investor.cli` call is appended to `data/audit.jsonl`. |
| **Least privilege** | Only `investor.cli`, `pytest` and three research domains are allowed; editing `rules.yaml` requires confirmation. |
| **Event integration** | Stop and report events POST to `/webhooks/claude`, allowing notifications or downstream automation. |

### 6.4 Before / after

| Without agent + skills | With agent + skills |
|---|---|
| Open the spreadsheet, build pivots by hand | Ask a question; get a ranked, evidenced answer |
| Risk of misquoted or mis-added numbers | Numbers only from CLI/SQLite, traceable to a snapshot |
| Rules scattered in memory or notes | Rules in one YAML file, cited in every recommendation |
| Monthly review is manual effort | `/investor-report` or cron produces the review |
| Easy to leak or overwrite sensitive files | Hooks and permissions prevent it |
| Insight depends on the analyst's mood | Same persona, same answer shape, every time |

---

## 7. Key architectural decisions

1. **One agent, many skills.** Avoids sub-agent hand-offs; capabilities stay modular.
2. **CLI is the single data path.** Deterministic, testable with `pytest`, reusable by every front end.
3. **LLM narrates, never calculates.** Reduces hallucination risk on financial figures.
4. **Config over prompts.** Thresholds in YAML are auditable and versioned.
5. **Headless twin.** LangGraph gives the same pipeline without an interactive session.
6. **Local-first.** SQLite plus files on the user's machine; secrets never leave `.env`.

*Educational analysis, not investment advice.*
