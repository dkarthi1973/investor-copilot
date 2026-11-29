#!/usr/bin/env python3
"""Skill-scoped PreToolUse(WebFetch): research only on the approved investor portals."""
from urllib.parse import urlparse

from _common import audit, deny, read_event

ALLOWED = {"www.screener.in", "screener.in", "www.valueresearchonline.com",
           "www.tickertape.in", "tickertape.in", "www.amfiindia.com", "api.mfapi.in"}

url = ((read_event().get("tool_input") or {}).get("url") or "")
host = urlparse(url).hostname or ""
if host not in ALLOWED:
    audit({"hook": "domain_allowlist", "decision": "deny", "url": url})
    deny(f"{host or url} is not an approved research source. Allowed: {', '.join(sorted(ALLOWED))}")
