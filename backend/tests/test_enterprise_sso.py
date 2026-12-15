"""Company sign-in (features.entSso): staff approve the setup, a person connects their own account, and only then the company's answer signs in that person while they are there."""
import json, time
from urllib.parse import parse_qs, urlsplit
import jwt, pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from app import enterprise_sso as E, models as M
from app.db import SessionLocal
from tests.conftest import login
from tests.test_enterprise import KEYS, member, on, open_company  # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")
ISS, WHY = "https://login.nila.example", {"reason": "checked the domain by phone"}
SET = {"issuer": ISS, "clientId": "lv", "clientSecret": "s3cret", "domains": ["Nila.example"]}


class Idp:
    """The company's own server, as the LoopVib server sees it. No network is used."""
    def __init__(self): self.key, self.other = (rsa.generate_private_key(public_exponent=65537, key_size=2048) for _ in range(2)); self.over, self.sign, self.who, self.asked, self.seen = {}, self.key, ("sub-1", "kabir@nila.example"), [], None
    def ask(self, method, url, form=None, auth=None):
        self.asked.append((method, url, form, auth))
        if url.endswith("openid-configuration"): return {"issuer": ISS, "authorization_endpoint": ISS + "/a", "token_endpoint": ISS + "/t", "jwks_uri": ISS + "/k"}
        if url.endswith("/k"): return {"keys": [{**json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(self.key.public_key())), "kid": "k1", "use": "sig"}]}
        now = int(time.time()); c = {"iss": ISS, "aud": "lv", "sub": self.who[0], "email": self.who[1], "iat": now, "exp": now + 300, "nonce": self.seen["nonce"], **self.over}
        return {"id_token": jwt.encode(c, self.sign, "RS256", headers={"kid": "k1"})}
    def visit(self, r):
        assert r.status_code == 200, r.text
        q = {k: v[0] for k, v in parse_qs(urlsplit(r.json()["url"]).query).items()}; self.seen = q
        assert q["state"] == r.json()["state"] and q["code_challenge_method"] == "S256" and q["redirect_uri"] == "http://127.0.0.1:5194/ads/index.html" and "secret" not in r.text
        return {"code": "c1", "state": q["state"]}


@pytest.fixture
def idp(on, client, admin, monkeypatch):      # noqa: F811
    from app.config_resolver import BASE
    from app import biz_webhooks
    monkeypatch.setitem(BASE["features"], "entSso", True); i = Idp(); monkeypatch.setattr(E, "_ask", i.ask); monkeypatch.setattr(biz_webhooks, "_url_problem", lambda u: None if u.startswith("https://") else "Use a plain https address")
    return i

def ready(c, admin, riya):
    cid = open_company(c, admin, riya); assert c.put("/admin/ent/sso/site", headers=admin, json={"returnUrl": "http://127.0.0.1:5194/ads/index.html", **WHY}).status_code == 200
    r = c.put("/ent/sso", headers=riya, json=SET); assert r.status_code == 200 and r.json()["status"] == "waiting" and r.json()["hasSecret"] is True and "s3cret" not in r.text, r.text
    return cid

def approve(c, admin, cid):
    at = next(x["at"] for x in c.get("/admin/ent/sso", headers=admin).json()["items"] if x["companyId"] == cid)
    assert c.post(f"/admin/ent/sso/{cid}/approve", headers=admin, json={**WHY, "at": at}).status_code == 200
def start(c, email="anybody@nila.example"): return c.post("/auth/company/start", json={"email": email})
def finish(c, b, h=None): return c.post("/auth/company/finish", json=b, headers=h or {})


def test_off_means_gone(on, client, admin, riya):      # noqa: F811
    open_company(client, admin, riya); assert client.get("/auth/company/config").json() == {"enabled": False}
    for m, p, h in (("post", "/auth/company/start", {}), ("post", "/auth/company/finish", {}), ("put", "/ent/sso", riya), ("post", "/ent/sso/link", riya)):
        assert getattr(client, m)(p, headers=h, json={"email": "a@nila.example", "code": "c", "state": "s" * 30, **SET}).status_code == 404, p
    assert client.get("/ent/sso", headers=riya).status_code == 404 and client.get("/admin/ent/sso", headers=admin).status_code == 404


