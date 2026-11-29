---
name: system-python-no-venv
description: Virtual environment is deliberately disabled (USE_VENV=0 in setup.cmd); Windows scripts must work with system Python
metadata:
  type: project
---

As of 2026-11-29 the user has deliberately disabled the virtual environment (`USE_VENV=0` in `scripts/windows/setup.cmd`).

**Why:** the user's own choice "at the moment", so it may be reverted later; no further reason given.

**How to apply:** do not suggest re-enabling the venv as the fix for setup errors. Make or keep scripts working with system Python.
