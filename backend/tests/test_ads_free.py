"""Owner 26 Dec, ads text: free ads (adsFree), who may (adsByAccount), words (adsTagline, adsAccess), links (adsLinkKinds), buttons (adsMoreButtons), order (adsOrder), gifts (adsGift). All OFF."""
import re
import pytest
from sqlalchemy import func, select
from app import ads_free as F, ads_links as L, models as M, models_ads as A
from app.db import Base, SessionLocal
from tests.conftest import login
from tests.test_ad_creatives import upload
from tests.test_adworks import business, campaign, fake_provider, fund, on, post  # noqa: F401
from tests.test_shop_ads import change, sw, told  # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")
DAY = 86_400_000
KEYS = ("adsFree", "adsByAccount", "adsTagline", "adsAccess", "adsLinkKinds", "adsMoreButtons", "adsOrder", "adsGift", "adsHelpAsk")
WHY = {"reason": "for the test"}

def rules(c, admin, **kw):
    p = c.get("/admin/ads/free", headers=admin).json(); r = c.put("/admin/ads/free", headers=admin, json={**p["settings"], **kw, **WHY, "version": p["version"]}); assert r.status_code == 200, r.text; return r.json()

def closed(c, admin, monkeypatch):
    """As the live server is: no payments, the Ads Manager open."""
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setenv("NO_PAYMENTS", "1")

def make(c, h, pid=None, want=200, **kw):
    now = M.now_ms(); b = {"name": "Free tea", "postId": pid, "pricing": "free", "startAt": now - 1000, "endAt": now + 3 * DAY, **({"type": "profile_promotion"} if pid is None else {}), **kw}
    r = c.post("/business/campaigns", json=b, headers=h); assert r.status_code == want, r.text; return r.json()

def handle(c, h): me = c.get("/me", headers=h).json(); return (me.get("user") or me)["handle"]
def do(c, h, cid, what): return c.post(f"/business/campaigns/{cid}/{what}", headers=h)
def yes(c, admin, cid): r = c.post(f"/admin/campaigns/{cid}/review", json={"action": "approve"}, headers=admin); assert r.status_code == 200, r.text; return r.json()
def slot(c, h, place="feed"): return c.get(f"/ads/slot?place={place}", headers=h)
def seen(c, h, place="feed"): r = slot(c, h, place); return ((r.json() or {}).get("ad") or {}).get("campaignId") if r.status_code == 200 else r.status_code
def money():
    """How many rows every table that has to do with money holds."""
    names = [t for t in Base.metadata.sorted_tables if re.search(r"wallet|order|ledger|journal|invoice|payment|payout|billing|earning|income|debit|refund|coupon|point", t.name)]; assert len(names) > 8
    with SessionLocal() as db: return {t.name: db.scalar(select(func.count()).select_from(t)) for t in names}

def pages(c, admin, h):
    """What every money page of the staff says, and the wallet of the business: the same words before and after (without the time it was asked)."""
    clean = lambda x: {k: clean(v) for k, v in x.items() if k not in ("at", "now", "asOf", "checkedAt", "generatedAt")} if isinstance(x, dict) else [clean(v) for v in x] if isinstance(x, list) else x      # noqa: E731
    out = {}
    for p in ("/admin/money/income", "/admin/finance/income", "/admin/finance/overview", "/admin/finance/sales", "/admin/finance/invoices", "/admin/finance/position", "/admin/finance/margin", "/admin/gst/report", "/admin/books/liability",
              "/admin/money/collected", "/admin/money/expected", "/admin/income/month", "/admin/money-books"):
        r = c.get(p, headers=admin); out[p] = clean(r.json()) if r.status_code == 200 else r.status_code
    assert sum(isinstance(v, dict) for v in out.values()) >= 6, {k: v for k, v in out.items() if not isinstance(v, dict)}
    me = c.get("/business/account", headers=h).json(); return {**out, "wallet": me["wallet"], "history": me["walletHistory"]}

def together(n, go):
    """The same moment, n times: the answers."""
    import threading
    out, wait = [], threading.Barrier(n)
    def one(i): wait.wait(20); out.append(go(i))
    ts = [threading.Thread(target=one, args=(i,)) for i in range(n)]; [t.start() for t in ts]; [t.join(60) for t in ts]; assert len(out) == n; return out


def test_everything_is_off_and_the_lists_know_the_switches(client, admin, riya):
    from app.config_resolver import BASE
    from app.feature_registry import META
    import json, pathlib
    lines = json.loads((pathlib.Path(F.__file__).parent / "data/switch_lines.json").read_text()); inv = json.loads((pathlib.Path(F.__file__).parent / "data/feature_inventory.json").read_text())
    for k in KEYS: assert BASE["features"][k] is False and k in META and k in lines and k in inv, k
    on(client, admin); business(client, admin, riya); a = client.get("/ads/allowed", headers=riya).json()
    assert a["account"] == "business" and a["free"]["ok"] is False and a["free"]["open"] is False and a["links"] == ["website"] and a["tagline"] is False and a["gifts"] == []
    assert "aren't open for you yet" in make(client, riya, want=403)["detail"]
    assert client.post("/admin/ads/gift", headers=admin, json={"to": "@riya", "days": 3, "viewsADay": 10, "reason": "a reason long enough"}).status_code == 404


