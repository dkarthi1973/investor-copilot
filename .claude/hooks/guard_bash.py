#!/usr/bin/env python3
"""PreToolUse(Bash) guard: block trading calls, secret reads and destructive data ops."""
import re

from _common import audit, deny, read_event

ev = read_event()
cmd = (ev.get("tool_input") or {}).get("command", "")
low = cmd.lower()

RULES = [
    (r"(kite\.zerodha\.com|api\.kite\.trade|place_order|placeorder|/orders\b|breeze.*order|icicidirect.*order)",
     "Trading/order APIs are out of scope. This utility is analysis-only."),
    (r"(^|[\s;&|])(cat|type|more|less|head|tail|grep|sed|awk)\b[^|;&]*\.env\b",
     ".env holds Screener credentials. The CLI reads them; Claude must not."),
    (r"\brm\b[^;&|]*(data/input|data\\input|investor\.db)",
     "Deleting holdings inputs or the database is blocked. Archive instead."),
    (r"\bsqlite3\b[^;&|]*\b(drop|delete|update)\b",
     "Direct destructive SQL is blocked. Use the investor CLI."),
    (r"\b(curl|wget)\b[^;&|]*(--data|-d\s|-X\s*POST|-F\s)",
     "Outbound POSTs from the shell are blocked. Use the FastAPI notifier."),
]
for pattern, reason in RULES:
    if re.search(pattern, low):
        audit({"hook": "guard_bash", "decision": "deny", "command": cmd[:300], "reason": reason})
        deny(reason)
# exit 0 with no output -> normal permission flow continues
