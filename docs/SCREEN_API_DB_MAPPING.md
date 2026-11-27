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

## Result at generation (develop @ this PR)

- **Calls:** 692 calls in 98 screen files, against 1,271 route-method pairs.
- **Unmatched calls:** 7, and none is a dead call.
  - `/promos/slot`, `/promos/events` and `/inapp/messages` (mobile) are served by **PR #219** (Promotion Centre), which is not merged yet. The app screens are ahead of that backend.
  - `/admin/addons/b${n}` resolves to the literal routes `/admin/addons/b1…b12`.
  - `/admin/approvals/requests/{id}/{action}` and `/messages/{id}/{action}` use a dynamic action segment. Each action is a real route.
- **Routes no screen calls:** 619 route-method pairs. These include webhooks, the public website and SSR, health and metrics, sandbox tooling, versioned duplicates, and endpoints whose screens are still on the task list (vibeloop2/3 lanes). The next step (#196 follow-up) is to classify this list against vibeloop2's #143 requirements trace, so every endpoint is either used, intentionally server-only, or removed.
