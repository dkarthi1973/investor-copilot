#!/usr/bin/env python3
"""PostToolUse(Bash, if=investor CLI): append an audit line for every data operation."""
from _common import audit, read_event

ev = read_event()
ti = ev.get("tool_input") or {}
resp = ev.get("tool_response") or {}
out = resp.get("stdout", "") if isinstance(resp, dict) else str(resp)
audit({"hook": "audit_log", "session": ev.get("session_id"), "command": ti.get("command", "")[:300],
       "ok": not (isinstance(resp, dict) and resp.get("interrupted")), "stdout_head": out[:400]})
