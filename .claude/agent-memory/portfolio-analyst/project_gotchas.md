---
name: project-gotchas
description: Non-obvious traps in this repo's tooling (Streamlit reload, python -I, fundamentals --isin, symbol_map vs stored snapshots)
metadata:
  type: project
---

- **Restart Streamlit after editing `investor/*`.** A running server reloads `app/dashboard.py` but keeps the old `investor.screens` in memory, which produced a `KeyError: 'pe'` on 2026-11-29. **How to apply:** after changing anything under `investor/`, restart the server on 8501 (ask first; it is the user's process).
- **Do not run project Python with `-I`.** It drops the user site-packages, and pydantic then fails with `typing_objects.DEPRECATED_ALIASES_IDS`. The "run Python with -I" advice applies to untrusted downloaded files, not this repo's own code.
- **`fundamentals --isin` takes ONE ISIN per call.** Passing it several times keeps only the last. **How to apply:** loop over ISINs.
- **`symbol_map.yaml` changes do not reach stored snapshots.** The sector is saved at ingest, so stocks stay "Unclassified" until the holdings file is ingested again (creates a new snapshot). Ask before ingesting.
- **`db.load_holdings(snapshot_id)` returns a tuple `(holdings, ...)`**, not a list. Unpack it.

Related: [[project-system-python-no-venv]]