def test_a_free_ad_lives_its_whole_life_without_touching_money(client, admin, riya, sw, monkeypatch):
    on(client, admin); business(client, admin, riya); pid = post(client, riya); closed(client, admin, monkeypatch); sw("adsFree", "adsManager", "adsManagerApp")
    viewer = login(client, "u4@demo.vibeloop.app"); before = money()
    a = client.get("/ads/allowed", headers=riya).json(); assert a["free"]["ok"] is True and a["free"]["leftThisMonth"] == 1 and a["paid"]["ok"] is False and a["paid"]["draft"] is True, a
    c = make(client, riya, pid); assert c["pricing"] == "free" and c["budget"] == 0 and c["label"] == "Free ad"
    r = do(client, riya, c["id"], "submit"); assert r.status_code == 200, r.text; assert r.json()["status"] == "pending"      # no wallet, no price
    assert seen(client, viewer) is None
    x = yes(client, admin, c["id"]); assert x["status"] == "approved" and x["cpmRate"] == 0 and x["endAt"] - x["startAt"] == c["endAt"] - c["startAt"]
    ad = slot(client, viewer).json()["ad"]; assert ad["campaignId"] == c["id"] and ad["label"] == "Sponsored" and ad["billing"] == "free"
    for kind in ("impression", "click", "view", "complete"):
        e = client.post(f"/ads/campaigns/{c['id']}/event", headers=viewer, json={"type": kind, "token": ad["token"]}).json(); assert e["counted"] is True and e["cost"] == 0, e
    g = client.get(f"/business/campaigns/{c['id']}/report", headers=riya).json(); assert g["spent"] == 0 and g["impressions"] == 1 and g["clicks"] == 1
    assert do(client, riya, c["id"], "pause").json()["status"] == "paused" and seen(client, viewer) is None and do(client, riya, c["id"], "resume").json()["status"] == "approved"
    change(c["id"], start_at=M.now_ms() - 2 * DAY, end_at=M.now_ms() - 1); assert seen(client, viewer) is None
    with SessionLocal() as db: assert db.get(A.Campaign, c["id"]).status == "completed"      # it ends by itself
    assert do(client, riya, c["id"], "renew").status_code == 409; rules(client, admin, renewals=1)
    assert do(client, riya, c["id"], "renew").json()["status"] == "pending"; yes(client, admin, c["id"]); assert seen(client, viewer) == c["id"]
    assert client.put(f"/business/campaigns/{c['id']}/budget", headers=riya, json={"budget": 50000, "reason": "more please"}).status_code in (403, 404, 409)
    with SessionLocal() as db:
        from app import ad_outcomes as AO, routes_advertisers as R
        k = db.get(A.Campaign, c["id"]); assert R.wallet_add(db, k.advertiser_id, "spend", -500, idem="try", campaign_id=k.id) is None and AO.bill(db, k, "lead", "x") is None; db.rollback()
    assert money() == before


def test_a_paid_draft_turned_free_loses_its_bid(client, admin, riya, sw):
    on(client, admin); business(client, admin, riya); fund(client, riya, 200000); pid = post(client, riya); sw("adsFree"); c = campaign(client, riya, pid)
    assert client.put(f"/business/campaigns/{c['id']}/bid", headers=riya, json={"bidType": "cpc", "maxBid": 500}).status_code == 200
    now = M.now_ms(); b = {"name": "x", "postId": pid, "pricing": "free", "startAt": now, "endAt": now + DAY}
    assert client.put(f"/business/campaigns/{c['id']}", headers=riya, json=b).status_code == 200
    with SessionLocal() as db:
        from app.ads_auction import AdBid
        assert db.get(AdBid, c["id"]) is None
    assert client.put(f"/business/campaigns/{c['id']}/bid", headers=riya, json={"bidType": "cpc", "maxBid": 500}).status_code == 409
    assert client.put(f"/business/campaigns/{c['id']}", headers=riya, json={**b, "budget": 60000}).status_code == 400      # a budget on a free ad
    assert client.post("/business/campaigns", headers=riya, json={**b, "pricing": "cpm"}).status_code == 422      # a paid one without a budget


