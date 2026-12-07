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
  subkey("search.who")      the daily pseudonym in search logs (search_ux; groups change once at the switch)
  subkey("promo.visitor")   one visitor of a promo link counts once a day (promo_links)
  subkey("ads.convdedupe")   the key that makes an app conversion count once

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
