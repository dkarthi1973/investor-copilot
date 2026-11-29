#!/usr/bin/env python3
"""SessionStart: inject a factual one-paragraph portfolio status so every session starts grounded."""
import json
import sqlite3

from _common import PROJECT

db = PROJECT / "data" / "investor.db"
text = "No portfolio snapshot loaded yet. Holdings files go in data/input/."
if db.exists():
    try:
        c = sqlite3.connect(db)
        snap = c.execute("SELECT id, created_at, invested, current_value, source_file FROM snapshot "
                         "ORDER BY id DESC LIMIT 1").fetchone()
        if snap:
            sid, at, inv, cur, src = snap
            hi = [r[0] for r in c.execute(
                "SELECT message FROM flag_history WHERE snapshot_id=? AND severity='HIGH'", (sid,))]
            text = (f"Latest portfolio snapshot #{sid} ({at}, from {src}): invested ₹{inv:,.0f}, "
                    f"current ₹{cur:,.0f} ({100*(cur-inv)/inv:+.1f}%). "
                    f"HIGH flags: {' | '.join(m.rstrip('.') for m in hi) if hi else 'none recorded (run health)'}.")
    except sqlite3.Error as e:
        text = f"Portfolio DB present but unreadable: {e}"
print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": text}}))
