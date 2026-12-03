"""HMAC_ROOT_KEY (vibeloop1, 4 Dec): every server MAC that used JWT_SECRET now uses its own HKDF sub-key; JWT_SECRET signs sign-ins only.
The old derivation is accepted only inside the rollover window (HMAC_LEGACY_UNTIL)."""
import base64, hashlib, hmac, time
from types import SimpleNamespace as N
import pytest
from app import config, hmac_keys as H


def test_prod_guard():
    from app.config import production_problems
    good = {"DATABASE_URL": "x", "JWT_SECRET": "j" * 40, "APPROVAL_SECRET": "a" * 40, "OTP_SECRET": "o" * 40, "MASTER_KEY": "m" * 44, "CORS_ORIGINS": "https://a.b",
            "DEMO_OTP": "0", "AI_HASH_KEY": "h" * 40, "MEDIA_LINK_KEY": "k" * 40, "PII_INDEX_KEY": "p" * 40, "HMAC_ROOT_KEY": "r" * 40}
    assert production_problems(good) == []
    assert any("HMAC_ROOT_KEY" in p for p in production_problems({**good, "HMAC_ROOT_KEY": ""}))
    assert any("HMAC_ROOT_KEY must be at least" in p for p in production_problems({**good, "HMAC_ROOT_KEY": "short"}))
    for same in ("JWT_SECRET", "APPROVAL_SECRET", "OTP_SECRET", "MASTER_KEY", "AI_HASH_KEY", "MEDIA_LINK_KEY"):
        assert any("HMAC_ROOT_KEY must differ" in p for p in production_problems({**good, "HMAC_ROOT_KEY": good[same]})), same
    assert production_problems({**good, "HMAC_LEGACY_UNTIL": str(int(time.time()) + 7 * 86400)}) == []
    assert production_problems({**good, "HMAC_LEGACY_UNTIL": str(int(time.time()) - 400 * 86400)}) == []      # a stale (past) value never stops a start (vibeloop1)
    for bad in ("17999999999", "x", "-5", str(int(time.time()) + 40 * 86400)):
        assert any("HMAC_LEGACY_UNTIL" in p for p in production_problems({**good, "HMAC_LEGACY_UNTIL": bad})), bad


def test_subkeys_are_separate_and_follow_the_root(monkeypatch):
    a, b = H.subkey("ads.token"), H.subkey("stepup")
    assert len(a) == 32 and a != b and H.subkey("ads.clickbox:x") != H.subkey("ads.clickbox:y")
    monkeypatch.setattr(config, "JWT_SECRET", "rotated" * 6); assert H.subkey("ads.token") == a          # a sign-in key rotation changes nothing here
    monkeypatch.setattr(config, "HMAC_ROOT_KEY", "other" * 8); assert H.subkey("ads.token") != a


def test_no_server_mac_uses_jwt_secret_any_more():
    import pathlib
    app = pathlib.Path(H.__file__).parent
    users = {p.relative_to(app).as_posix() for p in app.rglob("*.py") if "JWT_SECRET" in p.read_text()}
    assert users <= {"config.py", "security.py", "hmac_keys.py", "routes_keys.py", "media_scope.py", "media_rights.py", "routes_media.py"}, users
    for f in ("media_scope.py", "media_rights.py", "routes_media.py"): assert "JWT_SECRET.encode" not in (app / f).read_text()   # only in a comment


def _legacy(monkeypatch, on: bool): monkeypatch.setenv("HMAC_LEGACY_UNTIL", str(time.time() + 600) if on else "0")


def test_ad_token_and_rollover(monkeypatch):
    from app import ads_auction as A
    tok = A.seal("c1", "u1", "cpm", 100, 1); assert A.unseal(tok, "c1", "u1", 10**9, 1) is not None
    body = base64.urlsafe_b64decode(tok + "=" * (-len(tok) % 4))[:-16]
    old = base64.urlsafe_b64encode(body + hmac.new(config.JWT_SECRET.encode(), b"adtok:" + body, hashlib.sha256).digest()[:16]).decode().rstrip("=")
    _legacy(monkeypatch, False); assert A.unseal(old, "c1", "u1", 10**9, 1) is None
    _legacy(monkeypatch, True); assert A.unseal(old, "c1", "u1", 10**9, 1) is not None


def test_step_up_token_and_rollover(monkeypatch):
    from app import stepup as S
    u = N(id="u1", token_version=0)
    exp = int(time.time()) + 60; tok = S._token("u1", 0, "export", exp); assert S._token_ok(tok, u, "export")
    body = f"u1.0.export.{exp}"; old = body + "." + hmac.new(S._legacy_key(), body.encode(), hashlib.sha256).hexdigest()[:40]
    _legacy(monkeypatch, False); assert not S._token_ok(old, u, "export")
    _legacy(monkeypatch, True); assert S._token_ok(old, u, "export")


def test_game_result_and_rollover(monkeypatch):
    from app import game_rules as G
    res = {"winner": "u1", "scores": {"u1": 3}}
    assert G.verify_result("g1", 2, res, G.sign_result("g1", 2, res)) and not G.verify_result("g1", 3, res, G.sign_result("g1", 2, res))
    old = hmac.new(config.JWT_SECRET.encode(), G._canon("g1", 2, res), hashlib.sha256).hexdigest()
    _legacy(monkeypatch, False); assert not G.verify_result("g1", 2, res, old)
    _legacy(monkeypatch, True); assert G.verify_result("g1", 2, res, old)


def test_click_ids_new_and_old(monkeypatch):
    from app import routes_ad_measure as AM, models as M
    now = M.now_ms(); v2 = AM.click_id("u1", "c1", now, "adv1")
    assert AM.parse_click(v2, "adv1") == ("u1", "c1", now) and AM.parse_click(v2, "adv2") is None
    import secrets
    n = secrets.token_bytes(12); old2 = "v2." + base64.urlsafe_b64encode(n + AM._box("adv1", legacy=True).encrypt(n, f"u1|c1|{now}".encode(), b"vlclid")).decode().rstrip("=")
    mac = hmac.new(config.JWT_SECRET.encode(), f"vlclid:u1.c1.{now}".encode(), hashlib.sha256).hexdigest()[:20]; old1 = f"u1.c1.{now}.{mac}"
    _legacy(monkeypatch, False); assert AM.parse_click(old2, "adv1") is None and AM.parse_click(old1, "adv1") is None
    _legacy(monkeypatch, True); assert AM.parse_click(old2, "adv1") == ("u1", "c1", now) and AM.parse_click(old1, "adv1") == ("u1", "c1", now)
