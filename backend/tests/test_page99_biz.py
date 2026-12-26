"""Page 99, business and other apps (26 Dec): several accounts, numbers, other accounts, hiding, mentions; picture and area rules; the report as a PDF; the draft for other ad services;
the customer list; many papers to one table; places for our own machines. All OFF. Every outside service here is a fake one."""
import base64, csv, io, json, types, wave, zipfile
import pytest
from PIL import Image
from sqlalchemy import select
from app import ad_place_rules as AP, ads_outside as AO, cross_net as X, lead_list as LL, local_ai, models as M, own_places as OP, raji_paper as RP, read_text, realtime
from app.config_resolver import BASE
from app.crypto_store import encrypt
from app.db import SessionLocal
from app.feature_registry import META
from tests.conftest import login
from tests.test_ad_creatives import fake_provider, go_live, setup  # noqa: F401
from tests.test_ideas26 import ALL, _keys, _post, _run, net, on, people, told  # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")

CROSS = ["crossAccounts", "crossNumbers", "crossRivals", "crossHide", "crossMentions"]
KEYS = [*CROSS, "adsPictureArea", "adsReportPdf", "adsOutsideDraft", "leadListLink", "papersTable", "speechIndian", "voiceIndian", "voiceOwnPlace", "translateIndian"]


@pytest.fixture()
def sw(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); OP.forget()
    yield lambda *ks, to=True: [monkeypatch.setitem(BASE["features"], k, to) for k in ks]
    OP.forget()


def test_all_off_and_registered():
    lines, inv = (json.load(open(f"app/data/{f}.json")) for f in ("switch_lines", "feature_inventory"))
    for k in KEYS: assert BASE["features"][k] is False and k in META and k in lines and k in inv

@pytest.mark.parametrize("path", ["/me/cross/numbers", "/me/cross/rivals", "/me/cross/mentions", "/business/list-app"])
def test_off_says_nothing(client, riya, path): assert client.get(path, headers=riya).status_code == 404

@pytest.mark.parametrize("path", ["/admin/cross/more", "/admin/ads/place-rules", "/admin/places"])
def test_staff_only(client, riya, admin, path): assert client.get(path, headers=riya).status_code == 403 and client.get(path, headers=admin).status_code == 200


# ---------------------------------------------------------------- other apps
def _link_ig(client, h, net, page="pg", ig="ig1", name="riyashop", who="fb-7", **q):
    s = client.get("/me/cross/instagram/start", headers=h, params=q); assert s.status_code == 200, s.text; url = s.json()["url"]; st = url.split("state=")[1].split("&")[0]
    net.say = {"/oauth/access_token": {"access_token": f"TOKEN-{page}", "expires_in": 5000000}, "/me/accounts": {"data": [{"id": page, "name": name, "access_token": f"PAGE-{page}", "instagram_business_account": {"id": ig, "username": name}}]}, "/me": {"id": who}}
    r = client.get("/cross/instagram/back", params={"state": st, "code": "c1"}); assert r.status_code == 200, r.text; return url

def _accs(client, h): return next(a for a in client.get("/me/cross", headers=h).json()["apps"] if a["id"] == "instagram").get("accounts") or []

def _sent(client, h, net, pid, to, rid, ig):
    _post(pid, media_url="https://cdn.example.test/a.jpg", media_kind="image"); assert client.post(f"/posts/{pid}/cross", headers=h, json={"to": [to], "text": "Hello"}).status_code == 200
    net.say = {"/media_publish": {"id": rid}, f"/{ig}/media": {"id": "c9"}, "/c9": {"status_code": "FINISHED"}, f"/{rid}": {"permalink": "https://www.instagram.com/p/x"}}; _run()

def test_several_accounts_and_nobody_elses(client, people, admin, on, net, told):
    r, o = people["usr_riya"], people["u1"]; _keys(client, admin, "instagram"); _link_ig(client, r, net)
    assert client.get("/me/cross/instagram/start", headers=r, params={"more": True}).status_code == 404 and not _accs(client, r)      # off
    on |= set(CROSS); _link_ig(client, r, net, "pg2", "ig2", "riyafood", more=True); a = _accs(client, r); assert [x["account"] for x in a] == ["riyashop", "riyafood"] or [x["account"].lstrip("@") for x in a] == ["riyashop", "riyafood"]; acc = a[1]["acc"]; assert len(acc) == 8
    _link_ig(client, r, net, "pg2", "ig2", "riyafood", more=True); assert [x["acc"] for x in _accs(client, r)] == ["", acc]      # the same one again: no second row
    _sent(client, r, net, "b1", f"instagram:{acc}", "77", "ig2"); assert any("/ig2/media" in u for _, u, _ in net.calls) and not any("/ig1/media" in u for _, u, _ in net.calls)
    j = next(x for x in next(a for a in client.get("/posts/b1/cross", headers=r).json()["apps"] if a["id"] == "instagram")["accounts"] if x["acc"] == acc)["job"]; assert j["state"] == "sent"
    # somebody else: the same letters lead nowhere
    _post("o1", by="u1", media_url="https://cdn.example.test/a.jpg", media_kind="image"); n = len(net.calls)
    assert client.post("/posts/o1/cross", headers=o, json={"to": [f"instagram:{acc}"]}).status_code == 409 and client.put("/me/cross/instagram/for", headers=o, json={"acc": acc, "business": False}).status_code == 404
    assert client.get("/me/cross/instagram/start", headers=o, params={"acc": acc}).status_code == 404 and client.put("/me/cross/instagram/place", headers=o, json={"acc": acc, "id": "ig2"}).status_code == 404
    assert client.post("/me/cross/inbox/reply", headers=o, json={"svc": "instagram", "acc": acc, "kind": "comment", "id": "k1", "text": "x"}).status_code in (404, 409)
    assert client.post("/me/cross/inbox/hide", headers=o, json={"svc": "instagram", "acc": acc, "id": "k1", "postId": "b1", "hide": True, "sure": True}).status_code == 409
    client.delete("/me/cross/instagram", headers=o, params={"acc": acc}); assert len(_accs(client, r)) == 2 and len(net.calls) == n
    assert client.post("/posts/b1/cross", headers=r, json={"to": ["instagram:../x"]}).status_code == 422 and client.put("/me/cross/instagram/for", headers=r, json={"acc": acc, "business": True}).status_code == 409      # no business here
    with SessionLocal() as db: assert "TOKEN" not in json.dumps([k.value for k in db.scalars(select(M.KV).where(M.KV.ns == "crossLink"))])
    client.delete("/me/cross/instagram", headers=r, params={"acc": acc}); assert [x["acc"] for x in _accs(client, r)] == [""]

def test_as_many_as_allowed(client, people, admin, on, net):
    r = people["usr_riya"]; on |= set(CROSS); _keys(client, admin, "instagram"); _link_ig(client, r, net)
    for n in range(4): _link_ig(client, r, net, f"p{n}", f"i{n}", f"shop{n}", more=True)
    assert client.get("/me/cross/instagram/start", headers=r, params={"more": True}).status_code == 409 and len(_accs(client, r)) == 5

