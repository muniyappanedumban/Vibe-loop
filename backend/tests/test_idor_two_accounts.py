"""Security sweep (vibeloop1, 1 Dec): A's object, B's request. Every id-taking route of these families answers as if the object weren't there (404, or 403
where the route always says so) and changes nothing. Ids are taken from A's own answers or rows, never guessed."""
import pytest
from app import models as M
from app.db import SessionLocal
from tests.conftest import login

B = "u1@demo.vibeloop.app"


def test_a_draft_is_its_owners_only(client, riya):
    b = login(client, B)
    assert client.put("/me/drafts/d_idor_1", json={"kind": "post", "body": {"text": "mine"}}, headers=riya).status_code == 200
    assert client.put("/me/drafts/d_idor_1", json={"kind": "post", "body": {"text": "taken"}, "force": True}, headers=b).status_code == 404
    assert client.delete("/me/drafts/d_idor_1", headers=b).status_code == 404
    assert "d_idor_1" not in str(client.get("/me/drafts", headers=b).json())
    items = client.get("/me/drafts", headers=riya).json()["items"]; assert [d["body"]["text"] for d in items if d["id"] == "d_idor_1"] == ["mine"]


@pytest.fixture()
def conv():
    with SessionLocal() as db:
        c = M.Conv(members=["usr_riya", "u2"], created_by="usr_riya", state={"usr_riya": {}, "u2": {}}); db.add(c); db.flush()
        db.add(M.ChatMsg(conv_id=c.id, sender="usr_riya", kind="text", text="only for u2")); db.commit(); return c.id
@pytest.mark.parametrize("method,path,body", [("GET", "/conv/{c}/messages", None), ("POST", "/conv/{c}/messages", {"text": "hi"}), ("POST", "/conv/{c}/read", {"upTo": "x"})])
def test_a_chat_is_its_members_only(client, conv, method, path, body):
    b = login(client, B); r = client.request(method, path.format(c=conv), headers=b, json=body)
    assert r.status_code in (403, 404) and "only for u2" not in r.text, (path, r.status_code, r.text[:120])
    with SessionLocal() as db:
        assert db.query(M.ChatMsg).filter_by(conv_id=conv).count() == 1
        ids = [m.id for m in db.query(M.ChatMsg).filter_by(conv_id=conv)]
        assert db.query(M.MessageReceipt).filter(M.MessageReceipt.user_id == "u1", M.MessageReceipt.message_id.in_(ids)).count() == 0      # no read mark in this chat either


# ---- lead forms: a business's form and its answers are its own ----
@pytest.mark.usefixtures("dated")
def test_a_lead_forms_answers_are_its_owners_only(client, admin, riya):
    from tests.test_lead_forms import person, setup
    f, code = setup(client, admin, riya)
    rid = client.post(f"/f/{code['web']}", json={"values": {"name": "Asha", "phone": "9876543210", "guests": "2"}, "consent": True}, headers=person("lf_idor_resp")).json()["id"]
    b = login(client, B); fid = f["id"]
    for m, p, body in (("GET", f"/lead-forms/{fid}/responses", None), ("GET", f"/lead-forms/{fid}/funnel", None), ("GET", f"/lead-forms/{fid}/export.csv", None),
                       ("PATCH", f"/lead-forms/{fid}/responses/{rid}", {"status": "contacted"}), ("DELETE", f"/lead-forms/{fid}/responses/{rid}", None),
                       ("POST", f"/lead-forms/{fid}/responses/{rid}/dispute", {"reason": "not a real person at all", "note": "not mine at all"}), ("POST", f"/lead-forms/{fid}/close", {}),
                       ("POST", f"/lead-forms/{fid}/placements", [{"kind": "web"}]), ("GET", f"/lead-forms/{fid}/invites", None)):
        r = client.request(m, p, headers=b, json=body); assert r.status_code in (403, 404) and "Asha" not in r.text and "9876543210" not in r.text, (m, p, r.status_code, r.text[:120])
    owner = client.get(f"/lead-forms/{fid}/responses", headers=riya).json(); assert "Asha" in str(owner)      # still there for its owner
    from app import routes_leadforms as LF
    with SessionLocal() as db:      # and nothing was changed before a refusal (vibeloop2 L1)
        assert db.get(LF.LeadResponse, rid).status == "new" and db.get(LF.LeadForm, fid).status == "active"
        assert db.query(M.KV).filter(M.KV.key.contains(rid)).count() == 0      # no dispute kept anywhere under its id


# ---- the assistant: a conversation is its person's only ----
def test_an_assistant_conversation_is_its_persons_only(client, riya, monkeypatch):
    from app import config
    from app.config_resolver import BASE
    monkeypatch.setitem(BASE["features"], "chatbot", True); monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)   # R44 item 10 master switch
    from app.assistant import settings
    with SessionLocal() as db: on = settings(db)["enabled"]
    if not on:
        with SessionLocal() as db: db.merge(M.KV(ns="config", key="assistant", value={"enabled": True})); db.commit()
    r = client.post("/assistant/conversations", json={"module": "glow"}, headers=riya)
    assert r.status_code == 200, f"the assistant's switch isn't where this case sets it (read assistant.settings): {r.text[:120]}"      # fails, never skips (L3)
    cid = r.json()["id"]; b = login(client, B)
    with SessionLocal() as db: before = dict(db.get(M.KV, ("assistantConv", cid)).value)
    for m, p, body in (("POST", f"/assistant/conversations/{cid}/messages", {"text": "hello"}), ("POST", f"/assistant/conversations/{cid}/handover", {}),
                       ("POST", f"/assistant/conversations/{cid}/feedback", {"helpful": False}), ("DELETE", f"/assistant/conversations/{cid}", None)):
        x = client.request(m, p, headers=b, json=body); assert x.status_code in (403, 404, 422) and x.status_code != 200, (m, p, x.status_code, x.text[:120])
    assert cid not in str(client.get("/assistant/conversations", headers=b).json())
    with SessionLocal() as db: assert db.get(M.KV, ("assistantConv", cid)).value == before      # still there, nothing appended and no feedback (L2)


