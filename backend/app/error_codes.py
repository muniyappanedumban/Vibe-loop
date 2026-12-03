"""What kind of error it was, so that an app doesn't have to read the sentence (R114 port of ae276b753). The header X-Error-Code beside every error; the body stays as it is.
Off unless the server is started with ERROR_CODES=1.   GET /errors/catalog: every code and what the app does with it."""
import os
from fastapi import APIRouter, FastAPI, HTTPException, Request
from fastapi.exception_handlers import http_exception_handler, request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

router = APIRouter(tags=["errors"])
HEADER = "X-Error-Code"
CODES = {"bad_request": (400, "Show the message; let the person correct it."), "auth_required": (401, "Send the person to sign in."), "step_up_required": (401, "Ask them to confirm it's them, then try again."),
         "forbidden": (403, "Say why; don't try again."), "feature_off": (403, "Hide the way in; don't try again."), "not_found": (404, "Say it isn't available and go back."),
         "conflict": (409, "Load it again, then let the person decide."), "too_large": (413, "Show the limit from the message."), "unsupported": (415, "Ask for another kind of file."),
         "invalid": (422, "Mark the fields named in detail."), "rate_limited": (429, "Wait as long as Retry-After says."), "server_error": (500, "Try once more, then offer Support."), "unavailable": (503, "Try again after a short wait."),
         "read_only": (423, "Say that it can only be read for now."), "update_required": (426, "Ask for an update of the app."), "timeout": (504, "Try once more.")}
BY_STATUS = {s: c for c, (s, _) in reversed(CODES.items())}      # reversed: the first code of a status is its general one

def on() -> bool: return os.environ.get("ERROR_CODES") == "1"

def code_for(status: int, detail=None) -> str:
    if isinstance(detail, dict) and detail.get("code") in CODES: return detail["code"]
    if status == 403 and isinstance(detail, str) and ("turned off" in detail or "switched off" in detail): return "feature_off"
    return BY_STATUS.get(status, "server_error" if status >= 500 else "bad_request")

async def http_error(req: Request, e: StarletteHTTPException):
    r = await http_exception_handler(req, e)
    if on(): r.headers[HEADER] = code_for(e.status_code, e.detail)
    return r

async def invalid(req: Request, e: RequestValidationError):
    r = await request_validation_exception_handler(req, e)
    if on(): r.headers[HEADER] = "invalid"
    return r

class ErrorCodeMiddleware:
    """Outermost: errors that middleware sends (maintenance, update, too busy, timeout) never reach the handlers above. Pure ASGI."""
    def __init__(self, app): self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or not on(): return await self.app(scope, receive, send)
        async def coded(msg):
            if msg.get("type") == "http.response.start" and msg["status"] >= 400 and not any(k.lower() == HEADER.lower().encode() for k, _ in msg.get("headers", [])):
                msg = {**msg, "headers": [*msg.get("headers", []), (HEADER.lower().encode(), code_for(msg["status"]).encode())]}
            await send(msg)
        await self.app(scope, receive, coded)

def install(app: FastAPI) -> None:
    app.add_middleware(ErrorCodeMiddleware); app.include_router(router); app.add_exception_handler(StarletteHTTPException, http_error); app.add_exception_handler(RequestValidationError, invalid)

@router.get("/errors/catalog")
def catalog():
    if not on(): raise HTTPException(404, "Not available")
    return {"items": [{"code": c, "status": s, "appShould": a} for c, (s, a) in CODES.items()]}