def test_the_business_beside_an_account(client, people, admin, on, net):
    r = people["usr_riya"]; on |= set(CROSS); setup(client, admin, r); _keys(client, admin, "instagram"); _link_ig(client, r, net)
    assert client.put("/me/cross/instagram/for", headers=r, json={"business": True}).status_code == 200 and _accs(client, r)[0]["business"] == "Dosa Corner"
    client.put("/me/cross/instagram/for", headers=r, json={"business": False}); assert _accs(client, r)[0]["business"] is None

def test_more_rights_are_asked_only_while_a_part_is_on(client, people, admin, on, net):
    r = people["usr_riya"]; _keys(client, admin, "instagram"); assert "instagram_manage_insights" not in _link_ig(client, r, net); on.add("crossNumbers"); assert "instagram_manage_insights" in _link_ig(client, r, net)

def test_numbers_are_theirs_or_empty(client, people, admin, on, net, told):
    r = people["usr_riya"]; on |= set(CROSS); _keys(client, admin, "instagram"); assert client.get("/me/cross/numbers", headers=r).json()["accounts"] == []      # nothing linked
    _link_ig(client, r, net); _sent(client, r, net, "b1", "instagram", "77", "ig1")
    net.say = {"/77/insights": {"data": [{"name": "views", "total_value": {"value": 120}}, {"name": "likes", "values": [{"value": 9}]}]}, "/ig1": {"followers_count": 400}}
    d = client.get("/me/cross/numbers", headers=r).json(); a = d["accounts"][0]; p = a["posts"][0]; assert (a["followers"], p["views"], p["likes"], p["comments"], p["saves"]) == (400, 120, 9, None, None) and d["total"]["views"] == 120 and d["total"]["shares"] is None
    net.say = {"/ig1": X.Refused("busy", again=True), "/77/insights": X.Refused("gone")}; d = client.get("/me/cross/numbers", headers=r).json(); assert d["accounts"][0]["followers"] is None and d["accounts"][0]["posts"] == [] and d["accounts"][0]["why"] == "gone"
    on.discard("crossPost"); assert client.get("/me/cross/numbers", headers=r).status_code == 404

def test_other_accounts(client, people, admin, on, net):
    r = people["usr_riya"]; on |= set(CROSS); _keys(client, admin, "instagram"); put = lambda *n, svc="instagram": client.put("/me/cross/rivals", headers=r, json={"items": [{"svc": svc, "name": x} for x in n]})  # noqa: E731
    assert put("otherShop").status_code == 409; _link_ig(client, r, net); assert put("bad{name}").status_code == 422 and put("x", svc="facebook").status_code == 422 and put(*[f"shop{i}" for i in range(11)]).status_code == 422
    assert put("@OtherShop", "othershop", "private.one").json()["names"] == [{"svc": "instagram", "name": "othershop"}, {"svc": "instagram", "name": "private.one"}]
    def say(kw):
        if "private.one" in kw["params"]["fields"]: raise X.Refused("Not a business account")
        return {"business_discovery": {"username": "othershop", "followers_count": 900, "media_count": 3, "media": {"data": [{"like_count": 5, "comments_count": 1}, {"like_count": 50, "comments_count": 2}, {"like_count": 7}]}}}
    net.say = {"/ig1": say}; i = client.get("/me/cross/rivals", headers=r).json()["items"]; assert (i[0]["followers"], i[0]["likes"], i[1]["followers"], i[1]["why"]) == (900, 7, None, "Not a business account")
    assert client.get("/me/cross/rivals", headers=people["u1"]).json()["items"] == []

def test_hide_needs_a_yes_and_an_own_post(client, people, admin, on, net, told):
    r = people["usr_riya"]; on |= set(CROSS); _keys(client, admin, "instagram"); _link_ig(client, r, net); _sent(client, r, net, "b1", "instagram", "77", "ig1"); net.say = {"/77/comments": {"data": [{"id": "k1", "username": "anu", "text": "Bad", "timestamp": "2026-12-26T10:00:00+0000"}]}, "/k1": {"success": True}, "/conversations": {"data": []}}
    ask = lambda **k: client.post("/me/cross/inbox/hide", headers=k.pop("h", r), json={"svc": "instagram", "id": "k1", "postId": "b1", "hide": True, "sure": True, **k})  # noqa: E731
    n = len(net.calls); assert ask(sure=False).status_code == 409 and ask(postId="b2").status_code == 404 and ask(h=people["u1"]).status_code == 409 and ask(hide=False).status_code == 404 and ask(id="../me").status_code == 422 and len(net.calls) == n
    assert ask(id="k9").status_code == 404 and ask().json() == {"hidden": True} and net.calls[-1][0] == "POST" and net.calls[-1][2]["data"]["hide"] == "true"
    b = client.get("/me/cross/inbox", headers=r).json(); assert b["canHide"] and b["items"][0]["hidden"] is True; assert ask(hide=False).json() == {"hidden": False} and net.calls[-1][2]["data"]["hide"] == "false"
    on.discard("crossHide"); assert ask().status_code == 404 and "hidden" not in client.get("/me/cross/inbox", headers=r).json()["items"][0]

def test_a_post_goes_to_a_place_once_whatever_the_link_is_called(client, people, admin, on, net, told):
    """Unlinked and linked again: a new name for the same page, but no second post and no new day."""
    r = people["usr_riya"]; on |= set(CROSS); _keys(client, admin, "instagram"); _link_ig(client, r, net); _link_ig(client, r, net, "pg2", "ig2", "riyafood", more=True); acc = _accs(client, r)[1]["acc"]
    _sent(client, r, net, "b1", f"instagram:{acc}", "77", "ig2"); net.say = {"/me/permissions": {"success": True}}; client.delete("/me/cross/instagram", headers=r, params={"acc": acc})
    _link_ig(client, r, net, "pg2", "ig2", "riyafood", more=True); new = _accs(client, r)[1]["acc"]; assert new != acc
    n = len(net.calls); d = client.post("/posts/b1/cross", headers=r, json={"to": [f"instagram:{new}"], "text": "Hello"}); assert d.status_code == 200 and _run() == 0 and len(net.calls) == n
    assert next(x for x in next(a for a in d.json()["apps"] if a["id"] == "instagram")["accounts"] if x["acc"] == new)["job"]["state"] == "sent"      # and it says so
    _sent(client, r, net, "b2", f"instagram:{new}", "78", "ig2"); _post("b3", media_url="https://cdn.example.test/a.jpg", media_kind="image"); assert client.post("/posts/b3/cross", headers=r, json={"to": ["instagram"]}).status_code == 429      # two a day for the app, not for each link