def test_the_limits(client, admin, riya, sw):
    on(client, admin); business(client, admin, riya); pid = post(client, riya); sw("adsFree"); rules(client, admin, days=2, places=["feed"], viewsADay=1, perMonth=2, running=1)
    now = M.now_ms(); assert "at most 2 days" in make(client, riya, pid, want=400)["detail"]; two = {"startAt": now, "endAt": now + 2 * DAY}
    assert "explore" in make(client, riya, pid, want=400, placements=["explore"], **two)["detail"]
    c, d = make(client, riya, pid, **two), make(client, riya, pid, **two)
    assert client.post(f"/business/campaigns/{c['id']}/creatives", headers=riya, json={"format": "carousel", "title": "x", "url": "https://a.example", "media": []}).status_code == 400
    assert do(client, riya, c["id"], "submit").status_code == 200; r = do(client, riya, d["id"], "submit"); assert r.status_code == 409 and "One free ad can run at a time" in r.json()["detail"]
    yes(client, admin, c["id"]); v, w = login(client, "u4@demo.vibeloop.app"), login(client, "u5@demo.vibeloop.app"); ad = slot(client, v).json()["ad"]
    assert ad["campaignId"] == c["id"]; client.post(f"/ads/campaigns/{c['id']}/event", headers=v, json={"type": "impression", "token": ad["token"]}); assert seen(client, w) is None      # one view a day is its limit
    do(client, riya, c["id"], "cancel"); assert do(client, riya, d["id"], "submit").status_code == 200; client.post(f"/admin/campaigns/{d['id']}/review", json={"action": "reject", "note": "no"}, headers=admin)
    assert client.get("/ads/allowed", headers=riya).json()["free"]["leftThisMonth"] == 1      # one we refused doesn't use one up
    e = make(client, riya, pid, **two); assert do(client, riya, e["id"], "submit").status_code == 200; do(client, riya, e["id"], "cancel")
    f = make(client, riya, pid, **two); r = do(client, riya, f["id"], "submit"); assert r.status_code == 409 and "used your free ads for this month" in r.json()["detail"] and client.get("/ads/allowed", headers=riya).json()["free"]["ok"] is False


def test_states_and_no_waiting(client, admin, riya, sw):
    on(client, admin); business(client, admin, riya); pid = post(client, riya); sw("adsFree"); rules(client, admin, states=["TN"], review=False); c = make(client, riya, pid)
    assert do(client, riya, c["id"], "submit").json()["status"] == "approved"; v = login(client, "u4@demo.vibeloop.app")
    def state(s):
        with SessionLocal() as db: db.get(M.User, "u4").state = s; db.commit()
    state("KA"); assert seen(client, v) is None; state("TN"); assert seen(client, v) == c["id"]
    sw("adsFree", value=False); assert seen(client, v) is None      # the switch stops the running ones too


def test_who_may(client, admin, riya, sw):
    on(client, admin); business(client, admin, riya); pid = post(client, riya); sw("adsFree", "adsByAccount"); p = client.get("/admin/ads/who", headers=admin).json(); assert len(p["kinds"]) == 9 and p["on"] is True
    assert "kind of account" in make(client, riya, pid, want=403)["detail"]      # nothing said: free ads closed, paid ones as before
    campaign(client, riya, pid)
    def put(v, **k): return client.put("/admin/ads/who", headers=admin, json={"kinds": k, **WHY, "version": v})
    assert put(0, business={"free": "yes", "limits": {"perMonth": 5}}, person={"free": "yes", "limits": {"perMonth": 2}}).json()["version"] == 1
    assert client.get("/ads/allowed", headers=riya).json()["free"]["leftThisMonth"] == 5; assert put(0, person={"free": "no"}).status_code == 409      # an old page never overwrites
    make(client, riya, pid); put(1, business={"free": "yes"}, person={"free": "no", "paid": "no"}); a = client.get("/ads/allowed", headers=riya).json(); assert a["free"]["ok"] is False and a["paid"] == {"ok": False, "why": "Paid ads aren't open for your kind of account.", "draft": False}
    now = M.now_ms(); assert client.post("/business/campaigns", headers=riya, json={"name": "x", "postId": pid, "budget": 60000, "startAt": now, "endAt": now + DAY}).status_code == 403
    h = client.get("/admin/ads/who", headers=admin).json()["history"]; assert [x["v"] for x in h] == [2, 1] and h[0]["reason"] == WHY["reason"]
    assert client.put("/admin/ads/who", headers=riya, json={"kinds": {}, **WHY, "version": 2}).status_code == 403


