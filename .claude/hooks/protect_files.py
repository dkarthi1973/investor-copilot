#!/usr/bin/env python3
"""PreToolUse(Edit|Write): inputs are read-only; rule-book changes need a human yes."""
from pathlib import Path

from _common import PROJECT, ask, audit, deny, read_event

ev = read_event()
path = (ev.get("tool_input") or {}).get("file_path", "")
try:
    rel = Path(path).resolve().relative_to(PROJECT.resolve()).as_posix()
except ValueError:
    rel = path

if rel.startswith("data/input/") or rel.endswith(".env") or rel.endswith("investor.db"):
    audit({"hook": "protect_files", "decision": "deny", "path": rel})
    deny(f"{rel} is protected (source holdings / secrets / database).")
if rel == "config/rules.yaml":
    ask("You are changing the investment rule-book thresholds. Confirm this change.")