def test_a_new_page_in_the_old_place(client, people, admin, on, net, told):
    r = people["usr_riya"]; on |= set(CROSS); _keys(client, admin, "instagram"); _link_ig(client, r, net); _sent(client, r, net, "b1", "instagram", "77", "ig1"); net.say = {"/me/permissions": {"success": True}}; client.delete("/me/cross/instagram", headers=r); _link_ig(client, r, net, "pgB", "igB", "riyatwo")
    net.say = {"/igB": {"followers_count": 5}, "/conversations": {"data": []}}; assert client.get("/me/cross/numbers", headers=r).json()["accounts"][0]["posts"] == [] and client.get("/me/cross/inbox", headers=r).json()["items"] == []      # the old page's posts are not asked with the new page's key
    assert client.post("/me/cross/inbox/hide", headers=r, json={"svc": "instagram", "id": "k1", "postId": "b1", "hide": True, "sure": True}).status_code == 404
    _sent(client, r, net, "b1x", "instagram", "79", "igB"); assert client.post("/posts/b1/cross", headers=r, json={"to": ["instagram"], "text": "Hello"}).status_code == 429      # the day's two
    with SessionLocal() as db: db.merge(M.KV(ns="crossday", key="usr_riya:instagram", value={})); db.commit()
    assert client.post("/posts/b1/cross", headers=r, json={"to": ["instagram"], "text": "Hello"}).status_code == 200; net.say = {"/media_publish": {"id": "80"}, "/igB/media": {"id": "c9"}, "/c9": {"status_code": "FINISHED"}, "/80": {"permalink": "https://www.instagram.com/p/y"}}; assert _run() == 1

def test_one_that_may_be_there_is_not_sent_again(client, people, admin, on, net, told):
    r = people["usr_riya"]; _keys(client, admin, "instagram"); _link_ig(client, r, net); _post("b1", media_url="https://cdn.example.test/a.jpg", media_kind="image"); go = lambda: client.post("/posts/b1/cross", headers=r, json={"to": ["instagram"]})  # noqa: E731
    go(); net.say = {"/ig1/media": lambda kw: 1 / 0}; _run(); assert go().status_code == 409 and client.post("/posts/b1/cross/instagram/again", headers=r).status_code == 409

def test_unlinking_ends_only_that_sign_in(client, people, admin, on, net):
    r = people["usr_riya"]; on |= set(CROSS); _keys(client, admin, "instagram"); _link_ig(client, r, net); _link_ig(client, r, net, "pg2", "ig2", "riyafood", more=True); _link_ig(client, r, net, "pg3", "ig3", "other", who="fb-9", more=True); a = [x["acc"] for x in _accs(client, r)]
    ends = lambda: [kw["params"]["access_token"] for m, u, kw in net.calls if m == "DELETE"]; net.say = {"/me/permissions": {"success": True}}; drop = lambda x: client.delete("/me/cross/instagram", headers=r, params={"acc": x})  # noqa: E731
    drop(a[1]); assert ends() == []      # the first account lives on the same sign-in
    drop(a[2]); assert ends() == ["TOKEN-pg3"]; drop(""); assert ends() == ["TOKEN-pg3", "TOKEN-pg"]

def test_names_and_places_stay_when_the_first_goes(client, people, admin, on, net):
    r = people["usr_riya"]; on |= set(CROSS); _keys(client, admin, "instagram"); _link_ig(client, r, net)
    for n in range(4): _link_ig(client, r, net, f"p{n}", f"i{n}", f"shop{n}", more=True)
    client.put("/me/cross/rivals", headers=r, json={"items": [{"svc": "instagram", "name": "othershop"}]}); client.delete("/me/cross/instagram", headers=r); net.say = {"/i0": {"business_discovery": {"username": "othershop", "followers_count": 900}}}
    assert client.get("/me/cross/rivals", headers=r).json()["items"][0]["followers"] == 900 and client.put("/me/cross/rivals", headers=r, json={"items": [{"svc": "instagram", "name": "two"}]}).json()["names"] == [{"svc": "instagram", "name": "two"}]
    _link_ig(client, r, net, "p5", "i5", "shop5"); assert len(_accs(client, r)) == 5; client.delete("/me/cross/instagram", headers=r); _link_ig(client, r, net, "p6", "i6", "shop6", more=True); assert len(_accs(client, r)) == 5
    client.delete("/me/cross/instagram", headers=r)
    with SessionLocal() as db: db.merge(M.KV(ns="crossLink", key="usr_riya:instagram:aaaaaaaa", value={"name": "x", "at": 1})); db.commit()
    assert client.get("/me/cross/instagram/start", headers=r).status_code == 409 and client.get("/me/cross/instagram/start", headers=r, params={"more": True}).status_code == 409      # five others are five


# The same calls one step lower: answers shaped like the apps' own documents, with their statuses and what they leave out by default.
class Wire:
    def __init__(self): self.calls, self.video, self.held = [], {"likes", "comments", "sharedposts", "captions", "id"}, set()
    def __call__(self, method, url, **kw):
        self.calls.append((method, url, kw)); q = kw.get("params") or {}; ok = lambda j, code=200: types.SimpleNamespace(status_code=code, json=lambda: j, headers={})  # noqa: E731
        if "commentThreads" in url:      # "published" is the default of moderationStatus
            both = ["y1", "y2", "y9"]; want = q.get("moderationStatus", "published"); ids = [i for i in both if (i in self.held) == (want == "heldForReview")]
            return ok({"items": [{"id": i, "snippet": {"topLevelComment": {"snippet": {"authorDisplayName": "Anu", "textDisplay": "Hi", "publishedAt": "2026-12-26T10:00:00Z"}}}} for i in ids]})
        if "setModerationStatus" in url: (self.held.add if q["moderationStatus"] == "heldForReview" else self.held.discard)(q["id"]); return types.SimpleNamespace(status_code=204, json=lambda: (_ for _ in ()).throw(ValueError()), headers={})
        if url.endswith("/555"):      # a Video of a page
            if bad := [f for f in (x.split(".")[0] for x in q["fields"].split(",")) if f not in self.video]: return ok({"error": {"message": f"(#100) Tried accessing nonexisting field ({bad[0]})", "type": "OAuthException", "code": 100}}, 400)
            return ok({"likes": {"data": [], "summary": {"total_count": 12}}, "comments": {"data": [], "summary": {"total_count": 3}}, "id": "555"})
        if url.endswith("/9_1"): return ok({"shares": {"count": 2}, "reactions": {"data": [], "summary": {"total_count": 8}}, "comments": {"data": [], "summary": {"total_count": 1}}, "id": "9_1"})
        if url.endswith("/9_1/insights"): return ok({"error": {"message": "(#100) The value must be a valid insights metric", "code": 100}}, 400)
        if url.endswith("/old"): return ok({"error": {"message": "Error validating access token", "code": 190}}, 400)
        if url.endswith("/many"): return ok({"error": {"message": "Application request limit reached", "code": 4}}, 400)
        return ok({}, 503)

@pytest.fixture()
def wire(monkeypatch): w = Wire(); monkeypatch.setattr(X.httpx, "request", w); return w

def test_numbers_of_a_page_as_the_app_gives_them(wire):
    n = lambda rid: X.numbers("facebook", {}, {"token": "T"}, {"id": "9", "token": "P"}, rid)  # noqa: E731
    assert n("555") == {"views": None, "likes": 12, "comments": 3, "shares": None, "saves": None}; assert n("9_1") == {"views": None, "likes": 8, "comments": 1, "shares": 2, "saves": None}

def test_what_the_apps_answers_mean(wire):
    say = lambda p: pytest.raises(X.Refused, X.ask, "GET", f"{X.GRAPH}/{p}").value  # noqa: E731
    assert say("old").relink and say("many").again and say("down").again and not say("down").relink
    with pytest.raises(X.Refused): X.ask("GET", "https://example.com/x")

