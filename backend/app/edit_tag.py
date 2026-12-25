"""UX 56: "someone else changed this" for admin editors that keep no version number (promotions, the catalogue, a person's role and
suspension), as settings already have (settings_guard ?was=). The page sends back the tag of what it showed; when what is stored now has
another tag, nothing is saved and the answer is 409 {code: "changed"}. No tag sent: saved as before (older pages keep working)."""
import hashlib, json
from fastapi import HTTPException


def tag(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, default=str, separators=(",", ":")).encode()).hexdigest()[:16]


def check(was: str | None, now, what: str) -> None:
    if was and was != tag(now):
        raise HTTPException(409, {"code": "changed", "message": f"Someone else changed this {what} after you opened it, so nothing was saved. The newest is loaded now: check and save again."})