def test_the_words_of_an_ad(client, admin, riya, sw):
    on(client, admin); business(client, admin, riya); fund(client, riya, 200000); c = campaign(client, riya, post(client, riya)); u = f"/business/campaigns/{c['id']}/creatives"
    t = {"format": "text", "title": "Fresh tea", "body": "Hot tea all day long", "tagline": "Chai, always  fresh", "offer": "2 for 1", "brand": "Chai Corner", "hashtags": ["#chai", "Chai", "சென்னை"], "terms": "Only in  our shop", "alt": "A cup", "langs": {"ta": {"title": "சூடான டீ", "tagline": "எப்போதும் புதுசு"}}}
    x = client.post(u, headers=riya, json=t).json(); assert not {"tagline", "terms", "alt"} & set(x)      # off: nothing kept
    sw("adsTagline", "adsAccess"); x = client.post(u, headers=riya, json=t).json(); assert (x["tagline"], x["offer"], x["hashtags"], x["alt"]) == ("Chai, always fresh", "2 for 1", ["chai", "சென்னை"], "A cup"), x
    assert client.post(u, headers=riya, json={**t, "hashtags": ["two words"]}).status_code == 400 and client.post(u, headers=riya, json={**t, "tagline": "x" * 81}).status_code == 422 and client.post(u, headers=riya, json={**t, "terms": "x" * 301}).status_code == 422
    assert client.post(u, headers=riya, json={**t, "tagline": "Official notice: verify your account"}).status_code == 400
    bad = client.post(u, headers=riya, json={**t, "langs": {"hi": {"title": "miracle cure"}}}).json(); assert any(f["code"] == "blocked_term" for f in bad["safety"]["flags"])      # read in every language
    bad = client.post(u, headers=riya, json={**t, "terms": "miracle cure"}).json(); assert any(f["code"] == "blocked_term" for f in bad["safety"]["flags"])
    y = client.post(f"/business/creatives/{x['id']}/copy", headers=riya, json={"campaignId": c["id"]}).json(); assert y["tagline"] == x["tagline"] and y["style"] == "classic"
    client.post(f"/business/creatives/{x['id']}/submit", headers=riya); r = client.post(f"/admin/ads/creatives/{x['id']}/review", headers=admin, json={"action": "approve"}); assert r.status_code == 200 and r.json()["tagline"], r.text
    do(client, riya, c["id"], "submit"); yes(client, admin, c["id"]); v = login(client, "u4@demo.vibeloop.app"); ad = slot(client, v).json()["ad"]; assert ad["tagline"] == "Chai, always fresh" and ad["title"] == "Fresh tea" and "langs" not in ad
    assert ad["terms"] == "Only in our shop" and set(ad["about"]) == {"category", "until"} and ad["about"]["until"] == client.get(f"/business/campaigns/{c['id']}/report", headers=riya).json()["endAt"]      # the kind of business, the last day, the terms
    with SessionLocal() as db: k = db.get(M.User, "u4"); k.profile = {**(k.profile or {}), "lang": "ta"}; db.commit()
    ad = slot(client, v).json()["ad"]; assert ad["title"] == "சூடான டீ" and ad["tagline"] == "எப்போதும் புதுசு" and ad["offer"] == "2 for 1" and ad["lang"] == "ta"
    sw("adsTagline", "adsAccess", value=False); ad = slot(client, v).json()["ad"]; assert ad["title"] == "Fresh tea" and not {"tagline", "terms", "about"} & set(ad)
    sw("adsTagline"); d = campaign(client, riya, post(client, riya), creative={"title": "a", "tagline": " Good  tea ", "hashtags": ["#tea"]}); assert d["creative"]["tagline"] == "Good tea" and d["creative"]["hashtags"] == ["tea"]


def test_links_and_buttons(client, admin, riya, sw, monkeypatch):
    on(client, admin); business(client, admin, riya); fund(client, riya, 200000); c = campaign(client, riya, post(client, riya)); u = f"/business/campaigns/{c['id']}/creatives"; img = upload(client, riya)
    pic = {"format": "image", "title": "Tea", "media": [{"mediaId": img}]}; assert client.post(u, headers=riya, json=pic).status_code == 400      # as before: a photo ad needs a page
    assert "isn't open yet" in client.post(u, headers=riya, json={**pic, "cta": "Follow us"}).json()["detail"] and "Follow us" not in client.get(u, headers=riya).json()["ctas"]
    sw("adsMoreButtons"); assert client.post(u, headers=riya, json={**pic, "cta": "Follow us"}).status_code == 200 and "Follow us" in client.get(u, headers=riya).json()["ctas"]
    assert client.post("/business/ads/link-check", headers=riya, json={"url": "https://tea.example"}).status_code == 404
    sw("adsLinkKinds"); assert client.post(u, headers=riya, json=pic).status_code == 200      # a link is never a must
    r = client.post(u, headers=riya, json={**pic, "url": "https://www.instagram.com/chai"}); assert r.status_code == 400 and "aren't open for ads" in r.json()["detail"]
    p = client.get("/admin/ads/links", headers=admin).json(); assert client.put("/admin/ads/links", headers=admin, json={"kinds": ["website", "instagram"], **WHY, "version": p["version"]}).json()["settings"]["kinds"] == ["website", "instagram"]
    assert client.post(u, headers=riya, json={**pic, "url": "https://www.instagram.com/chai"}).status_code == 200 and client.get("/ads/allowed", headers=riya).json()["links"] == ["website", "instagram"]
    for bad in ("https://bit.ly/x", "https://127.0.0.1/x", "http://tea.example", "https://user@tea.example/"): assert client.post(u, headers=riya, json={**pic, "url": bad}).status_code == 400, bad
    assert client.post("/business/campaigns", headers=riya, json={"name": "x", "type": "profile_promotion", "budget": 60000, "startAt": 1, "endAt": DAY, "creative": {"url": "https://bit.ly/x"}}).status_code == 400
    from app import link_preview as LP
    monkeypatch.setattr(LP, "fetch", lambda db, url, *a, **k: {"url": url, "title": "Tea house", "description": "Fresh", "image": None})
    r = client.post("/business/ads/link-check", headers=riya, json={"url": "https://tea.example/menu"}).json(); assert r["ok"] and r["kind"] == "website" and r["host"] == "tea.example" and r["title"] == "Tea house" and r["read"]
    monkeypatch.setattr(LP, "fetch", lambda db, url, *a, **k: {"url": "https://wa.me/91", "title": "Chat"}); r = client.post("/business/ads/link-check", headers=riya, json={"url": "https://tea.example/go"}).json(); assert r["ok"] is False and "goes on to another page" in r["why"]
    def gone(*a, **k): raise LP.Gone(422, "x")
    monkeypatch.setattr(LP, "fetch", gone); assert client.post("/business/ads/link-check", headers=riya, json={"url": "https://tea.example/no"}).json()["ok"] is False
    with SessionLocal() as db: own = db.get(M.User, "usr_riya"); assert L.of_ad(db, own, None, None, "View profile")["profile"]["id"] == own.id and "profile" not in L.of_ad(db, own, None, None, "Learn more")      # an ad without a version of its own
    assert L.kind("https://play.google.com/store/apps/details?id=a") == "play" and L.kind("https://notinstagram.com/x") == "website" and L.kind("https://m.youtube.com/x") == "youtube"