def test_a_hidden_comment_there_can_be_shown_again(client, people, admin, on, wire):
    r = people["usr_riya"]; on |= set(CROSS); _keys(client, admin, "youtube"); wire.held = {"y9"}      # y9: held by the other app itself
    from app import cross_post as P
    with SessionLocal() as db: db.add(M.KV(ns="crossLink", key="usr_riya:youtube", value={"token": encrypt(json.dumps({"token": "T", "until": 9_999_999_999})), "to": encrypt(json.dumps({"id": "UC1", "name": "Riya"})), "name": "Riya", "at": 1})); db.add(M.KV(ns="crossJob", key=f"b1:youtube:{P._mark('youtube', 'UC1')}", value={"by": "usr_riya", "state": "sent", "id": "vid1", "at": 1})); db.commit()
    box = lambda: {x["id"]: x["hidden"] for x in client.get("/me/cross/inbox", headers=r).json()["items"]}; ask = lambda hide: client.post("/me/cross/inbox/hide", headers=r, json={"svc": "youtube", "id": "y1", "postId": "b1", "hide": hide, "sure": True})  # noqa: E731
    assert box() == {"y1": False, "y2": False}; assert ask(True).json() == {"hidden": True} and wire.held == {"y1", "y9"} and box() == {"y1": True, "y2": False}; assert ask(False).json() == {"hidden": False} and box() == {"y1": False, "y2": False}

def test_mentions(client, people, admin, on, net):
    r = people["usr_riya"]; on |= set(CROSS); _keys(client, admin, "instagram"); assert client.get("/me/cross/mentions", headers=r).json()["items"] == []; _link_ig(client, r, net)
    net.say = {"/ig1/tags": {"data": [{"id": "t1", "username": "bala", "caption": "Best sarees @riyashop", "timestamp": "2026-12-26T10:00:00+0000", "permalink": "javascript:alert(1)"}]}}; i = client.get("/me/cross/mentions", headers=r).json()["items"]; assert i[0]["by"] == "@bala" and i[0]["url"] is None
    net.say = {"/ig1/tags": X.Refused("not allowed yet")}; assert client.get("/me/cross/mentions", headers=r).json()["notRead"][0]["why"] == "not allowed yet"

def test_admin_sees_what_each_part_waits_for(client, admin, riya):
    d = client.get("/admin/cross/more", headers=admin).json(); assert [p["key"] for p in d["parts"]] == CROSS; ig = next(a for a in d["parts"][1]["apps"] if a["id"] == "instagram"); assert ig["keys"] is False and ig["right"] == "instagram_manage_insights"


# ---------------------------------------------------------------- ads
def _pic(client, h, size=(800, 800), colour="white"):
    b = io.BytesIO(); Image.new("RGB", size, colour).save(b, "PNG"); r = client.post("/media", files={"file": ("a.png", b.getvalue(), "image/png")}, headers=h); assert r.status_code == 200, r.text; return r.json()["id"]

def _ad(client, h, cp, mid, title="Dosa today"): r = client.post(f"/business/campaigns/{cp['id']}/creatives", headers=h, json={"format": "image", "title": title, "media": [{"mediaId": mid}], "url": "https://dosa.example.in"}); assert r.status_code == 200, r.text; return r.json()

def test_pictures_of_ads(client, admin, riya, sw, monkeypatch):
    _, cp = setup(client, admin, riya); go_live(client, admin, riya, cp); monkeypatch.setattr(read_text, "words", lambda p: "GUARANTEED RETURNS now"); send = lambda c: client.post(f"/business/creatives/{c['id']}/submit", headers=riya)  # noqa: E731
    r = send(_ad(client, riya, cp, _pic(client, riya))); assert r.status_code == 200 and not r.json()["safety"]["flags"]      # off: as before
    sw("adsPictureArea"); r = send(_ad(client, riya, cp, _pic(client, riya))); assert r.status_code == 400 and "in picture 1" in r.json()["detail"]
    monkeypatch.setattr(read_text, "words", lambda p: None); f = [x["code"] for x in send(_ad(client, riya, cp, _pic(client, riya, (1500, 300), "black"))).json()["safety"]["flags"]]; assert f == ["picture_small", "picture_shape", "picture_dark", "picture_not_read"]
    monkeypatch.setattr(read_text, "words", lambda p: "Masala dosa"); assert send(_ad(client, riya, cp, _pic(client, riya))).json()["safety"]["flags"] == []

def test_area_rules(client, admin, riya, sw):
    put = lambda *areas, **k: client.put("/admin/ads/place-rules", headers=admin, json={"areas": list(areas), "readWords": False, "reason": "test rules", **k})  # noqa: E731
    assert put({"states": ["TN"], "why": "a reason"}).status_code == 422 and put({"words": ["dosa"], "states": ["XX"], "why": "a reason"}).status_code == 422 and put({"category": "nothing", "states": ["TN"], "why": "a reason"}).status_code == 422
    assert put({"words": ["dosa"], "states": ["GJ"], "level": "block", "why": "Our own rule"}).status_code == 200; sw("adsPictureArea")
    cr = types.SimpleNamespace(media=[], safety={}); lists = {"blockedTerms": [], "reviewTerms": []}; run = lambda t, text="Dosa here": [(x["level"], x["code"]) for x in AP.flags(db, cr, types.SimpleNamespace(targeting=t), text, lists)]  # noqa: E731
    with SessionLocal() as db:
        assert run({}) == [("block", "area_rule")] and run({"zone": {"excludeStates": ["GJ"]}}) == [] and run({"zone": {"states": ["TN"]}}) == [] and run({"cities": ["Surat"]}) == [("review", "area_rule")] and run({}, "Idli, dosage") == []
        assert run({"zone": {"states": ["TN"]}}, "Now in Kerala") == [("review", "area_mismatch")] and run({"zone": {"states": ["KL"]}}, "Now in Kerala") == []
    sw("adsPictureArea", to=False)
    with SessionLocal() as db: assert run({}) == []

def test_a_picture_nobody_looked_at_is_said(client, admin, riya, sw, monkeypatch):
    """The easy ad looks at its picture too; and an ad without a reading never counts as read."""
    from tests.test_shop_ads_attack import EASY
    monkeypatch.setattr(read_text, "words", lambda p: "GUARANTEED RETURNS now"); setup(client, admin, riya); sw("adsEasy", "adsPictureArea"); url = lambda: f"/media/{_pic(client, riya)}.png"  # noqa: E731
    easy = lambda **k: client.post("/business/ads/easy", headers=riya, json={**EASY, "url": "https://dosa.example.in", **k}); n = lambda: len(client.get("/business/campaigns", headers=riya).json())  # noqa: E731
    was = n(); r = easy(photo=url()); assert r.status_code == 400 and "in picture 1" in r.json()["detail"] and n() == was      # nothing was made
    monkeypatch.setattr(read_text, "words", lambda p: "Masala dosa"); r = easy(photo=url(), key="easy-pic-01"); assert r.status_code == 200, r.text; got = client.get(f"/business/campaigns/{r.json()['campaign']['id']}/creatives", headers=riya).json()["creatives"][0]; assert got["safety"]["flags"] == [] and got["status"] == "pending"
    monkeypatch.setattr(AP, "look", lambda db, media: {}); r = easy(photo=url()); got = client.get(f"/business/campaigns/{r.json()['campaign']['id']}/creatives", headers=riya).json()["creatives"][0]; assert [f["code"] for f in got["safety"]["flags"]] == ["picture_not_read"]

