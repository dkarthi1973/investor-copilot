---
name: {{name}}
description: {{description}}. Use when the user asks about {{trigger}}.
argument-hint: "[arg]"
allowed-tools: Bash(python -m investor.cli {{cli_cmd}} *), Read
# --- optional, uncomment as needed -------------------------------------------
# disable-model-invocation: true      # only via /{{name}} (side effects / network / cost)
# user-invocable: false               # background knowledge only Claude loads
# context: fork                       # run in an isolated subagent, return a summary
# agent: Explore                      # which agent runs the fork
# model: haiku                        # cheaper model for mechanical skills
# paths: ["data/input/**"]            # auto-load only when these files are in play
# hooks:
#   PreToolUse:
#     - matcher: "WebFetch"
#       hooks:
#         - type: command
#           command: python "${CLAUDE_PROJECT_DIR}/.claude/hooks/domain_allowlist.py"
---

# {{title}}

## Live context (optional, runs before Claude sees the skill)
<!-- !`python -m investor.cli health` -->

## Steps
1. Run `python -m investor.cli {{cli_cmd}} $ARGUMENTS` and read the JSON.
2. Interpret it using [reference.md](reference.md). Thresholds come from `config/rules.yaml`.
3. Answer: bottom line → evidence table → ≤3 things to evaluate.

## Never
- Compute numbers yourself. Use the CLI output only.
