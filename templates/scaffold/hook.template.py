#!/usr/bin/env python3
"""{{event}} hook: {{description}}

stdin : event JSON (session_id, cwd, hook_event_name, tool_name, tool_input, ...)
exit 0: allow / continue. Optional JSON on stdout, e.g.
        {"hookSpecificOutput": {"hookEventName": "{{event}}", "permissionDecision": "deny",
                                "permissionDecisionReason": "..."}}
exit 2: block (on blocking events). stderr is shown to Claude.
"""
from _common import audit, deny, read_event

ev = read_event()
tool_input = ev.get("tool_input") or {}

# --- your rule here ------------------------------------------------------
if False:
    audit({"hook": "{{name}}", "decision": "deny", "input": str(tool_input)[:200]})
    deny("reason Claude will see")