# ---- business: a campaign, its money and its creatives are its advertiser's only ----
@pytest.mark.usefixtures("dated")
@pytest.mark.usefixtures("dated")      # buying ads is for known adults; the seed's people have no date of birth (as test_adworks)
def test_a_campaign_is_its_advertisers_only(client, admin, riya, monkeypatch):
    from tests import test_adworks as AW
    from app.providers import razorpay
    monkeypatch.setattr(razorpay, "create_link", lambda cfg, **k: {"ref": "pl_" + k["order_id"], "url": "https://rzp.example/" + k["order_id"]})
    AW.on(client, admin); AW.business(client, admin, riya); AW.fund(client, riya, 200000)
    c = AW.campaign(client, riya, AW.post(client, riya)); cid = c["id"]
    b = login(client, B); AW.business(client, admin, b)      # B is an advertiser too, with an account of their own
    before = client.get(f"/business/campaigns/{cid}/report", headers=riya).json()
    for m, p, body in (("GET", f"/business/campaigns/{cid}/report", None), ("GET", f"/business/campaigns/{cid}/report.csv", None), ("GET", f"/business/campaigns/{cid}/measurement", None),
                       ("GET", f"/business/campaigns/{cid}/audience", None), ("GET", f"/business/campaigns/{cid}/bid", None), ("PUT", f"/business/campaigns/{cid}/bid", {"bidType": "cpm", "bid": 1}),
                       ("PUT", f"/business/campaigns/{cid}", {"name": "taken"}), ("POST", f"/business/campaigns/{cid}/pause", {}), ("POST", f"/business/campaigns/{cid}/cancel", {}),
                       ("GET", f"/business/campaigns/{cid}/creatives", None), ("POST", f"/business/campaigns/{cid}/creatives", {"kind": "image", "headline": "x"})):
        r = client.request(m, p, headers=b, json=body); assert r.status_code in (403, 404, 422) and r.status_code != 200 and "Chai week" not in r.text, (m, p, r.status_code, r.text[:120])
    assert client.get(f"/business/campaigns/{cid}/report", headers=riya).json() == before      # nothing changed for its advertiser
    with SessionLocal() as db:
        from app import models_ads as A
        x = db.get(A.Campaign, cid); assert x.name == "Chai week" and x.status == c["status"]


# ---- group add-ons: every add-on route under a chat answers only that chat's members ----
def _conv_addon_routes():
    from fastapi.routing import APIRoute
    import app.main as main
    def walk(rs):
        for r in rs:
            if hasattr(r, "original_router"): yield from walk(r.original_router.routes)
            elif isinstance(r, APIRoute): yield r
    out = set()
    for r in walk(main.app.routes):
        if r.path.startswith("/addons/") and "/convs/{cid}" in r.path:
            for m in r.methods & {"GET", "DELETE"}: out.add((m, r.path))
    return sorted(out)


ADDON_ROUTES = _conv_addon_routes()


def test_the_sweep_finds_the_group_add_ons():
    assert len(ADDON_ROUTES) >= 40, len(ADDON_ROUTES)


@pytest.mark.parametrize("method,path", ADDON_ROUTES)
def test_a_group_add_on_is_its_chats_members_only(client, conv, method, path):
    b = login(client, B)
    url = path.replace("{cid}", conv).replace("{uid}", "usr_riya").replace("{card_id}", "card_x")
    r = client.request(method, url, headers=b)
    assert r.status_code in (403, 404), (method, url, r.status_code, r.text[:160])


def test_the_sweep_goes_red_when_an_add_on_skips_the_member_check(client, conv, monkeypatch):
    """Plant (vibeloop2): b16's membership helper made to skip the check — the same sweep request must then fail its 403/404 rule."""
    from app.addons import routes_addons_b16 as B16
    monkeypatch.setattr(B16, "conv_for", lambda db, cid, u: db.get(M.Conv, cid))
    r = client.get(f"/addons/b16/convs/{conv}/weather", headers=login(client, B))
    assert r.status_code not in (403, 404), r.status_code      # the sweep's assertion would be red here


# ---- media: an upload session is its owner's only (status, chunk, complete) ----
def test_an_upload_session_is_its_owners_only(client, riya):
    data = b"%PDF-1.4 private" * 10
    r = client.post("/uploads", headers=riya, json={"filename": "secret.pdf", "size": len(data), "mime": "application/pdf"}); assert r.status_code == 200, r.text
    sid = r.json()["uploadId"]; b = login(client, B)
    assert client.get(f"/uploads/{sid}", headers=b).status_code == 404
    oh = {**b, "content-type": "application/octet-stream"}
    assert client.put(f"/uploads/{sid}/chunk?offset=0", headers=oh, content=data).status_code == 404
    assert client.post(f"/uploads/{sid}/complete", headers=b).status_code == 404
    assert client.get(f"/uploads/{sid}", headers=riya).json()["received"] == 0        # nothing written by the other person
