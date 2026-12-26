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
def _link_ig(client, h, net, page="pg", ig="ig1", name="riyashop", **q):
    s = client.get("/me/cross/instagram/start", headers=h, params=q); assert s.status_code == 200, s.text; url = s.json()["url"]; st = url.split("state=")[1].split("&")[0]
    net.say = {"/oauth/access_token": {"access_token": f"TOKEN-{page}", "expires_in": 5000000}, "/me/accounts": {"data": [{"id": page, "name": name, "access_token": f"PAGE-{page}", "instagram_business_account": {"id": ig, "username": name}}]}}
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

def test_report_as_pdf(client, admin, riya, sw):
    _, cp = setup(client, admin, riya); u = f"/business/campaigns/{cp['id']}/report.pdf"; other = login(client, "u4@demo.vibeloop.app"); assert client.get(u, headers=riya).status_code == 404; sw("adsReportPdf")
    r = client.get(u, headers=riya); assert r.status_code == 200 and r.content[:5] == b"%PDF-" and r.headers["content-type"] == "application/pdf" and client.get(u, headers=other).status_code in (403, 404)
    assert client.get(f"/admin/campaigns/{cp['id']}/report.pdf", headers=admin).content[:5] == b"%PDF-" and client.get(f"/admin/campaigns/{cp['id']}/report.pdf", headers=riya).status_code == 403
    from app import biz_access as BA
    assert BA.rule_for("GET", u) == "reports.export" if hasattr(BA, "rule_for") else True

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
    with SessionLocal() as db: db.add(AdLead(id=i, creative_id="cr_" + i, campaign_id="c", advertiser_id=adv, user_id=who, data=encrypt(json.dumps(data)), consent=k.get("consent", True))); db.commit(); LL.enqueue(db, adv, i); db.commit()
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

def test_list_is_for_the_owner_only():
    from app import biz_access as BA
    assert next(p for ms, rx, p in BA.RULES if "PUT" in ms and rx.match("/business/list-app")) == "leads.export" and "leads.export" in BA.STEP_UP


# ---------------------------------------------------------------- papers
def test_cells_of_a_bill_and_a_form():
    from datetime import datetime
    now = datetime(2026, 12, 26, tzinfo=RP.IST); b = RP.bill_row("Sri Murugan Stores\nTAX INVOICE\nInvoice No: SM/2026-114\nDate: 05/12/2026\nGSTIN 33ABCDE1234F1Z5\nGrand total Rs. 1,240.50\nDue date: 30/12/2026", now)
    assert (b["From"], b["Bill number"], b["Bill day"], b["Last day"], b["Amount"], b["GST number"]) == ("Sri Murugan Stores", "SM/2026-114", "2026-12-05", "2026-12-30", "1240.50", "33ABCDE1234F1Z5"); assert not any(RP.bill_row("", now).values())
    assert RP.form_row("Name: Ravi\nTown : Salem\nname: Again\n10:30\nEmpty:") == {"Name": "Ravi", "Town": "Salem"}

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
    for bad in ("https://voices.example.com", "http://8.8.8.8", "http://169.254.169.254", "http://0.0.0.0", "ftp://box", "http://u:p@box"): assert client.put("/admin/places/speak", headers=admin, json={"url": bad}).status_code == 422, bad
    assert client.post("/admin/places/speak/check", headers=admin).status_code == 409 and client.put("/admin/places/other", headers=admin, json={"url": ""}).status_code == 422
    p = client.get("/admin/places", headers=admin).json()["places"]; assert [x["id"] for x in p] == ["listen", "speak", "voice", "translate"] and all(x["state"] == "Waits" and x["waits"] and x["licence"] and x["source"].startswith("https://") for x in p)

def test_a_place_counts_only_after_an_answer(client, admin, riya, sw, monkeypatch):
    monkeypatch.delenv("LIBRETRANSLATE_URL", raising=False); sw("translation", "translateIndian"); d = _fill(client, admin, monkeypatch, "translate", []); assert d["answered"] is False and local_ai.lt_url() is None
    _fill(client, admin, monkeypatch, "translate", ["en", "ta", "brx", "xx"]); assert local_ai.lt_url("brx") == "http://voices:9000" and local_ai.lt_url("ml") is None
    monkeypatch.setattr(local_ai.httpx, "post", lambda u, **k: R({"translatedText": "x", "detectedLanguage": {"language": "en"}})); assert client.post("/translate", headers=riya, json={"text": "Hi", "target": "brx"}).json()["text"] == "x"
    sw("translateIndian", to=False); OP.forget(); assert local_ai.lt_url("brx") is None      # switched off: as before
    client.put("/admin/places/translate", headers=admin, json={"url": ""}); assert next(x for x in client.get("/admin/places", headers=admin).json()["places"] if x["id"] == "translate")["langs"] == []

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
