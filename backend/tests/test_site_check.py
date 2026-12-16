"""Growth 10: the website check works only with proof, stays on that website, and says only what it saw (siteCheck, OFF)."""
import pytest
from fastapi import HTTPException
from app import link_preview as LP, models as M, site_check as SC
from app.config_resolver import BASE
from app.db import SessionLocal
pytestmark = pytest.mark.usefixtures("dated")
def ok(r, code=200): assert r.status_code == code, r.text[:300]; return r.json()
PAGE = '<html lang="en"><head>{t}<title>Meena Sweets in Salem</title><meta name="viewport" content="width = device-width"></head><body><h1>Sweets</h1><img src="http://x.in/a.jpg"><a href="/menu">Menu</a><a href="/old">Old</a><a href="https://other.in/x">x</a><script>fbq("init")</script></body></html>'


@pytest.fixture()
def web(client, riya, monkeypatch):
    with SessionLocal() as db:
        if r := db.get(M.KV, (SC.NS, "usr_riya")): db.delete(r); db.commit()
    monkeypatch.setitem(BASE["features"], "siteCheck", True); w = {"/": PAGE.format(t=""), "/menu": "ok"}; asked = []
    from app import routes_advertisers as RA
    monkeypatch.setattr(RA, "my_adv", lambda db, u: None); monkeypatch.setattr(LP, "checked", lambda db, url: url)
    def fetch(db, url, *, check, types, raw):
        from urllib.parse import urlparse
        assert raw; check(db, url); asked.append(url); p = urlparse(url).path or "/"
        if w.get(p, "").startswith("to:"): check(db, w[p][3:])
        if p not in w: raise LP.Gone(422, "gone")
        return {"body": w[p].encode(), "type": "text/html", "url": url, "full": True}
    monkeypatch.setattr(LP, "fetch", fetch); w["asked"] = asked; return w


def test_only_with_proof_and_only_a_few_times(client, riya, web, monkeypatch):
    s = ok(client.post("/business/sites", json={"url": "WWW.Meena.in/shop"}, headers=riya))["items"][0]; assert s["host"] == "meena.in" and not s["proved"]; u = "/business/sites/meena.in"
    ok(client.post(u + "/check", headers=riya), 409); assert web["asked"] == []      # nothing is opened without proof
    ok(client.post(u + "/prove", headers=riya), 409); web["/loopvib-check.txt"] = s["token"] + "\n"; assert ok(client.post(u + "/prove", headers=riya))["items"][0]["proved"]
    r = ok(client.post(u + "/check", headers=riya)); by = {x["key"]: x for x in r["items"][0]["report"]}; assert r["left"] == 2
    assert by["links"]["state"] == "fix" and "/old" in by["links"]["say"] and "1 work" in by["links"]["say"] and not any("other.in" in x for x in web["asked"])
    assert by["phone"]["state"] == by["title"]["state"] == by["heading"]["state"] == "good" and by["words"]["state"] == by["alt"]["state"] == by["plain"]["state"] == "fix" and "Meta Pixel" in by["tags"]["say"]
    del web["/loopvib-check.txt"]; ok(client.post(u + "/check", headers=riya), 409); assert not ok(client.get("/business/sites", headers=riya))["items"][0]["proved"]      # the proof went away
    web["/"] = PAGE.format(t=s["tag"]); ok(client.post(u + "/prove", headers=riya)); ok(client.post(u + "/check", headers=riya)); ok(client.post(u + "/check", headers=riya), 429)
    web["/"] = "to:https://inside.example/"; ok(client.post(u + "/prove", headers=riya), 422)
    left = ok(client.delete(u, headers=riya)); assert left["items"] == []


def test_off_is_gone(client, riya):
    ok(client.get("/business/sites", headers=riya), 404); ok(client.post("/business/sites", json={"url": "a.in"}, headers=riya), 404)