def test_the_whole_way(idp, client, admin, riya):
    cid = ready(client, admin, riya); kabir, uid = member(client, riya, "u2@demo.vibeloop.app", "read_only")
    assert start(client).status_code == 404 and client.post("/ent/sso/link", headers=kabir).status_code == 404      # nothing before staff approved it
    approve(client, admin, cid); b = idp.visit(start(client)); r = finish(client, b)
    assert r.status_code == 403 and "Connect your account first" in r.json()["detail"]                               # the company naming an email is not enough
    assert finish(client, b).status_code == 401                                                                      # a state works once
    b = idp.visit(client.post("/ent/sso/link", headers=kabir)); assert finish(client, b, riya).status_code == 401     # only the person who started it
    b = idp.visit(client.post("/ent/sso/link", headers=kabir)); assert finish(client, b, kabir).json() == {"linked": True}
    assert client.get("/ent/sso", headers=kabir).json() == {"status": "on", "connected": True, "canManage": False, "returnUrl": "http://127.0.0.1:5194/ads/index.html"}
    b = idp.visit(client.post("/ent/sso/link", headers=riya)); assert finish(client, b, riya).status_code == 409      # one company sign-in, one account
    r = finish(client, idp.visit(start(client, "KABIR@nila.example "))); assert r.status_code == 200, r.text
    assert client.get("/me", headers={"Authorization": f"Bearer {r.json()['token']}"}).json()["id"] == uid
    t = next(x for x in idp.asked if x[1] == ISS + "/t"); assert t[3] == ("lv", "s3cret") and t[2]["code_verifier"] and "client_secret" not in t[2]
    assert start(client, "a@else.example").status_code == 404
    with SessionLocal() as db: db.get(M.User, uid).totp_secret = "JBSWY3DPEHPK3PXP"; db.commit()
    r = finish(client, idp.visit(start(client))).json(); assert r.get("token") is None and r["mfaRequired"] is True      # their own second step is still asked
    with SessionLocal() as db: db.get(M.User, uid).totp_secret = None; db.commit()
    out = client.delete(f"/org/members/{uid}", headers=riya); assert out.status_code == 200
    assert finish(client, idp.visit(start(client))).status_code == 403                                                # left the company
    off = client.delete("/ent/sso/link", headers=kabir); assert off.json() == {"connected": False}                               # and can still disconnect


def test_a_wrong_answer_never_signs_in(idp, client, admin, riya):
    cid = ready(client, admin, riya); approve(client, admin, cid); assert finish(client, idp.visit(client.post("/ent/sso/link", headers=riya)), riya).json() == {"linked": True}
    now = int(time.time())
    for over, code in (({"nonce": "x"}, 401), ({"nonce": "é"}, 401), ({"aud": "other"}, 401), ({"iss": "https://evil.example"}, 401), ({"exp": now - 3600, "iat": now - 7200}, 401), ({"aud": ["lv", "x"]}, 401), ({"sub": ""}, 401),
                       ({"email": "kabir@gmail.com"}, 403), ({"email": None}, 403), ({"email_verified": False}, 403)):
        idp.over = over; r = finish(client, idp.visit(start(client))); assert r.status_code == code and "token" not in r.json(), (over, r.text)
    idp.over = {}; idp.sign = idp.other; assert finish(client, idp.visit(start(client))).status_code == 401; idp.sign = idp.key
    b = idp.visit(start(client))
    with SessionLocal() as db:
        r = db.query(M.KV).filter(M.KV.ns == E.STATE).one(); r.value = {**r.value, "at": M.now_ms() - 11 * 60_000}; db.commit()
    assert finish(client, b).status_code == 401                                                                       # ten minutes
    assert finish(client, idp.visit(start(client))).status_code == 200
    assert client.post(f"/admin/ent/sso/{cid}/stop", headers=admin, json=WHY).status_code == 200 and start(client).status_code == 404


def test_the_setup_is_checked_and_a_change_waits_again(idp, client, admin, riya):
    cid = ready(client, admin, riya); viewer_h, _ = member(client, riya, "u2@demo.vibeloop.app", "read_only")
    assert client.put("/ent/sso", headers=viewer_h, json=SET).status_code == 403 and "issuer" not in client.get("/ent/sso", headers=viewer_h).json()
    for bad in ({"domains": ["gmail.com"]}, {"domains": ["nila"]}, {"issuer": "http://login.nila.example"}, {"issuer": ISS + "/?a=1"}): assert client.put("/ent/sso", headers=riya, json={**SET, **bad}).status_code == 400, bad
    approve(client, admin, cid); finish(client, idp.visit(client.post("/ent/sso/link", headers=riya)), riya)
    r = client.put("/ent/sso", headers=riya, json={**SET, "clientSecret": "", "domains": ["nila.example", "nila2.example"]}).json(); assert r["status"] == "waiting" and r["hasSecret"] is True and r["connected"] is True
    assert start(client).status_code == 404                                                                           # waits for staff again
    seen = client.get("/admin/ent/sso", headers=admin).json()["items"][0]["at"]; client.put("/ent/sso", headers=riya, json={**SET, "domains": ["other.example"]})
    assert client.post(f"/admin/ent/sso/{cid}/approve", headers=admin, json={**WHY, "at": seen}).status_code == 409      # staff approve what they read, nothing newer
    r = client.put("/ent/sso", headers=riya, json={**SET, "clientId": "lv2", "clientSecret": ""}).json(); assert r["hasSecret"] is False and r["connected"] is False      # a kept secret is not reused for another client
    rows = client.get("/admin/ent/sso", headers=admin); assert rows.json()["items"][0]["name"] and "secret" not in rows.text.lower()
    assert client.post(f"/admin/ent/sso/{cid}/approve", headers=riya, json={**WHY, "at": rows.json()["items"][0]["at"]}).status_code == 403
    off = client.delete("/ent/sso", headers=riya); assert off.json()["status"] == "none" and client.get("/ent/sso", headers=riya).json()["connected"] is False