def test_areas_are_asked_again_when_the_campaign_is_sent(client, admin, riya, sw):
    """Approved for Tamil Nadu, then Gujarat is added to the draft: the rule is asked again, and staff see what to look at."""
    _, cp = setup(client, admin, riya); cid = cp["id"]; sw("adsPictureArea"); rule = lambda level: client.put("/admin/ads/place-rules", headers=admin, json={"areas": [{"words": ["dosa"], "states": ["GJ"], "level": level, "why": "Our own rule"}], "readWords": False, "reason": "test rules"})  # noqa: E731
    zone = lambda *s: [setattr(db.get(__import__("app.models_ads", fromlist=["Campaign"]).Campaign, cid), "targeting", {"zone": {"states": list(s)}}) or db.commit() for db in [SessionLocal()]]  # noqa: E731
    rule("block"); zone("TN"); cr = _ad(client, riya, cp, _pic(client, riya)); assert client.post(f"/business/creatives/{cr['id']}/submit", headers=riya).status_code == 200 and client.post(f"/admin/ads/creatives/{cr['id']}/review", headers=admin, json={"action": "approve"}).status_code == 200
    zone("TN", "GJ"); go = lambda: client.post(f"/business/campaigns/{cid}/submit", headers=riya); r = go(); assert r.status_code == 400 and "Gujarat" in r.json()["detail"]  # noqa: E731
    rule("review"); assert go().status_code == 200; q = next(c for c in client.get("/admin/ad-review/queue", headers=admin).json() if c["id"] == cid); assert "Gujarat" in q["look"][0]
    rule("block"); yes = lambda: client.post(f"/admin/campaigns/{cid}/review", headers=admin, json={"action": "approve"}); assert yes().status_code == 400; rule("review"); assert yes().status_code == 200  # noqa: E731

def test_lines_by_raji_are_not_held_by_an_area(client, admin, sw):
    from app import raji_ads as RA
    client.put("/admin/ads/place-rules", headers=admin, json={"areas": [{"words": ["dosa"], "states": ["GJ"], "level": "block", "why": "Our own rule"}], "readWords": False, "reason": "test rules"}); sw("adsPictureArea")
    with SessionLocal() as db: assert RA.refused_word(db, "Hot dosa in Kerala", "Hot dosa in Kerala") is None and RA.refused_word(db, "Hot dosa") is None

def test_report_as_pdf(client, admin, riya, sw):
    _, cp = setup(client, admin, riya); u = f"/business/campaigns/{cp['id']}/report.pdf"; other = login(client, "u4@demo.vibeloop.app"); assert client.get(u, headers=riya).status_code == 404; sw("adsReportPdf")
    r = client.get(u, headers=riya); assert r.status_code == 200 and r.content[:5] == b"%PDF-" and r.headers["content-type"] == "application/pdf" and client.get(u, headers=other).status_code in (403, 404)
    assert client.get(f"/admin/campaigns/{cp['id']}/report.pdf", headers=admin).content[:5] == b"%PDF-" and client.get(f"/admin/campaigns/{cp['id']}/report.pdf", headers=riya).status_code == 403
    from app import biz_access as BA
    assert BA.need_for("GET", u) == "reports.export"

def test_pdf_with_numbers_and_odd_words():
    from app import campaign_reports as CR
    d = {"day": "2026-12-26", "impressions": 10, "clicks": 1, "views": 0, "completions": 0, "spend": 1250}
    r = {"id": "c1", "name": "<b>Dosa</b> & \x07 தோசை", "reach": None, "impressions": 10, "clicks": 1, "ctr": .1, "views": 0, "completions": 0, "refunded": 0, "invalid": {"total": 2}, "byDay": [d], "breakdowns": {"state": [{"key": "Tamil Nadu", "viewers": 9}]}, "breakdownNote": "n", "metricsNote": "m"}
    assert CR.to_pdf(r)[:5] == b"%PDF-" and CR.to_pdf({**r, "pricing": "free", "byDay": [], "reach": "fewer than 10"})[:5] == b"%PDF-"

def test_outside_draft_never_sends(client, admin, riya, sw, monkeypatch):
    import httpx
    _, cp = setup(client, admin, riya); u = f"/business/campaigns/{cp['id']}/outside-draft"; get = lambda to="google", h=riya: client.get(u, headers=h, params={"to": to})  # noqa: E731
    assert get().status_code == 404; sw("adsOutsideDraft"); assert get("other").status_code == 422 and get(h=login(client, "u4@demo.vibeloop.app")).status_code in (403, 404)
    d = get().json(); assert d["ready"] is False and d["sending"] is False and any("yes" in w for w in d["waits"])      # no ad yet
    _ad(client, riya, cp, _pic(client, riya), "A headline that is longer than thirty letters")
    for f in ("post", "get", "request", "stream"): monkeypatch.setattr(httpx, f, lambda *a, **k: 1 / 0)
    d = get().json(); assert any(not c["ok"] and "at most 30 letters" in c["say"] for c in d["checks"]) and next(f for f in d["fields"] if f["name"] == "Begins as")["value"] == "Paused"
    for to in AO.PLACES: assert get(to).json()["sending"] is False
    s = client.get("/admin/ads/outside", headers=admin).json(); assert [x["id"] for x in s["drafts"]] == ["meta", "google", "work"] and s["sending"] is False
    assert not [r.path for r in __import__("app.main", fromlist=["app"]).app.routes if "outside-draft" in getattr(r, "path", "") and r.methods - {"GET", "HEAD"}]


# ---------------------------------------------------------------- the business's own customer list
def _lead(data, i="lead_1", adv=None, who="u1", **k):
    from app.routes_ad_creatives import AdLead
    with SessionLocal() as db: db.add(AdLead(id=i, creative_id="cr_" + i, campaign_id="c", advertiser_id=adv, user_id=who, data=encrypt(json.dumps(data)), consent=k.get("consent", True))); db.commit(); LL.enqueue(db, adv, i, k.get("seen", True)); db.commit()
def _q():
    with SessionLocal() as db: return [r.value for r in db.scalars(select(M.KV).where(M.KV.ns == LL.QNS))]
def _due(code, now=None):
    got = []
    def post(url, head, body):
        got.append((url, head, json.loads(body)))
        if isinstance(code, Exception): raise code
        return code
    with SessionLocal() as db: n = LL.send_due(db, post=post, now=now)
    return n, got

