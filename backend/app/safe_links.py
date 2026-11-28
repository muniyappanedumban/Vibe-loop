"""§06 one link rule for every server-provided action (config banner, announcements, promotions). Mirrors mobile
lib/guard.ts openLink(): in-app links are vibeloop://open/<Route>[?a=b] (never to NEVER_ROUTES); external links are
https only, no IP literals, no user:pass@, no non-default ports, and — when admins set access.externalLinkDomains —
only those domains (and their subdomains)."""
import ipaddress, re
from urllib.parse import urlsplit

IN_APP = re.compile(r"^vibeloop://open/([A-Za-z][A-Za-z0-9]{1,40})(\?[\w\-.%=&]*)?$")
QR = re.compile(r"^vibeloop://qr/[A-Za-z0-9_-]{10,64}$")
# Screens a server link may never jump into: calls, credentials, account deletion, money-out. Users reach them themselves.
NEVER_ROUTES = frozenset({"Call", "GroupCall", "SignIn", "AccountRecovery", "TwoFactor", "Devices", "DeleteAccount", "Payout", "PayoutDetails", "GuardianConsent"})

def domains_from(value) -> list[str]:
    if isinstance(value, list): items = value
    else: items = str(value or "").split(",")
    return [d.strip().lower().lstrip(".") for d in items if d and d.strip()]

def check(link: str | None, domains: list[str] | None = None, blocked: list[str] | None = None) -> str | None:
    """None if allowed, else a human message."""
    if link is None or link == "": return None
    if not isinstance(link, str) or len(link) > 300: return "Link must be text up to 300 characters"
    if QR.match(link): return None
    if (m := IN_APP.match(link)):
        return f"In-app links may not open {m.group(1)} (calls, sign-in, security, deletion and payouts are off limits)" if m.group(1) in NEVER_ROUTES else None
    if not link.startswith("https://"): return "Links must be vibeloop://open/<Screen> or an https:// address"
    try: u = urlsplit(link); host = (u.hostname or "").lower(); port = u.port
    except ValueError: return "That address is not a valid URL"
    if not host or "." not in host or u.username or u.password or "@" in u.netloc: return "External link needs a plain domain (no user@ or password)"
    if port not in (None, 443): return "External links use the standard https port only"
    try: ipaddress.ip_address(host.strip("[]")); return "External links must use a domain name, not an IP address"
    except ValueError: pass
    if any(l.startswith("xn--") for l in host.split(".")): return "External links may not use punycode (xn--) lookalike domains"
    if blocked and any(host == d or host.endswith("." + d) for d in blocked): return f"{host} is on the staff link blocklist"
    if domains and not any(host == d or host.endswith("." + d) for d in domains):
        return f"{host} is not on the allowed external domains ({', '.join(domains)})"
    return None

def domains(db) -> list[str]:
    """Admin allowlist (access.externalLinkDomains in the base config layer). Empty = any safe https domain."""
    from . import config_resolver as R
    return domains_from(((R.layers(db).get("base") or {}).get("access") or {}).get("externalLinkDomains"))

def blocked(db) -> list[str]:
    """Staff blocklist shared with chat link warnings (kv safety/links, owned by link_safety.py / vlq #271) — one domain list."""
    from . import models as M
    r = db.get(M.KV, ("safety", "links"))
    return [d.lower() for d in ((r.value if r else None) or {}).get("blockedDomains") or []]
