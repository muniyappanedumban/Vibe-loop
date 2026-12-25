"""Google Play subscriptions, asked from our server only (developers.google.com/android-publisher, read 26 Dec 2026).
A purchase token from a phone proves nothing by itself: read() is what Google says about it. No key, token or answer is ever logged."""
import datetime as dt, hashlib, json, threading, time
from urllib.parse import quote
import jwt
from ..resilience import http as httpx
from .common import TIMEOUT, ProviderError, ProviderRefused, body_of, call_create, err_text

SCOPE, TOKEN_URL = "https://www.googleapis.com/auth/androidpublisher", "https://oauth2.googleapis.com/token"
BASE = "https://androidpublisher.googleapis.com/androidpublisher/v3/applications"
USE = {"SUBSCRIPTION_STATE_ACTIVE": "active", "SUBSCRIPTION_STATE_IN_GRACE_PERIOD": "grace", "SUBSCRIPTION_STATE_CANCELED": "cancelled", "SUBSCRIPTION_STATE_ON_HOLD": "hold",
       "SUBSCRIPTION_STATE_PAUSED": "paused", "SUBSCRIPTION_STATE_EXPIRED": "expired", "SUBSCRIPTION_STATE_PENDING": "pending", "SUBSCRIPTION_STATE_PENDING_PURCHASE_CANCELED": "expired"}
_tok: dict = {}; _lock = threading.Lock()


def key_of(text: str) -> dict:
    """The service account's JSON file, as pasted by staff. ValueError in plain words when it isn't one. Where to ask for a sign-in is ours, never the file's."""
    try: j = json.loads(text)
    except ValueError: raise ValueError("This isn't the JSON file of a Google service account")
    if not isinstance(j, dict) or j.get("type") != "service_account" or not str(j.get("client_email") or "").endswith(".gserviceaccount.com") or "PRIVATE KEY" not in str(j.get("private_key") or ""):
        raise ValueError("This isn't the JSON file of a Google service account")
    out = {"email": j["client_email"], "key": j["private_key"], "kid": str(j.get("private_key_id") or "")}
    try: jwt.encode({"iss": out["email"]}, out["key"], "RS256")
    except Exception: raise ValueError("The private key in this file can't be read")      # noqa: BLE001  never the library's own words: they may quote the key
    return out

def token(k: dict) -> str:
    me = hashlib.sha256(k["key"].encode()).hexdigest()
    with _lock: t = _tok.get(me)
    if t and t[1] > time.time() + 60: return t[0]
    now = int(time.time()); a = jwt.encode({"iss": k["email"], "scope": SCOPE, "aud": TOKEN_URL, "iat": now, "exp": now + 3600}, k["key"], "RS256", headers={"kid": k["kid"]} if k["kid"] else None)
    j = call_create("Google", lambda: httpx.post(TOKEN_URL, data={"grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer", "assertion": a}, timeout=TIMEOUT), "sign-in")
    if not j.get("access_token"): raise ProviderRefused("Google gave no access")
    with _lock: _tok.clear(); _tok[me] = (j["access_token"], now + int(j.get("expires_in") or 300))
    return j["access_token"]

def _get(k: dict, path: str, params: dict | None = None) -> dict | None:
    """None: Google doesn't know it, or not any more."""
    h = {"Authorization": f"Bearer {token(k)}"}
    try: r = httpx.get(f"{BASE}/{path}", headers=h, params=params, timeout=TIMEOUT)
    except httpx.HTTPError as e: raise ProviderError(f"Google Play unreachable ({type(e).__name__})")
    if r.status_code in (400, 404, 410): return None      # 400: "Invalid Value", a made-up token
    if r.status_code in (401, 403): raise ProviderRefused("Google Play doesn't let this service account in. In Play Console, give it the rights for orders and subscriptions")
    if r.status_code != 200: raise ProviderError(f"Google Play gave no clear answer: {err_text(r)}")
    return body_of("Google Play", r)

def ms(t: str | None) -> int:
    if not t: return 0
    try: return int(dt.datetime.fromisoformat(t.replace("Z", "+00:00")).timestamp() * 1000)
    except ValueError: raise ProviderError("Google Play sent an unreadable time")