def test_leads_go_to_the_businesss_own_list(client, admin, riya, sw):
    a, _ = setup(client, admin, riya); u = "/business/list-app"; put = lambda h=riya, **k: client.put(u, headers=h, json=k)  # noqa: E731
    sw("leadListLink"); assert client.get(u, headers=riya).json()["state"] == "Needs a key" and put(on=True).status_code == 409 and put(on=True, key="short").status_code == 422 and put(on=True, key="pat-na1-very-secret-1234").status_code == 409      # not without the yes
    r = put(on=True, key="pat-na1-very-secret-1234", agree=True); assert r.status_code == 200 and r.json()["hint"] == "1234" and "very-secret" not in r.text; assert put(h=login(client, "u4@demo.vibeloop.app"), on=False).status_code in (403, 404)
    with SessionLocal() as db: assert "very-secret" not in json.dumps(db.get(M.KV, (LL.NS, a["id"])).value)
    _lead({"name": "Asha", "phone": "9876543210", "email": "asha@example.test", "city": "Salem"}, adv=a["id"]); assert "Asha" not in json.dumps(_q())
    n, got = _due(201); assert n == 1 and got[0][0].endswith("/contacts/batch/upsert") and got[0][1]["Authorization"] == "Bearer pat-na1-very-secret-1234" and got[0][2]["inputs"][0]["properties"] == {"email": "asha@example.test", "firstname": "Asha", "phone": "9876543210", "city": "Salem"} and _q() == []
    d = client.get(u, headers=riya).json(); assert d["sent"] == 1 and d["state"] == "Works" and "asha" not in json.dumps(d).lower()
    _lead({"name": "Bala", "phone": "9876543211"}, "lead_2", a["id"]); n, got = _due(TimeoutError()); assert n == 0 and got[0][0].endswith("/contacts") and _q() == []      # may be there already: not a second time
    _lead({"email": "c@example.test"}, "lead_3", a["id"]); assert _due(500)[0] == 0 and _q()[0]["tries"] == 1 and _due(201) == (0, [])      # waits
    with SessionLocal() as db:
        from app.routes_ad_creatives import AdLead
        db.delete(db.get(AdLead, "lead_3")); db.commit()
    assert _due(201, now=_q()[0]["next"] + 1) == (0, []) and _q() == []      # deleted meanwhile: never sent
    _lead({"email": "d@example.test"}, "lead_4", a["id"]); _due(401); d = client.get(u, headers=riya).json(); assert d["on"] is False and "refused the key" in d["log"][0]["say"]; _lead({"email": "e@example.test"}, "lead_5", a["id"]); assert _q() == []
    client.delete(u, headers=riya); assert client.get(u, headers=riya).json()["hasKey"] is False

def test_list_switched_off_sends_nothing(client, admin, riya, sw):
    a, _ = setup(client, admin, riya); sw("leadListLink"); client.put("/business/list-app", headers=riya, json={"on": True, "key": "pat-na1-very-secret-1234", "agree": True}); _lead({"email": "a@example.test"}, adv=a["id"]); assert len(_q()) == 1; sw("leadListLink", to=False); assert _due(201) == (0, []) and _q() == []

def _listed(client, admin, riya, sw): a, cp = setup(client, admin, riya); sw("leadListLink"); assert client.put("/business/list-app", headers=riya, json={"on": True, "key": "pat-na1-very-secret-1234", "agree": True}).status_code == 200; return a, cp

def test_nothing_goes_out_for_a_stopped_business(client, admin, riya, sw):
    from app.enterprise_models import EntCompany
    from app.models_ads import Advertiser
    a, _ = _listed(client, admin, riya, sw); i = 0
    def state(adv="verified", ent="on"):
        with SessionLocal() as db: db.get(Advertiser, a["id"]).status = adv; db.merge(EntCompany(id=a["id"], status=ent)); db.commit()
    for how in ({"adv": "suspended"}, {"adv": "rejected"}, {"ent": "frozen"}, {"ent": "closed"}):
        i += 1; state(); _lead({"email": "a@example.test"}, f"lead_{i}", a["id"]); assert len(_q()) == 1; state(**how); assert _due(201) == (0, []) and _q() == []      # stopped while it waited
        _lead({"email": "a@example.test"}, f"lead_{i}b", a["id"]); assert _q() == []
    state(); assert client.get("/business/list-app", headers=riya).json()["log"][0]["say"] == "Not sent: the business is stopped"

def test_without_an_email_nobody_is_added_twice(client, admin, riya, sw):
    a, _ = _listed(client, admin, riya, sw)
    for i, code in enumerate((408, 500, 502, 503, 504, TimeoutError())): _lead({"name": "Bala", "phone": "9876543211"}, f"lead_{i}", a["id"]); assert _due(code)[0] == 0 and _q() == [], code
    _lead({"name": "Bala"}, "lead_9", a["id"]); assert _due(429)[0] == 0; w = _q()[0]; assert w["tries"] == 1 and "began" not in w and _due(201, now=w["next"] + 1)[0] == 1      # refused for now: surely not there, so it may go again
    def dies(*x): raise SystemExit
    for i, (d, again) in enumerate((({"name": "Bala"}, 0), ({"name": "Bala", "email": "b@example.test"}, 1))):      # the worker dies after the call and before it wrote anything
        _lead(d, f"lead_d{i}", a["id"])
        with SessionLocal() as db, pytest.raises(SystemExit): LL.send_due(db, post=dies)
        assert len(_due(201, now=_q()[0]["next"] + 1)[1]) == again and _q() == []

def test_only_people_who_were_told(client, admin, riya, sw):
    """The form says that the details go to a list at another company, and only answers from such a form go there."""
    a, cp = setup(client, admin, riya); go_live(client, admin, riya, cp)
    lf = client.post(f"/business/campaigns/{cp['id']}/creatives", headers=riya, json={"format": "lead_form", "title": "Catering quote", "cta": "Sign up", "media": [{"mediaId": _pic(client, riya)}], "leadForm": {"fields": ["name", "phone"], "privacyUrl": "https://dosa.in/privacy"}}).json()
    client.post(f"/business/creatives/{lf['id']}/submit", headers=riya); client.post(f"/admin/ads/creatives/{lf['id']}/review", json={"action": "approve"}, headers=admin)
    def ad(who):
        h = login(client, f"{who}@demo.vibeloop.app"); s = client.get("/ads/slot?place=feed", headers=h).json()["ad"]; client.post(f"/ads/campaigns/{cp['id']}/event", json={"type": "impression", "token": s["token"]}, headers=h); return h, s["creative"]["leadForm"]
    send = lambda h, **k: client.post(f"/ads/creatives/{lf['id']}/lead", headers=h, json={"fields": {"name": "Asha", "phone": "9876543210"}, "consent": True, **k}).json()["submitted"]  # noqa: E731
    h, f = ad("u5"); assert "toList" not in f; sw("leadListLink"); client.put("/business/list-app", headers=riya, json={"on": True, "key": "pat-na1-very-secret-1234", "agree": True}); assert send(h) and _q() == []      # an older form: not told
    h, f = ad("u4"); assert f["toList"] is True and send(h, listSeen=True) and len(_q()) == 1
    client.put("/business/list-app", headers=riya, json={"on": False}); h, f = ad("u6"); assert "toList" not in f and send(h, listSeen=True) and len(_q()) == 1