def test_it_opens_the_companys_pages_and_nothing_of_the_persons_own(idp, client, admin, riya):
    cid = ready(client, admin, riya); approve(client, admin, cid); kabir, uid = member(client, riya, "u2@demo.vibeloop.app", "read_only")
    link = lambda: finish(client, idp.visit(client.post("/ent/sso/link", headers=kabir)), kabir)      # noqa: E731
    enter = lambda: finish(client, idp.visit(start(client)))      # noqa: E731
    assert link().json() == {"linked": True} and "Company sign-in connected" in client.get("/notices", headers=kabir).text
    s = enter().json(); co = {"Authorization": f"Bearer {s['token']}"}; new = client.post("/auth/refresh", json={"refreshToken": s["refreshToken"]}).json(); later = {"Authorization": f"Bearer {new['token']}"}
    for h in (co, later):                                                                                             # a renewed sign-in is no wider
        assert client.get("/me", headers=h).status_code == 200 and client.get("/ent/me", headers=h).status_code == 200
        for m, p in (("get", "/conv"), ("get", "/notices"), ("get", "/feed"), ("get", "/me/sessions"), ("post", "/me/export"), ("put", "/me"), ("post", "/posts"), ("get", "/me/settings"), ("post", "/ent/sso/link"), ("post", "/auth/password"), ("post", "/lead-forms/x/responses/y/chat"), ("get", "/lead-forms"), ("get", "/lead-forms/join-targets"), ("post", "/business/leads/x/chat"), ("get", "/org/invites"), ("post", "/org/invites/x/accept"), ("post", "/auth/logout-all"), ("put", "/ent/sso"), ("post", "/business/account"), ("get", "/business/glow-settings")):
            r = client.request(m, p, headers=h, json={} if m != "get" else None); assert r.status_code in (403, 404, 405) and "detail" in r.json(), (p, r.status_code)
            assert not E.opens(m.upper(), p)
        assert client.get("/conv", headers=h).status_code == 403
    assert "email" not in client.get("/me", headers=co).json() and "@" not in json.dumps({k: v for k, v in s["user"].items() if k != "handle"}) and client.get("/me", headers=kabir).json()["email"]
    assert client.get("/me", headers=kabir).status_code == 200                                                        # their own sign-in was not touched
    from app.realtime import _auth
    assert _auth(s["token"])[0] is None and _auth(kabir["Authorization"][7:])[0] == uid                               # no live messages either
    off = client.delete("/ent/sso/link", headers=kabir); assert off.status_code == 200 and client.get("/me", headers=co).status_code == 403 and link().status_code == 200
    assert client.get("/me", headers=co).status_code == 403                                                           # an older sign-in does not come back with a new connection
    s = {"Authorization": f"Bearer {enter().json()['token']}"}; assert client.post("/auth/logout-all", headers=kabir).status_code == 200
    assert client.get("/me", headers=s).status_code == 401 and enter().status_code == 403                             # signed out everywhere: connect again


def test_connecting_asks_who_you_are(idp, client, admin, riya, monkeypatch):
    from app import stepup
    cid = ready(client, admin, riya); approve(client, admin, cid); monkeypatch.setattr(stepup, "fresh", lambda a, *k: False)
    assert client.post("/ent/sso/link", headers=riya).json()["detail"]["code"] == "step_up_required"                  # an open or stolen sign-in is not enough


def test_staff_and_private_addresses_stay_out(idp, client, admin, riya, monkeypatch):
    from app import biz_webhooks
    monkeypatch.undo(); assert biz_webhooks._url_problem("https://127.0.0.1/x") and biz_webhooks._url_problem("https://10.0.0.1/x")
    with pytest.raises(Exception): E._ask("GET", "https://127.0.0.1/.well-known/openid-configuration")


def test_every_open_address_is_a_real_one_and_no_new_one_opens_itself(client):
    import re
    from app.main import app
    real = {(m.upper(), re.sub(r"\{[^}]+\}", "*", q)) for q, ms in app.openapi()["paths"].items() for m in ms}
    assert {o for o in E.OPEN if o not in real} == set()
    assert not E.opens("GET", "/business/something-new") and not E.opens("GET", "/org/something-new") and not E.opens("GET", "")
