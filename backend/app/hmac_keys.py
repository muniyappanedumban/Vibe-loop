"""One root for the server's own MACs (vibeloop1, 4 Dec): HMAC_ROOT_KEY (prod-required, its own), a sub-key per purpose by HKDF-SHA256 with a
fixed label. JWT_SECRET then signs sign-ins only, so rotating it after a leak breaks nothing else, and a leak of it forges nothing else.

  subkey("ads.token")        sealed ad delivery tokens (ads_auction)
  subkey("botcheck")         sign-up proof-of-work challenges
  subkey("sandbox")          the payment sandbox's pay links (dev/staging)
  subkey("serial.anon")      a Loop's anonymous reaction labels (labels change once at the switch; nothing stored depends on them)
  subkey("stepup")           step-up tokens
  subkey("game.result")      the server's signature on a game result
  subkey("ads.clickbox:<advertiser id>")  the sealed click id an advertiser gets (AES-GCM key)
  subkey("ads.click")        the older readable click id's MAC
  subkey("onetap.<app>")     the name a OneTap partner knows a person by
  subkey("webviews")         one visitor of a public page counts once a day (web_views)
  subkey("bot.token")       a group bot's token is kept only as this HMAC (group_bots)
  subkey("search.who")      the daily pseudonym in search logs (search_ux; groups change once at the switch)
  subkey("promo.visitor")   one visitor of a promo link counts once a day (promo_links)
  subkey("ads.convdedupe")   the key that makes an app conversion count once
  subkey("search.day")       the day's pseudonym of a searcher (search_ux; quality numbers count people, never name them)
  subkey("promo.visitor")    the day's pseudonym of a promo link's visitor (promo_links; the address is never stored)
  subkey("play.account")     the code Google Play is told instead of a person's ID (play_billing)
  subkey("two-step-pin")     the two-step PIN is hashed over this MAC, checked with verify_rotating

Rotating HMAC_ROOT_KEY (R162): set the new one as HMAC_ROOT_KEY and the old one as HMAC_ROOT_KEY_PREVIOUS. What is checked by recomputing a stored
keyed value (the two-step PIN) asks macs(): the current root first, then the previous. A match on the previous one is stored again with the current
(the caller does it at the next correct use). Remove HMAC_ROOT_KEY_PREVIOUS once nothing needs it; anything not used by then must be set again.
The safety PIN (duress.py) doesn't depend on this root: each PIN has its own key, stored encrypted under MASTER_KEY, which rotates on its own.

Rollover: what was signed with the OLD derivation (from JWT_SECRET) is still accepted while HMAC_LEGACY_UNTIL (unix seconds, env) is in the
future, so live step-up tokens, ad tokens, click ids and game results don't break at the switch. Set it at deploy to deploy time + the longest
window (click window, 7 days); unset = never accepted. Nothing new is ever signed with the old derivation."""
import hashlib, hmac, os, time
from functools import lru_cache

SALT = b"vibeloop-hmac-v1"


@lru_cache(maxsize=256)
def _derive(root: bytes, label: str) -> bytes:
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.kdf.hkdf import HKDF
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=SALT, info=label.encode()).derive(root)


def subkey(label: str) -> bytes:
    from . import config as c
    return _derive(c.HMAC_ROOT_KEY.encode(), label)


def legacy_ok() -> bool:
    """Is the old (JWT_SECRET) derivation still accepted for checking? Only inside the rollover window."""
    try: return time.time() < float(os.environ.get("HMAC_LEGACY_UNTIL") or 0)
    except ValueError: return False


def legacy_secret() -> bytes:
    from . import config as c
    return c.JWT_SECRET.encode()


def mac(label: str, msg: bytes, n: int | None = None, hexed: bool = True):
    d = hmac.new(subkey(label), msg, hashlib.sha256)
    out = d.hexdigest() if hexed else d.digest()
    return out[:n] if n else out


def macs(label: str, msg: bytes) -> list[str]:
    """The hex MAC under the current root, then under HMAC_ROOT_KEY_PREVIOUS if one is set (R162). Index 0 is what new values are stored with."""
    from . import config as c
    out = [mac(label, msg)]
    prev = (getattr(c, "HMAC_ROOT_KEY_PREVIOUS", "") or "").encode()
    if prev and prev != c.HMAC_ROOT_KEY.encode(): out.append(hmac.new(_derive(prev, label), msg, hashlib.sha256).hexdigest())
    return out


def verify_rotating(label: str, msg: bytes, check) -> tuple[bool, bool]:
    """check(mac_hex) -> bool against what is stored. Returns (matched, upgrade): upgrade = it matched only under the previous root,
    so the caller should store it again with macs(label, msg)[0]. Every candidate is checked, so the time doesn't tell which one matched."""
    hits = [bool(check(m)) for m in macs(label, msg)]
    return any(hits), any(hits) and not hits[0]