def paise(m: dict | None) -> int:
    """Google's Money (units and billionths) as whole paise."""
    m = m or {}
    try: return int(m.get("units") or 0) * 100 + round(int(m.get("nanos") or 0) / 10_000_000)
    except (TypeError, ValueError): raise ProviderError("Google Play sent an unreadable amount")

def read(k: dict, package: str, tok: str) -> dict | None:
    """What this purchase is now. state: active | grace | cancelled (paid until `until`) | hold | paused | pending | expired."""
    j = _get(k, f"{quote(package, safe='')}/purchases/subscriptionsv2/tokens/{quote(tok, safe='')}")
    if j is None: return None
    items = j.get("lineItems") or []; st = USE.get(str(j.get("subscriptionState") or ""))
    if st is None or len(items) != 1: raise ProviderError("Google Play sent a purchase we can't read")      # one plan in one purchase: we sell no add-ons there
    x = items[0]
    return {"state": st, "product": str(x.get("productId") or ""), "base": str((x.get("offerDetails") or {}).get("basePlanId") or ""), "until": ms(x.get("expiryTime")),
            "order": str(x.get("latestSuccessfulOrderId") or j.get("latestOrderId") or "")[:80], "auto": bool((x.get("autoRenewingPlan") or {}).get("autoRenewEnabled")), "test": "testPurchase" in j,
            "account": (j.get("externalAccountIdentifiers") or {}).get("obfuscatedExternalAccountId") or "", "linked": j.get("linkedPurchaseToken") or "",
            "acked": j.get("acknowledgementState") == "ACKNOWLEDGEMENT_STATE_ACKNOWLEDGED"}

def acknowledge(k: dict, package: str, product: str, tok: str) -> None:
    """Google gives the money back after three days without this. Asked twice does no harm."""
    h = {"Authorization": f"Bearer {token(k)}"}; url = f"{BASE}/{quote(package, safe='')}/purchases/subscriptions/{quote(product, safe='')}/tokens/{quote(tok, safe='')}:acknowledge"
    try: r = httpx.post(url, headers=h, json={}, timeout=TIMEOUT)
    except httpx.HTTPError as e: raise ProviderError(f"Google Play unreachable ({type(e).__name__})")
    if r.status_code >= 300: raise ProviderError(f"Google Play didn't take our yes: {err_text(r)}")

def stop(k: dict, package: str, tok: str) -> None:
    """No more renewals, as if the person had stopped it: the paid time stays, and in Google Play they can turn it on again."""
    h = {"Authorization": f"Bearer {token(k)}"}; url = f"{BASE}/{quote(package, safe='')}/purchases/subscriptionsv2/tokens/{quote(tok, safe='')}:cancel"
    try: r = httpx.post(url, headers=h, json={"cancellationContext": {"cancellationType": "USER_REQUESTED_STOP_RENEWALS"}}, timeout=TIMEOUT)
    except httpx.HTTPError as e: raise ProviderError(f"Google Play unreachable ({type(e).__name__})")
    if r.status_code >= 300: raise ProviderError(f"Google Play didn't stop the renewal: {err_text(r)}")

def order(k: dict, package: str, oid: str) -> dict | None:
    """What the person paid for one period, tax included."""
    j = _get(k, f"{quote(package, safe='')}/orders/{quote(oid, safe='')}")
    if j is None: return None
    t = j.get("total") or {}
    return {"state": str(j.get("state") or ""), "amount": paise(t), "currency": str(t.get("currencyCode") or "")}

def voided(k: dict, package: str, since_ms: int) -> list[dict]:
    """Purchases whose money went back (refund or chargeback) since then: at most 30 days, as Google keeps them."""
    out, page = [], None
    for _ in range(20):
        j = _get(k, f"{quote(package, safe='')}/purchases/voidedpurchases", {"startTime": since_ms, "type": 1, "maxResults": 1000, **({"token": page} if page else {})}) or {}
        out += [{"order": str(v.get("orderId") or ""), "why": "chargeback" if v.get("voidedReason") == 7 else "refund"} for v in j.get("voidedPurchases") or []]
        page = (j.get("tokenPagination") or {}).get("nextPageToken")
        if not page: break
    return out