def test_an_admin_of_the_business_is_not_its_owner(client, admin, riya, sw):
    a, _ = _listed(client, admin, riya, sw); h = login(client, "u4@demo.vibeloop.app")
    with SessionLocal() as db: db.merge(M.KV(ns="org_seat", key="u4", value={"orgId": a["id"]})); db.merge(M.KV(ns="org", key=a["id"], value={"members": {"u4": {"role": "admin"}}})); db.commit()
    assert client.put("/business/list-app", headers=h, json={"on": False}).status_code == 403 and client.delete("/business/list-app", headers=h).status_code == 403 and client.get("/business/list-app", headers=riya).json()["on"] is True

def test_list_is_for_the_owner_only():
    from app import biz_access as BA
    assert next(p for ms, rx, p in BA.RULES if "PUT" in ms and rx.match("/business/list-app")) == "leads.export" and "leads.export" in BA.STEP_UP


# ---------------------------------------------------------------- papers
def test_cells_of_a_bill_and_a_form():
    from datetime import datetime
    now = datetime(2026, 12, 26, tzinfo=RP.IST); b = RP.bill_row("Sri Murugan Stores\nTAX INVOICE\nInvoice No: SM/2026-114\nDate: 05/12/2026\nGSTIN 33ABCDE1234F1Z5\nGrand total Rs. 1,240.50\nDue date: 30/12/2026", now)
    assert (b["From"], b["Bill number"], b["Bill day"], b["Last day"], b["Amount"], b["GST number"]) == ("Sri Murugan Stores", "SM/2026-114", "2026-12-05", "2026-12-30", "1240.50", "33ABCDE1234F1Z5"); assert not any(RP.bill_row("", now).values())
    assert RP.form_row("Name: Ravi\nTown : Salem\nname: Again\n10:30\nEmpty:") == {"Name": "Ravi", "Town": "Salem"}

@pytest.mark.parametrize("text,paise", [("Sub total 900.00\nCGST 81.00\nGrand total 1,062.00", 106200), ("Total items: 3\nTotal Rs 1,240.50", 124050), ("Amount Rs 200.5", 20050), ("Total 900\nNet amount Rs. 950", 95000), ("Amount payable Rs. 1,240/-", 124000), ("Grand total 1062.00\nNet payable 1000.00", None),
    ("Total 3 1240.50", None), ("Amount due ₹ 840 by 12/08/2026\nAmount payable after 12/08/2026 Rs 870", 84000), ("Total units consumed 340\nBill amount: 2,310.00", 231000), ("Total qty 12", None), ("Total tax 90\nTotal 590.00", 59000), ("Total 12.05.2026", None), ("Grand total (incl. GST) Rs 1180.00", 118000)])
def test_the_amount_is_clear_or_empty(text, paise): assert RP.money(text.lower()) == paise

def test_no_photo_stays_when_the_day_is_full(client, riya, sw, monkeypatch):
    from app import render
    from app.rji_extra import DEFAULTS
    def photo(): b = io.BytesIO(); Image.new("RGB", (400, 600), "white").save(b, "JPEG"); return client.post("/media", headers=riya, files={"file": ("a.jpg", b.getvalue(), "image/jpeg")}).json()["url"]
    def there(u):
        with SessionLocal() as db: return db.get(M.MediaFile, u.split("/")[-1].split(".")[0]) is not None
    row = lambda u: client.post("/raji/papers/row", headers=riya, json={"url": u, "what": "bill"}); left = lambda: client.get("/raji/papers/left", headers=riya)  # noqa: E731
    sw("rji", "rjiScheduling", "rajiPaper"); assert left().status_code == 404; sw("papersTable"); monkeypatch.setitem(DEFAULTS, "papersPerDay", 1); monkeypatch.setattr(read_text, "words", lambda p: "Ravi Stores\nTotal 560"); assert left().json() == {"left": 1}
    old = render.path_of; monkeypatch.setattr(render, "path_of", lambda u: None); u = photo(); assert row(u).status_code == 409 and not there(u); monkeypatch.setattr(render, "path_of", old)
    assert row(photo()).json()["left"] == 0 and left().json() == {"left": 0}; u = photo(); assert there(u) and row(u).status_code == 429 and not there(u)

def test_papers_to_a_table(client, riya, sw, monkeypatch):
    def photo():
        b = io.BytesIO(); Image.new("RGB", (400, 600), "white").save(b, "JPEG"); return client.post("/media", headers=riya, files={"file": ("a.jpg", b.getvalue(), "image/jpeg")}).json()["url"]
    url = photo(); row = lambda u=url, h=riya, what="bill": client.post("/raji/papers/row", headers=h, json={"url": u, "what": what})  # noqa: E731
    sw("rji", "rjiScheduling", "rajiPaper"); assert row().status_code == 404; sw("papersTable"); monkeypatch.setattr(read_text, "words", lambda p: "Ravi Stores\nTotal 560"); assert row(h=login(client, "u1@demo.vibeloop.app")).status_code == 404
    d = row().json(); assert d["columns"] == list(RP.BILL) and "560.00" in d["cells"] and row().status_code == 404      # the photo is gone
    monkeypatch.setattr(read_text, "words", lambda p: ""); assert row(photo()).json()["read"] is False; monkeypatch.setattr(read_text, "words", lambda p: None); assert row(photo()).status_code == 503
    put = lambda h=riya, **k: client.post("/raji/papers/file", headers=h, json={"columns": ["From", "=cmd()"], "rows": [["=1+1", "560.00"], ["+91", "12"]], "checked": True, **k})  # noqa: E731
    assert put(checked=False).status_code == 409 and put(rows=[["one"]]).status_code == 422 and put(rows=[["", " "]]).status_code == 422 and put(rows=[]).status_code == 422
    r = put().json(); z = zipfile.ZipFile(io.BytesIO(base64.b64decode(r["file"]))); xml = "".join(z.read(n).decode() for n in z.namelist() if n.endswith(".xml")); assert r["ext"] == "xlsx" and "<f>" not in xml and "560" in xml
    c = list(csv.reader(io.StringIO(base64.b64decode(put(**{"as": "csv"}).json()["file"]).decode("utf-8-sig")))); assert not any(v.startswith(("=", "+", "@")) for line in c for v in line); sw("papersTable", to=False); assert put().status_code == 404


