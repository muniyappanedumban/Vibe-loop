# Screen exception-state audit (EM-23-018)

`scripts/audit_screen_states.py` writes `SCREEN_STATE_AUDIT.csv`. For every exported screen in `mobile/src/screens` and
`mobile/src/chat/screens` it records whether the screen's own code handles **loading**, **error**, **empty** and
**offline** states, and whether it calls the API. A screen that calls the API with no error handling is flagged in the
`gap` column. That column is the list to fix.

It is a static, pattern-based check. It reads the code and doesn't run it. `scripts/crawl-mobile.mjs` covers the
runtime side, finding blank screens and thrown errors. Loading and empty states are reported for review rather than
flagged as gaps, because many screens render cached data first and have no list that can be empty.

Re-run after changes: `python3 scripts/audit_screen_states.py`.