def test_the_order(client, admin, riya, sw):
    on(client, admin); business(client, admin, riya); fund(client, riya, 200000); pid = post(client, riya); sw("adsFree"); free = make(client, riya, pid); paid = campaign(client, riya, post(client, riya))
    for i in (free["id"], paid["id"]): assert do(client, riya, i, "submit").status_code == 200; yes(client, admin, i)
    v = login(client, "u4@demo.vibeloop.app"); assert seen(client, v) == paid["id"]      # a free one never pushes a paid one out
    sw("adsOrder"); assert seen(client, v) == paid["id"]; first = {"order": ["free", "given", "paid", "others"], **WHY, "version": 0}
    assert client.put("/admin/ads/order", headers=admin, json=first).status_code == 400 and client.put("/admin/ads/order", headers=admin, json={**first, "freeFirst": True}).status_code == 200; assert seen(client, v) == free["id"]
    for i in (free["id"], paid["id"]): do(client, riya, i, "pause")
    own = {"on": True, "title": "Tell a friend", "url": "https://loopvib.example/invite"}; assert client.put("/admin/ads/order", headers=admin, json={**first, "freeFirst": True, "own": own, "version": 1}).status_code == 200
    ad = slot(client, v).json()["ad"]; assert ad["title"] == "Tell a friend" and ad["label"] == "From LoopVib" and "campaignId" not in ad


def test_a_gift_needs_two_people_and_is_never_income(client, admin, riya, sw):
    on(client, admin); a = business(client, admin, riya); pid = post(client, riya); sw("adsGift"); before = money(); h = handle(client, riya)
    r = client.post("/admin/ads/gift", headers=admin, json={"to": h, "days": 14, "viewsADay": 0, "places": ["feed", "explore"], "note": "Thank you for the festival stall", "reason": "helped us at the festival"}); assert r.status_code == 202, r.text
    assert client.get("/ads/allowed", headers=riya).json()["gifts"] == []
    from app import makerchecker as MC
    with SessionLocal() as db:
        q = db.get(MC.ApprovalRequest, r.json()["request"]["id"]); second = db.scalar(select(M.User).where(M.User.id != q.requested_by, M.User.id != a["ownerId"])); F._given(db, q.payload, second)
    g = client.get("/ads/allowed", headers=riya).json()["gifts"]; assert len(g) == 1 and g[0]["viewsADay"] == 0
    c = make(client, riya, pid, giftId=g[0]["id"], endAt=M.now_ms() + 14 * DAY - 5000, placements=["feed", "explore"]); assert c["label"] == "Gift from LoopVib"      # also while free ads themselves are closed
    assert do(client, riya, c["id"], "submit").json()["status"] == "pending"; yes(client, admin, c["id"]); assert seen(client, login(client, "u4@demo.vibeloop.app")) == c["id"]
    assert client.get("/ads/allowed", headers=riya).json()["gifts"] == [] and make(client, riya, pid, want=409, giftId=g[0]["id"])
    x = client.get("/admin/ads/gift", headers=admin).json()["items"][0]; assert x["state"] == "used" and x["status"] == "active" and money() == before