# ---------------------------------------------------------------- places for our own machines
def _wav():
    b = io.BytesIO()
    with wave.open(b, "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(b"\0\0" * 1600)
    return b.getvalue()
class R:
    def __init__(self, j=None, raw=b"", code=200): self.j, self.raw, self.status_code = j, raw, code
    def json(self): return self.j
    def raise_for_status(self): pass
    def iter_bytes(self): yield self.raw
    def __enter__(self): return self
    def __exit__(self, *a): return False

def _fill(client, admin, monkeypatch, kind, langs):
    monkeypatch.setattr(OP.httpx, "get", lambda u, **k: R([{"code": c} for c in langs])); assert client.put(f"/admin/places/{kind}", headers=admin, json={"url": "http://voices:9000/"}).status_code == 200; return client.post(f"/admin/places/{kind}/check", headers=admin).json()

def test_only_our_own_machines(client, admin):
    for bad in ("https://voices.example.com", "http://8.8.8.8", "http://169.254.169.254", "http://0.0.0.0", "http://[fd00:ec2::254]", "http://[::ffff:169.254.169.254]", "http://instance-data", "ftp://box", "http://u:p@box"): assert client.put("/admin/places/speak", headers=admin, json={"url": bad}).status_code == 422, bad
    assert client.post("/admin/places/speak/check", headers=admin).status_code == 409 and client.put("/admin/places/other", headers=admin, json={"url": ""}).status_code == 422
    p = client.get("/admin/places", headers=admin).json()["places"]; assert [x["id"] for x in p] == ["listen", "speak", "voice", "translate"] and all(x["state"] == "Waits" and x["waits"] and x["licence"] and x["source"].startswith("https://") for x in p)

def test_a_place_counts_only_after_an_answer(client, admin, riya, sw, monkeypatch):
    monkeypatch.delenv("LIBRETRANSLATE_URL", raising=False); sw("translation", "translateIndian"); d = _fill(client, admin, monkeypatch, "translate", []); assert d["answered"] is False and local_ai.lt_url() is None
    _fill(client, admin, monkeypatch, "translate", ["en", "ta", "brx", "xx"]); assert local_ai.lt_url("brx") == "http://voices:9000" and local_ai.lt_url("ml") is None
    monkeypatch.setattr(local_ai.httpx, "post", lambda u, **k: R({"translatedText": "x", "detectedLanguage": {"language": "en"}})); assert client.post("/translate", headers=riya, json={"text": "Hi", "target": "brx"}).json()["text"] == "x"
    sw("translateIndian", to=False); OP.forget(); assert local_ai.lt_url("brx") is None      # switched off: as before
    client.put("/admin/places/translate", headers=admin, json={"url": ""}); assert next(x for x in client.get("/admin/places", headers=admin).json()["places"] if x["id"] == "translate")["langs"] == []

def test_translation_falls_back(client, admin, riya, sw, monkeypatch):
    """A place that is down, or that lacks the language of the text, never takes away what worked before."""
    monkeypatch.setenv("LIBRETRANSLATE_URL", "http://old:5000"); sw("translation", "translateIndian"); _fill(client, admin, monkeypatch, "translate", ["en", "ta"]); asked = []; new = [R({"translatedText": "new"})]
    monkeypatch.setattr(local_ai.httpx, "post", lambda u, **k: asked.append(u.split("/")[2]) or (new[0] if "voices" in u else R({"translatedText": "old"}))); tr = lambda **k: local_ai.translate_text("Hi", "ta", **k)["text"]  # noqa: E731
    assert tr() == "new" and tr(source="en") == "new" and tr(source="hi") == "old" and asked == ["voices:9000", "voices:9000", "old:5000"]
    for code in (400, 503): new[0] = R(code=code); new[0].raise_for_status = lambda: 1 / 0; assert tr(source="en") == "old"

def test_a_voice_where_there_was_none(client, admin, riya, sw, monkeypatch):
    monkeypatch.delenv("PIPER_VOICES", raising=False); sw("speechOutput"); say = lambda lang: client.post("/speech/say", headers=riya, json={"text": "Hello", "lang": lang})  # noqa: E731
    assert say("mai").status_code == 503; sw("voiceIndian"); _fill(client, admin, monkeypatch, "speak", ["mai"]); monkeypatch.setattr(OP.httpx, "stream", lambda *a, **k: R(raw=_wav())); assert say("mai").status_code == 200 and say("ta").status_code == 503
    assert "mai" in client.get("/speech/capabilities").json()["voices"]; monkeypatch.setattr(OP.httpx, "stream", lambda *a, **k: R(raw=b"<html>")); assert say("mai").status_code == 503

def test_listening(client, admin, sw, monkeypatch):
    sw("speechIndian"); assert not OP.hears("or", True); _fill(client, admin, monkeypatch, "listen", ["or", "ta"]); assert OP.hears("or", True) and not OP.hears("ta", True) and OP.hears("ta", False) and not OP.hears("auto", False) and not OP.hears(None, False)
    f = "/tmp/vl15biz.wav"; open(f, "wb").write(_wav()); monkeypatch.setattr(OP.httpx, "post", lambda u, **k: R({"segments": [{"text": " namaskar ", "from": 0, "to": 900}, {"text": "", "from": "x"}]}))
    from app.captions import parse_whisper_json
    assert parse_whisper_json(OP.listen(f, "or"))[0]["text"] == "namaskar"; monkeypatch.setattr(OP.httpx, "post", lambda u, **k: R({"no": 1}))
    with pytest.raises(ValueError): OP.listen(f, "or")
    __import__("os").remove(f)

def test_captions_from_the_place(client, admin, people, sw, monkeypatch, tmp_path):
    from app import captions as CP, render
    f = tmp_path / "v.mp4"; f.write_bytes(b"x"); monkeypatch.setattr(render, "path_of", lambda u: str(f)); monkeypatch.setattr(render, "release", lambda p: None); monkeypatch.setattr(render, "FFMPEG", "ffmpeg"); monkeypatch.setattr(CP, "capable", lambda: False)
    monkeypatch.setattr(CP.subprocess, "run", lambda cmd, **k: open(cmd[-1], "wb").write(_wav())); _post("cap1", media_url="/media/a.mp4", media_kind="video", lang="or"); r = people["usr_riya"]; sw("autoCaptions"); go = lambda: client.post("/posts/cap1/captions/auto", headers=r).json()["status"]  # noqa: E731
    assert go() == "unavailable"; sw("speechIndian"); _fill(client, admin, monkeypatch, "listen", ["or"]); assert go() == "queued" and client.get("/posts/cap1/captions", headers=r).json()["available"]
    monkeypatch.setattr(OP.httpx, "post", lambda u, **k: R({"segments": [{"text": "namaskar", "from": 0, "to": 900}]})); assert CP.run_pending() == 1; assert client.get("/posts/cap1/captions", headers=r).json()["captions"][0]["text"] == "namaskar"

def test_own_voice_only_after_the_persons_yes(client, admin, riya, sw, monkeypatch, tmp_path):
    from app import render, rji_studio as S
    sw("voiceOwnPlace"); _fill(client, admin, monkeypatch, "voice", ["ta"]); f = tmp_path / "s.wav"; f.write_bytes(_wav()); monkeypatch.setattr(render, "path_of", lambda u: str(f)); seen = []; out = str(tmp_path / "o.wav")
    monkeypatch.setattr(OP.httpx, "stream", lambda *a, **k: seen.append(k) or R(raw=_wav())); j = {"script": "Vanakkam", "lang": "ta"}
    with SessionLocal() as db:
        me = db.get(M.User, "usr_riya"); go = lambda: S._clone_wav(db, me, j, S.config(db), out); assert go() is None  # noqa: E731
        db.merge(M.KV(ns=S.NS, key="voicesample:usr_riya", value={"url": "/media/abc", "consent": "This is my own voice"})); db.commit(); assert go() is None and seen == []      # a sample alone is no yes
        db.merge(M.KV(ns=S.NS, key="voicesample:usr_riya", value={"url": "/media/abc", "cloneOk": True, "cloneConsent": "This is my own voice"})); db.commit(); assert go() == out and seen[0]["data"]["sampleText"] == "This is my own voice"
        j["lang"] = "ks"; assert go() is None      # a language the place doesn't know
