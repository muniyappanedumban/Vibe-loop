"""CAT10K M089.A10 error catalogue (vibeloop4): every API error keeps its plain-language `detail` and now also carries a
stable `code`, so apps can react to the kind of error (show sign-in, retry later, explain a switch-off) without parsing
text. Existing responses are unchanged apart from the added key; structured details (e.g. step_up_required) keep theirs.
  GET /errors/catalog   every code with what it means and what the app should do (public, cacheable)
"""
from fastapi import APIRouter, HTTPException, Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.responses import JSONResponse

router = APIRouter()
CATALOG = {
    "bad_request": (400, "The request isn't valid.", "Show the message; let the person correct the input."),
    "auth_required": (401, "Not signed in, or the session expired.", "Send the person to sign in."),
    "step_up_required": (401, "Confirm it's you before this action.", "Show the confirm-identity sheet, then retry with X-Step-Up."),
    "forbidden": (403, "Not allowed for this account.", "Explain; don't retry."),
    "feature_off": (403, "This feature is switched off right now.", "Hide the entry point; don't retry."),
    "not_found": (404, "It doesn't exist or isn't visible to you.", "Show 'not available' and go back."),
    "conflict": (409, "It changed or already exists.", "Refresh, then let the person decide."),
    "too_large": (413, "The file or request is too big.", "Show the limit from the message."),
    "unsupported": (415, "This type isn't supported.", "Ask for a different file type."),
    "invalid": (422, "A field is missing or has the wrong format.", "Highlight the fields listed in detail."),
    "rate_limited": (429, "Too many tries in a short time.", "Wait for Retry-After seconds, then retry."),
    "unavailable": (503, "Temporarily unavailable.", "Retry after a short wait."),
    "server_error": (500, "Something went wrong on our side.", "Retry once; if it persists, offer Support."),
}
BY_STATUS = {400: "bad_request", 401: "auth_required", 403: "forbidden", 404: "not_found", 409: "conflict", 413: "too_large",
             415: "unsupported", 422: "invalid", 429: "rate_limited", 503: "unavailable", 500: "server_error"}

def code_for(status: int, detail) -> str:
    if isinstance(detail, dict) and isinstance(detail.get("code"), str): return detail["code"]
    if status == 403 and isinstance(detail, str) and ("turned off" in detail or "switched off" in detail or detail.startswith("Feature ")): return "feature_off"
    return BY_STATUS.get(status, "bad_request" if 400 <= status < 500 else "server_error")

async def with_code(request: Request, exc: HTTPException):
    resp = await http_exception_handler(request, exc)
    try:
        import json
        body = json.loads(resp.body)
        if isinstance(body, dict) and "code" not in body:
            body["code"] = code_for(exc.status_code, exc.detail)
            return JSONResponse(body, status_code=resp.status_code, headers={k: v for k, v in resp.headers.items() if k.lower() not in ("content-length", "content-type")})
    except Exception: pass
    return resp

@router.get("/errors/catalog")
def catalog():
    return {"items": [{"code": c, "status": s, "meaning": m, "appShould": a} for c, (s, m, a) in CATALOG.items()]}


async def validation_with_code(request: Request, exc):
    from fastapi.exception_handlers import request_validation_exception_handler
    import json
    resp = await request_validation_exception_handler(request, exc)
    body = json.loads(resp.body); body["code"] = "invalid"
    return JSONResponse(body, status_code=resp.status_code)