def test_the_tagline_list(client, admin, riya, sw):
    assert client.get("/ads/taglines", headers=riya).status_code == 404; sw("adsTaglineIdeas"); g = client.get("/ads/taglines", headers=riya).json()["groups"]; assert [x["id"] for x in g] == ["brand", "product", "business", "creator", "offers", "app"] and all(x["lines"] for x in g)
    p = client.get("/admin/ads/taglines", headers=admin).json(); v = {x["id"]: x["lines"] for x in p["groups"]}
    def put(ver, **k): return client.put("/admin/ads/taglines", headers=admin, json={"groups": {**v, **k}, **WHY, "version": ver})
    assert put(0, brand=["Verify your account now"]).status_code == 400 and put(0, brand=["x" * 81]).status_code == 400 and put(0, brand=["Seen by more people", " Seen by  more people "], offers=[]).status_code == 200
    g = client.get("/ads/taglines", headers=riya).json()["groups"]; assert g[0]["lines"] == ["Seen by more people"] and "offers" not in [x["id"] for x in g] and len(client.get("/ads/taglines?group=creator", headers=riya).json()["groups"]) == 1


def test_plain_words_and_help_about_one_ad(client, admin, riya, sw):
    on(client, admin); business(client, admin, riya); fund(client, riya, 200000); c = campaign(client, riya, post(client, riya)); i = c["id"]; assert c["say"] == {"key": "draft", "label": "Draft"}
    word = lambda: next(x for x in client.get("/business/campaigns", headers=riya).json() if x["id"] == i)["say"]
    do(client, riya, i, "submit"); assert word()["label"] == "Being checked"
    client.post(f"/admin/campaigns/{i}/review", json={"action": "request_changes", "note": "Say the price"}, headers=admin); assert word() == {"key": "changes", "label": "Needs changes", "reason": "Say the price"}
    do(client, riya, i, "submit"); yes(client, admin, i); assert word()["label"] == "Running"; change(i, start_at=M.now_ms() + DAY); w = word(); assert w["label"] == "Scheduled" and w["from"] > M.now_ms()
    client.post(f"/admin/campaigns/{i}/review", json={"action": "pause", "note": "The shop is closed"}, headers=admin); assert word() == {"key": "suspended", "label": "On hold by LoopVib", "by": "loopvib", "reason": "The shop is closed"}
    client.post(f"/admin/campaigns/{i}/review", json={"action": "resume"}, headers=admin); do(client, riya, i, "pause"); assert word() == {"key": "paused", "label": "On hold", "by": "you"}
    change(i, status="completed"); assert word()["label"] == "Ended"
    q = {"what": "numbers", "text": "It says no views, but people saw it"}; assert client.post(f"/business/campaigns/{i}/ask", headers=riya, json=q).status_code == 404; sw("adsHelpAsk")
    t = client.post(f"/business/campaigns/{i}/ask", headers=riya, json=q); assert t.status_code == 200, t.text; assert t.json()["ticket"] and t.json()["campaign"]["id"] == i and t.json()["subject"].startswith("The numbers look wrong")
    assert client.post(f"/business/campaigns/{i}/ask", headers=riya, json=q).status_code == 409 and client.post(f"/business/campaigns/{i}/ask", headers=login(client, "u4@demo.vibeloop.app"), json=q).status_code == 404


def test_the_staff_page_of_free_ads(client, admin, riya, sw):
    """admin/src/pages/FreeAds.tsx and the review desk: the shapes they read, never for a person who isn't staff, and every word is seen before a yes."""
    want = {"free": ("settings", "formats", "places", "states", "numbers"), "who": ("kinds", "limits"), "links": ("all",), "taglines": ("groups",), "order": ("settings", "groups"), "gift": ("items", "places")}
    for k, names in want.items():
        assert client.get(f"/admin/ads/{k}", headers=riya).status_code == 403; p = client.get(f"/admin/ads/{k}", headers=admin); assert p.status_code == 200 and all(n in p.json() for n in names), (k, p.text)
        assert k == "gift" or {"version", "on", "history"} <= set(p.json()), k
    on(client, admin); business(client, admin, riya); sw("adsFree", "adsTagline", "adsHelpAsk", "adsMoreButtons", "adsLinkKinds"); rules(client, admin, checked=False, formats=["text"]); c = make(client, riya, post(client, riya)); fund(client, riya, 200000); paid = campaign(client, riya, post(client, riya))
    a = client.get("/ads/allowed", headers=riya).json(); assert a["tagline"] and a["help"] and a["linkCheck"] and not a["access"] and "Follow us" in a["moreButtons"] and a["linkNames"]["website"] == "Website" and set(a["linkNames"]) == set(a["links"])
    x = client.post(f"/business/campaigns/{c['id']}/creatives", headers=riya, json={"format": "text", "title": "Tea", "body": "Hot tea all day long", "tagline": "Always fresh"}).json(); client.post(f"/business/creatives/{x['id']}/submit", headers=riya)
    sw("adsTagline", value=False); row = next(r for r in client.get("/admin/ad-review/creatives", headers=admin).json()["creatives"] if r["id"] == x["id"]); assert row["words"] == {"tagline": "Always fresh"} and "tagline" not in row
    ids = lambda how: {r["id"] for r in client.get(f"/admin/ad-campaigns?pricing={how}", headers=admin).json()}
    assert c["id"] in ids("free") and paid["id"] not in ids("free") and paid["id"] in ids("paid") and c["id"] not in ids("paid")
    t = client.get("/admin/controltower", headers=admin).json(); assert t["FreeCampaigns"]["campaigns"] >= 1 and "spent" not in t["FreeCampaigns"]


