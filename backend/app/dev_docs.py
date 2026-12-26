"""Developer page (owner 20 Dec audit: business keys, webhooks and a sandbox existed, no page that explains them; features.devDocs, OFF).
Docs only: one plain page drawn from the app's own routes, so it never lists a route that does not exist. No keys are issued here;
a business makes its keys in its own panel (biz_api). Nothing secret is shown: no hosts, keys or internal routes."""
import html
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session
from .biz_webhooks import EVENTS
from .db import get_db

KEY = "devDocs"
PUBLIC = ("/business-api/", "/v1/business-api/")
router = APIRouter(tags=["developers"])


def on(db: Session) -> bool:
    from .realtime import feature
    return feature(db, None, "devDocs") is True


def routes(app) -> list[tuple[str, str, str]]:
    """From the app's own routes, so the page never names one that does not exist. Only the public ones are read: the whole list of the app (thousands of routes) took
    the first reader 20 seconds, and everybody on the same server waited with them."""
    from fastapi.openapi.utils import get_openapi
    from .route_index import addresses
    mine = [r for r in app.routes if any(str(a).startswith(PUBLIC) for a in addresses(r))]
    out = [(m.upper(), p, ((o.get("description") or o.get("summary") or "").strip().splitlines() or [""])[0])
           for p, ops in (get_openapi(title="LoopVib", version="1", routes=mine).get("paths") or {}).items() if p.startswith(PUBLIC) for m, o in ops.items()]
    return sorted(out, key=lambda x: (x[1], x[0]))


def _row(m: str, p: str, d: str) -> str:
    return "<tr><td><code>" + html.escape(m) + "</code></td><td><code>" + html.escape(p) + "</code></td><td>" + html.escape(d) + "</td></tr>"


PAGE = """<!DOCTYPE html><html lang="en-IN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>LoopVib for developers</title>
<style>body{font:15px/1.6 system-ui,sans-serif;max-width:900px;margin:auto;padding:24px;color:#0e1838}code{background:#eaf2ff;padding:1px 4px;border-radius:4px}td{padding:4px 8px;vertical-align:top;border-bottom:1px solid #dfe5f5}</style></head><body>
<h1>LoopVib for developers</h1>
<p>A checked business makes its own keys in its LoopVib business panel. Send them as <code>Authorization: Bearer lvb_…</code>. Give each new message an <code>Idempotency-Key</code> so a retry is never sent twice.</p>
<h2>API</h2><table>@ROWS@</table>
<h2>Webhooks</h2><p>LoopVib calls your https address with ids and states only, never a customer's words. Each call carries a signature: HMAC-SHA256 with your secret over <code>&lt;t&gt;.&lt;body&gt;</code>. Check it and the time before you trust the call. Failed calls are retried, then given up.</p><ul>@EV@</ul>
<h2>Rules</h2><p>Message only people who said yes; a person can stop a business at any time, and LoopVib then refuses the message.</p></body></html>"""


@router.get("/developers", response_class=HTMLResponse)
def page(request: Request, db: Session = Depends(get_db)):
    if not on(db): raise HTTPException(404, "Not found")
    rows = "".join(_row(m, p, d) for m, p, d in routes(request.app)) or "<tr><td>No API parts are on.</td></tr>"
    ev = "".join("<li><code>" + html.escape(x) + "</code></li>" for x in EVENTS)
    return HTMLResponse(PAGE.replace("@ROWS@", rows).replace("@EV@", ev))
