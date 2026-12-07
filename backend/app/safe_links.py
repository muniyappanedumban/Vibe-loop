"""One rule for links staff put into banners, announcements and promotions (R114 port of a147350b7).
In the app: vibeloop://open/<Screen>, never a screen of NEVER (a tap on a banner must not start a call, sign somebody out of their account, delete it or move money).
Outside: https to a plain domain name, not on the staff blocklist (link_safety.py, the list chat links use). The app itself keeps menus.allowedDomains."""
import ipaddress, re
from urllib.parse import urlsplit
from sqlalchemy.orm import Session

IN_APP = re.compile(r"^vibeloop://open/([A-Za-z][A-Za-z0-9]{0,40})(\?[\w\-.%=&]*)?$")
# With OPEN, every name of SENSITIVE in mobile/src/lib/quietRules.ts (tests/test_safe_links.py compares them), so a new one has to be decided here.
NEVER = frozenset({"Call", "GroupCall", "CallLinkOpen", "LiveCamera", "DualCamera", "SnapView", "SignIn", "Onboarding", "AccountRecovery", "GuardianConsent",
                   "TwoFactor", "Devices", "DeviceCode", "DeviceApprovals", "DeleteAccount", "DeactivateAccount", "ChangeEmail", "ChangePassword", "ChangeHandle", "AddPhone", "AppPin", "Passkeys", "PhoneAccounts",
                   "ChatSecurity", "HushSecurity", "HushVault", "ChatBackup", "SettingsBackup", "Payments", "PaymentResult", "Payout", "PayoutDetails"})
OPEN = frozenset({"SecurityCenter", "AccountStanding", "Consents", "LiveRoom", "WatchParty", "Stash", "ProductView", "BackstagePass", "Props", "BusinessBilling", "BoostCreate", "RefundRequests"})

def problem(link: str | None, blocked: list[str] = ()) -> str | None:
    """None: allowed. Otherwise why not."""
    if not link: return None
    if m := IN_APP.match(link): return f"A link may not open {m[1]}: calls, sign-in, security, deletion and payouts are opened by the person" if m[1] in NEVER else None
    try: u = urlsplit(link); host, port = (u.hostname or "").lower().rstrip("."), u.port
    except ValueError: return "That address isn't valid"
    if u.scheme != "https": return "Use vibeloop://open/<Screen> or an https address"
    if "@" in u.netloc or "\\" in link or re.search(r"\s", link): return "Use a plain address, without a user name, spaces or backslashes"
    if port not in (None, 443): return "Use the normal https port"
    try: ipaddress.ip_address(host); return "Use a domain name, not an IP address"
    except ValueError: pass
    if re.fullmatch(r"\d+|0x[0-9a-f]*", host.rsplit(".", 1)[-1]): return "Use a domain name, not an IP address"      # 127.1 and 0x7f.0.0.1 are addresses to a browser
    if "." not in host: return "Use a full domain name"
    if any(p.startswith("xn--") for p in host.split(".")) or not host.isascii(): return "This domain can look like another one"
    if any(host == d or host.endswith("." + d) for d in blocked): return f"{host} is on the staff link blocklist"
    return None

def need(db: Session, *links: str | None) -> None:
    from fastapi import HTTPException
    from .link_safety import blocklist
    bad = [d.lower() for d in blocklist(db)["blockedDomains"]]
    for l in links:
        if p := problem(l, bad): raise HTTPException(400, p)
