import base64, hashlib, hmac
import httpx

TIMEOUT = httpx.Timeout(10.0)

class ProviderError(Exception):
    """Provider call failed; message is safe to show (never contains secrets)."""

class ProviderRefused(ProviderError):
    """Definite: the gateway did not and will not create anything for this call. Every other ProviderError is "outcome unknown"."""

def call_create(name: str, post, what: str = "payment link") -> dict:
    """Run a create call and separate "definitely not created" from "don't know".
    Definite: never connected, or a 4xx answer (except 408/409/425, where an earlier copy may have been accepted)."""
    try: r = post()
    except (httpx.ConnectError, httpx.ConnectTimeout, httpx.PoolTimeout) as e: raise ProviderRefused(f"{name} unreachable ({type(e).__name__})")
    except httpx.HTTPError as e: raise ProviderError(f"{name} unreachable ({type(e).__name__})")
    if 400 <= r.status_code < 500 and r.status_code not in (408, 409, 425): raise ProviderRefused(f"{name} refused the {what} — {err_text(r)}")
    if r.status_code >= 300: raise ProviderError(f"{name} gave no clear answer — {err_text(r)}")
    return body_of(name, r)

def body_of(name: str, r) -> dict:
    try: j = r.json()
    except ValueError: raise ProviderError(f"{name} sent an unreadable answer")
    if not isinstance(j, dict): raise ProviderError(f"{name} sent an unreadable answer")
    return j

def phone10(v: str | None) -> str | None:
    """An Indian mobile number as the gateways want it: ten digits. Another country's number keeps its plus sign."""
    d = "".join(c for c in (v or "") if c.isdigit())
    if len(d) == 10 and d[0] in "6789": return d
    if len(d) == 12 and d.startswith("91") and d[2] in "6789": return d[2:]
    return f"+{d}" if (v or "").strip().startswith("+") and len(d) >= 8 else None

def made(name: str, ref, url) -> dict:
    if not ref or not url: raise ProviderError(f"{name} answered without a payment link")
    return {"ref": ref, "url": url}

def paise(v) -> int:
    from decimal import Decimal, InvalidOperation
    try: return int((Decimal(str(v if v is not None else 0)) * 100).to_integral_value())
    except (InvalidOperation, ValueError, OverflowError): raise ProviderError("The gateway sent an unreadable amount")

def hmac_hex(secret: str, body: bytes) -> str: return hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
def hmac_b64(secret: str, body: bytes) -> str: return base64.b64encode(hmac.new(secret.encode(), body, hashlib.sha256).digest()).decode()
def same(a: str | None, b: str | None) -> bool:
    return bool(a) and bool(b) and hmac.compare_digest(a.encode(), b.encode())

def err_text(r: httpx.Response) -> str:
    try:
        j = r.json(); e = j.get("error") if isinstance(j, dict) else None
        msg = (e.get("description") if isinstance(e, dict) else None) or (j.get("message") if isinstance(j, dict) else None)
    except Exception: msg = None
    return f"HTTP {r.status_code}" + (f": {str(msg)[:160]}" if msg else "")
