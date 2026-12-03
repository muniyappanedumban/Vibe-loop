# Screen → API → DB mapping (vlq #196)

`SCREEN_API_DB_MAPPING.csv` is generated from the code, not written by hand. To regenerate it after a change:

    backend/.venv/bin/python scripts/gen_screen_api_map.py

Each row is one API call found in an app or admin screen file:

| Column | Meaning |
|---|---|
| `app` | mobile or admin |
| `screen_file` | the screen file that makes the call |
| `method`, `client_path` | the call as written; template parts become `{p}` |
| `route` | the FastAPI route that answers it |
| `handler` | module and function of that route |
| `tables_lower_bound` | tables the handler references directly as `M.<Model>` |

Tables used only through helper functions are not followed, so treat the list as a minimum.

## Result at generation (develop, 28 Nov 2026)

- 953 calls from 115 screen files (was 692 / 98): the generator now also reads API paths handed to wrapper helpers
  (`useLoad('/me/x')`, ternaries, helper arguments). Those rows are marked `found_by = literal`; a literal is kept only if it
  matches a real route, so navigation names and asset paths are not counted.
- 3 calls UNMATCHED (listed in the CSV): dynamic action segments; no dead calls.
- 452 route-methods are not referenced by any screen (was 619): webhooks, public site/SSR, health/metrics, sandbox tools,
  realtime-only paths and endpoints whose screens are still on the task list. vibeloop2's register
  docs/registers/UNCALLED_ROUTES.csv classifies them.
