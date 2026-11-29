"""Shared helpers for Claude Code hook scripts (stdin JSON in, JSON/exit-code out)."""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime
from pathlib import Path

PROJECT = Path(os.environ.get("CLAUDE_PROJECT_DIR", Path(__file__).resolve().parents[2]))
AUDIT = PROJECT / "data" / "audit.jsonl"


def read_event() -> dict:
    try:
        return json.load(sys.stdin)
    except Exception:
        return {}


def deny(reason: str, event: str = "PreToolUse") -> None:
    """Structured deny: Claude sees the reason and can adapt instead of retrying blindly."""
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": event, "permissionDecision": "deny", "permissionDecisionReason": reason}}))
    sys.exit(0)


def ask(reason: str) -> None:
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse", "permissionDecision": "ask", "permissionDecisionReason": reason}}))
    sys.exit(0)


def audit(record: dict) -> None:
    AUDIT.parent.mkdir(parents=True, exist_ok=True)
    record = {"at": datetime.now().isoformat(timespec="seconds"), **record}
    with AUDIT.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
