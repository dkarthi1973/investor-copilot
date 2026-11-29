#!/usr/bin/env python3
"""Scaffold new Claude Code building blocks from templates/scaffold.

  python scripts/scaffold.py skill tax-harvest --desc "Find loss-making lots to set off gains" --trigger "tax loss harvesting" --cli tax
  python scripts/scaffold.py agent research-analyst --desc "Deep-dive company research" --skill equity-fundamentals
  python scripts/scaffold.py hook block-weekend --event PreToolUse --desc "No fetches on weekends"

After scaffolding a skill, wire its script: add a sub-command to investor/cli.py.
"""
import argparse
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TPL = ROOT / "templates" / "scaffold"


def render(tpl: str, **kw) -> str:
    return re.sub(r"\{\{(\w+)\}\}", lambda m: str(kw.get(m.group(1), m.group(0))), tpl)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("kind", choices=["skill", "agent", "hook"])
    p.add_argument("name")
    p.add_argument("--desc", required=True)
    p.add_argument("--trigger", default="this topic")
    p.add_argument("--cli", default="health")
    p.add_argument("--skill", default="portfolio-health")
    p.add_argument("--event", default="PreToolUse")
    a = p.parse_args()
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,63}", a.name):
        raise SystemExit("name must be kebab-case, 2-64 chars")
    title = a.name.replace("-", " ").title()
    kw = dict(name=a.name, title=title, description=a.desc, trigger=a.trigger,
              cli_cmd=a.cli, first_skill=a.skill, event=a.event)

    if a.kind == "skill":
        d = ROOT / ".claude" / "skills" / a.name
        d.mkdir(parents=True, exist_ok=False)
        (d / "SKILL.md").write_text(render((TPL / "SKILL.template.md").read_text(), **kw), encoding="utf-8")
        (d / "reference.md").write_text(f"# {title}: reference\n\nDefinitions, thresholds, examples.\n", encoding="utf-8")
        print(f"created {d}/SKILL.md (+ reference.md). Add it to the agent's `skills:` list if it should be preloaded.")
    elif a.kind == "agent":
        f = ROOT / ".claude" / "agents" / f"{a.name}.md"
        if f.exists():
            raise SystemExit(f"{f} exists")
        f.write_text(render((TPL / "agent.template.md").read_text(), **kw), encoding="utf-8")
        print(f"created {f}. Run it with: claude --agent {a.name}")
    else:
        f = ROOT / ".claude" / "hooks" / f"{a.name.replace('-', '_')}.py"
        if f.exists():
            raise SystemExit(f"{f} exists")
        f.write_text(render((TPL / "hook.template.py").read_text(), **kw), encoding="utf-8")
        print(f"created {f}. Register it in .claude/settings.json under hooks.{a.event}")


if __name__ == "__main__":
    main()