def test_an_easy_ad_can_be_free(client, admin, riya, sw, monkeypatch):
    """One line, a place and days: the short form makes a free ad too. It is the same kind of draft, checked by the same rules."""
    on(client, admin); business(client, admin, riya); sw("adsEasy"); b = {"line": "Fresh chai all day", "place": {"pins": ["600001"]}, "days": 3, "free": True}
    easy = lambda want=200, **kw: (r := client.post("/business/ads/easy", headers=riya, json={**b, **kw}), (r.status_code == want) or pytest.fail(f"{r.status_code} {r.text}"))[0].json()
    easy(403)      # free ads are off
    sw("adsFree"); rules(client, admin, checked=False, perMonth=2, running=2); closed(client, admin, monkeypatch); sw("adsManager", "adsManagerApp"); before = money()
    x = easy(key="easy-free-01"); c = x["campaign"]; assert x["quote"] is None and c["pricing"] == "free" and c["budget"] == 0 and c["label"] == "Free ad" and c["placements"] == ["feed"] and c["targeting"]["zone"]["pins"] == ["600001"]
    assert easy(key="easy-free-01")["campaign"]["id"] == c["id"]      # sent twice: one draft
    easy(422, budget=50000); easy(422, free=False); easy(400, days=8)      # no budget on a free ad; a paid one needs one; not longer than the rules
    img = upload(client, riya); easy(400, photo=f"/media/{img}.png"); y = easy(photo=f"/media/{img}.png", url="https://chai.example"); sw("adsMoreButtons"); z = easy(photo=f"/media/{img}.png")
    kind = lambda i: [(k["format"], k["cta"]) for k in client.get(f"/business/campaigns/{i}/creatives", headers=riya).json()["creatives"]]; assert kind(y["campaign"]["id"]) == [("image", "Learn more")] and kind(z["campaign"]["id"]) == [("image", "View profile")]
    r = do(client, riya, c["id"], "submit"); assert r.status_code == 200 and r.json()["status"] == "pending", r.text; k = yes(client, admin, c["id"]); assert abs((k["endAt"] - k["startAt"]) - 3 * DAY) < 60_000 and money() == before


def test_no_step_of_a_free_ad_is_on_a_money_page(client, admin, riya, sw):
    """Strict (owner's text §2 and §17, check 19): made, sent, shown, tapped, run once more, given back, stopped, or a gift: the books, the bills, the wallet and the income pages say the same as before."""
    on(client, admin); a = business(client, admin, riya); fund(client, riya, 200000); sw("adsFree", "adsGift"); rules(client, admin, perMonth=0, running=3, renewals=2); viewer = login(client, "u4@demo.vibeloop.app")
    rows, said = money(), pages(client, admin, riya); say = lambda i, what, **b: client.post(f"/admin/campaigns/{i}/{what}", json=b, headers=admin)      # noqa: E731
    same = lambda step: (money() == rows and pages(client, admin, riya) == said) or pytest.fail(step)      # noqa: E731
    c = make(client, riya, post(client, riya))["id"]; assert do(client, riya, c, "submit").status_code == 200; yes(client, admin, c); ad = slot(client, viewer).json()["ad"]
    for kind in ("impression", "click"): assert client.post(f"/ads/campaigns/{c}/event", headers=viewer, json={"type": kind, "token": ad["token"]}).json()["counted"]
    same("shown and tapped"); r = say(c, "refund", amount=10000, reason="asked for it", idempotencyKey="free-refund-1"); assert r.status_code == 400 and "exceeds what was spent" in r.json()["detail"]; same("a refund asked for")
    change(c, start_at=M.now_ms() - 2 * DAY, end_at=M.now_ms() - 1); slot(client, viewer); assert do(client, riya, c, "renew").status_code == 200; yes(client, admin, c); same("run once more")
    assert do(client, riya, c, "cancel").json()["status"] == "cancelled"; same("stopped")
    from app import makerchecker as MC
    r = client.post("/admin/ads/gift", headers=admin, json={"to": handle(client, riya), "days": 3, "viewsADay": 5, "reason": "helped us at the festival"}); assert r.status_code == 202, r.text
    with SessionLocal() as db: q = db.get(MC.ApprovalRequest, r.json()["request"]["id"]); F._given(db, q.payload, db.scalar(select(M.User).where(M.User.id != q.requested_by, M.User.id != a["ownerId"])))
    g = client.get("/ads/allowed", headers=riya).json()["gifts"][0]; k = make(client, riya, post(client, riya), giftId=g["id"])["id"]; assert do(client, riya, k, "submit").status_code == 200; yes(client, admin, k); assert seen(client, viewer) == k; same("a gift")
    assert say(k, "review", action="pause", note="not this one").status_code == 200 and seen(client, viewer) is None; same("a gift we stopped")


