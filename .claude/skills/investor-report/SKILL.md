---
name: investor-report
description: End-to-end monthly investor review. Ingests the latest holdings file, refreshes Screener fundamentals and MF metrics, writes Markdown/HTML/Excel reports with a Claude API narrative, and summarises them. Use for "full review", "monthly report", "generate investor report".
argument-hint: "[path-to-xlsx] [--offline]"
disable-model-invocation: true
allowed-tools: Bash(python -m investor.cli *), Bash(python3 -m investor.cli *), Read, Glob
---

# Investor report (workflow skill)

This skill orchestrates the other skills' commands in a fixed order. It is **user-invoked only**
(`/investor-report`), because a full refresh makes network calls and writes files.

Arguments: `$ARGUMENTS`

## Pipeline
1. **Ingest** (skip if no path was given and a snapshot already exists):
   `python -m investor.cli ingest <path>`
2. **Enrich** (skip both if `--offline` was given):
   `python -m investor.cli fundamentals`, then `python -m investor.cli mf`.
   Errors on individual rows are OK. Record them in "Data gaps".
3. **Render**: `python -m investor.cli report --llm`
   This writes `data/output/investor_report_<ts>.{md,html}` and `consolidated_<ts>.xlsx`.
   `--llm` calls the Claude API (`CLAUDE_MODEL`, default claude-opus-5-5; needs `ANTHROPIC_API_KEY`). If the call fails, a deterministic narrative is used.
4. **Review**: Read the generated `.md`. Check that the narrative contains no "⚠️ Numbers not found"
   warning. If it does, tell the user which numbers to distrust.
5. **Reply** with:
   - 3-line bottom line (value, P&L %, biggest structural issue)
   - Top 3 actions (from the HIGH/MEDIUM flags)
   - Data gaps (stocks/funds with fetch errors)
   - Paths of the generated files

The Stop hook then POSTs the session result to the FastAPI webhook, which can notify Slack/Teams.
