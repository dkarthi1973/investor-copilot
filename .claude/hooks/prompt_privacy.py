#!/usr/bin/env python3
"""UserPromptSubmit: stop PAN / Aadhaar / demat / bank numbers from entering the transcript."""
import re
import sys

from _common import audit, read_event

prompt = read_event().get("prompt", "")
PATTERNS = {
    "PAN": r"\b[A-Z]{5}[0-9]{4}[A-Z]\b",
    "Aadhaar": r"\b[2-9][0-9]{3}\s?[0-9]{4}\s?[0-9]{4}\b",
    "Demat BO id": r"\b(IN[0-9]{14}|120[0-9]{13})\b",
    "Card number": r"\b(?:\d[ -]?){15,16}\b",
}
hits = [k for k, p in PATTERNS.items() if re.search(p, prompt)]
if hits:
    audit({"hook": "prompt_privacy", "decision": "block", "types": hits})
    print(f"Blocked: prompt appears to contain {', '.join(hits)}. Remove personal identifiers and resend. "
          "The analysis never needs them.", file=sys.stderr)
    sys.exit(2)