def test_a_paid_plan_alone_never_makes_an_ad_free(client, admin, riya, sw):
    on(client, admin); business(client, admin, riya); pid = post(client, riya)
    with SessionLocal() as db: db.add(M.Subscription(user_id="usr_riya", plan_id="pro_free", status="active", renews_at=M.now_ms() + 30 * DAY, order_id="t_free")); db.commit()
    assert client.get("/ads/allowed", headers=riya).json()["free"]["ok"] is False and make(client, riya, pid, want=403)
    sw("adsFree", "adsByAccount"); p = client.put("/admin/ads/who", headers=admin, json={"kinds": {"free_plan": {"free": "yes"}, "person": {"paid": "yes"}}, **WHY, "version": 0}); assert p.status_code == 200
    a = client.get("/ads/allowed", headers=riya).json(); assert "paid_plan" in a["kinds"] and "free_plan" not in a["kinds"] and a["free"]["ok"] is False and a["free"]["open"] is False; make(client, riya, pid, want=403)
    c = campaign(client, riya, pid); assert do(client, riya, c["id"], "submit").status_code == 402      # and a paid one needs money, plan or not
    assert client.put("/admin/ads/who", headers=admin, json={"kinds": {"paid_plan": {"free": "yes"}}, **WHY, "version": 1}).status_code == 200 and client.get("/ads/allowed", headers=riya).json()["free"]["ok"] is True      # only when staff say so


def test_the_limits_hold_at_the_same_moment(client, admin, riya, sw):
    on(client, admin); a = business(client, admin, riya); sw("adsFree", "adsGift"); rules(client, admin, perMonth=1, running=5, renewals=1); pid = post(client, riya)
    ids = [make(client, riya, pid)["id"] for _ in range(4)]; got = together(4, lambda i: do(client, riya, ids[i], "submit").status_code); assert sorted(got) == [200, 409, 409, 409], got      # one a month
    rules(client, admin, perMonth=0, running=2); rest = [x for x in ids if x not in _sent(ids)]; got = together(3, lambda i: do(client, riya, rest[i], "submit").status_code); assert sorted(got) == [200, 409, 409], got      # two at a time
    one = _sent(ids)[0]; yes(client, admin, one); change(one, start_at=M.now_ms() - 2 * DAY, end_at=M.now_ms() - 1); got = together(3, lambda i: do(client, riya, one, "renew").status_code); assert sorted(got) == [200, 409, 409], got      # once more, once
    from app.kvutil import kv_put
    with SessionLocal() as db: kv_put(db, F.GNS, f"{a['id']}:g1", {"days": 3, "viewsADay": 0, "places": ["feed"], "until": M.now_ms() + DAY, "note": "", "at": M.now_ms(), "campaignId": None}); db.commit()
    two = [make(client, riya, pid, giftId="g1")["id"] for _ in range(3)]; got = together(3, lambda i: do(client, riya, two[i], "submit").status_code); assert sorted(got) == [200, 409, 409], got      # one gift, one ad

def _sent(ids):
    with SessionLocal() as db: return list(db.scalars(select(A.Campaign.id).where(A.Campaign.id.in_(ids), A.Campaign.status != "draft")))


def test_no_limit_is_said_only_where_staff_set_none(client, admin, riya, sw):
    on(client, admin); business(client, admin, riya); sw("adsFree"); f = lambda: client.get("/ads/allowed", headers=riya).json()["free"]      # noqa: E731
    assert f()["leftThisMonth"] == 1 and f()["viewsADay"] == 500 and f()["days"] == 7      # as delivered: every limit is a number
    rules(client, admin, perMonth=0, viewsADay=0); assert f()["leftThisMonth"] is None and f()["viewsADay"] is None and f()["days"] == 7
    rules(client, admin, perMonth=3, viewsADay=9); assert f()["leftThisMonth"] == 3 and f()["viewsADay"] == 9; c = make(client, riya, post(client, riya)); do(client, riya, c["id"], "submit"); x = next(k for k in client.get("/business/campaigns", headers=riya).json() if k["id"] == c["id"])
    assert x["free"]["viewsADay"] == 9 and "nlimited" not in str(client.get("/ads/allowed", headers=riya).json()) + str(x)
