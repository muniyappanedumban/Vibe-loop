"""Drawn emojis in written text (emoji keyboard, features.emojiKeyboard; mobile/src/lib/mojiText.ts writes them).

One drawn emoji = a normal emoji, then invisible Unicode tag letters (U+E0020 to U+E007F) naming it: v, b or i (our icons), 1 to 4 digits, the cancel tag.
vibeloop2 MED: tag letters anywhere else could hide inside a word ("b<tag>ad" reads "bad") and slip past a word filter. So every JSON body
is cleaned once, before any route or filter sees it (TagClean, an ASGI middleware): a valid sequence stays as it is, every other tag letter
is removed. plain() gives the normal emoji only, for word checks, previews and notifications."""
import json
import re

_SEQ = re.compile(r"(️?)([\U000E0062\U000E0069\U000E0076])([\U000E0030-\U000E0039]{1,4})\U000E007F")
_TAG = re.compile(r"[\U000E0000-\U000E007F]")
_KEEP = "\x00"     # a placeholder that can't come in (readable.text turns a NUL into U+FFFD before anything is stored)


def _valid(m: re.Match, s: str) -> bool:
    n = int("".join(chr(ord(c) - 0xE0000) for c in m.group(3)))
    start = m.start() - 1
    return 1 <= n <= 1000 and start >= 0 and _pictograph(s[start])


def _pictograph(ch: str) -> bool:
    o = ord(ch)
    return 0x1F300 <= o <= 0x1FAFF or 0x2600 <= o <= 0x27BF


def clean(s: str) -> str:
    """Valid drawn-emoji sequences stay; every other tag letter goes."""
    if not s or not _TAG.search(s): return s
    kept: list[str] = []
    def hold(m: re.Match) -> str:
        if not _valid(m, s): return m.group(1)
        kept.append(m.group(0)); return _KEEP
    t = _TAG.sub("", _SEQ.sub(hold, s.replace(_KEEP, "")))
    it = iter(kept)
    return "".join(next(it) if c == _KEEP else c for c in t)


def plain(s: str) -> str:
    """The text as an older app shows it: the normal emoji, no tags."""
    return _TAG.sub("", s) if s else s


def deep(v):
    if isinstance(v, str): return clean(v)
    if isinstance(v, dict): return {k: deep(x) for k, x in v.items()}
    return [deep(x) for x in v] if isinstance(v, list) else v


_MARKS = (b"\xf3\xa0\x80", b"\xf3\xa0\x81", b"\\udb40", b"\\uDB40")      # tag letters as UTF-8, or as JSON escapes


def clean_body(body: bytes) -> bytes:
    if not any(m in body for m in _MARKS): return body
    try: return json.dumps(deep(json.loads(body)), ensure_ascii=False).encode()
    except (ValueError, UnicodeDecodeError, RecursionError): return body      # not JSON: the route refuses it as before


RAW = ("/webhooks/", "/v1/webhooks/", "/partner-api/", "/v1/partner-api/", "/measure/", "/v1/measure/")
"""Bodies checked with a signature over their exact bytes (payment and payout webhooks, partner feeds, advertisers' servers): never changed
(vibeloop2 MED: a cleaned body would no longer match, and the sender's retries would be refused for ever)."""


class TagClean:
    """Pure ASGI: JSON request bodies only; nothing else is read or changed."""
    def __init__(self, app): self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope.get("method") not in ("POST", "PUT", "PATCH"): return await self.app(scope, receive, send)
        headers = dict(scope.get("headers") or [])
        ct = headers.get(b"content-type", b"").split(b";")[0].strip().lower()
        from .route_path import route_path
        if ct != b"application/json" or route_path(scope).startswith(RAW): return await self.app(scope, receive, send)      # the route's address, also behind a root_path
        chunks, more = [], True
        while more:
            msg = await receive()
            if msg["type"] != "http.request": return await self.app(scope, _replay(chunks + [msg], receive), send)
            chunks.append(msg.get("body", b"")); more = msg.get("more_body", False)
        body = b"".join(chunks); new = clean_body(body)
        if new is not body:
            scope = {**scope, "headers": [(k, str(len(new)).encode() if k == b"content-length" else v) for k, v in scope.get("headers") or []]}
        return await self.app(scope, _replay([{"type": "http.request", "body": new, "more_body": False}], receive), send)


def _replay(msgs, receive):
    q = [m if isinstance(m, dict) else {"type": "http.request", "body": m, "more_body": False} for m in msgs]
    async def again():
        return q.pop(0) if q else await receive()
    return again
