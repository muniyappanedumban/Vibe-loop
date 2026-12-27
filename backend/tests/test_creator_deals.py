"""Rate card, quotations, agency role and "Creators like you" (RAJI platform rows M5, M10, M14). All OFF until switched on; no money moves."""
import pytest
from app import creator_peers as P, models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login
pytestmark = pytest.mark.usefixtures("dated")

ALL = ("brandEnquiries", "rateCard", "brandQuotes", "creatorTeams", "creatorAgency", "creatorPeers")
Q = {"lines": [{"what": "One video", "pricePaise": 500000}, {"what": "Two stories", "pricePaise": 150050}], "terms": "One round of changes"}


@pytest.fixture()
def on(monkeypatch):
    def go(*names):
        for n in names or ALL: monkeypatch.setitem(BASE["features"], n, True)
    return go

@pytest.fixture()
def brand(client): return login(client, "u4@demo.vibeloop.app")
@pytest.fixture()
def agent(client): return login(client, "u3@demo.vibeloop.app")

def _id(client, h): return client.get("/me", headers=h).json()["id"]
def _enquiry(client, riya, brand):
    client.put("/me/enquiry-form", headers=riya, json={"on": True, "note": ""})
    r = client.post(f"/users/{_id(client, riya)}/enquiries", headers=brand, json={"brand": "Chai Co", "email": "deals@chai.example.com", "budget": "10k_50k", "message": "We'd love a reel for our launch."}); assert r.status_code == 200, r.text
    return r.json()["id"]
def _quotes(client, h): return client.get("/me/quotes", headers=h).json()["items"]


def test_everything_is_off(client, riya, on):
    assert not any(BASE["features"][k] for k in ALL if k != "brandEnquiries"); on("brandEnquiries", "creatorTeams")
    for path in ("/me/rate-card", "/me/quotes", "/me/similar-creators", "/me/agency"): assert client.get(path, headers=riya).status_code == 404, path

def test_rate_card_shows_only_when_the_creator_says_so(client, riya, brand, on):
    on(); rid = _id(client, riya); client.put("/me/enquiry-form", headers=riya, json={"on": True, "note": ""}); see = lambda: client.get(f"/users/{rid}/enquiry-form", headers=brand).json()["rates"]
    assert see() is None and client.put("/me/rate-card", headers=riya, json={"on": True, "items": []}).status_code == 400
    card = {"on": False, "items": [{"what": "One video", "pricePaise": 500000}, {"what": "A live", "pricePaise": None}], "terms": ""}
    assert client.put("/me/rate-card", headers=riya, json=card).status_code == 200 and see() is None
    client.put("/me/rate-card", headers=riya, json={**card, "on": True}); assert [i["pricePaise"] for i in see()["items"]] == [500000, None]
    assert client.put("/me/rate-card", headers=riya, json={"on": True, "items": [{"what": "x y", "pricePaise": -5}]}).status_code == 422

def test_a_quotation_is_agreed_to_word_for_word(client, riya, brand, agent, on):
    on(); eid = _enquiry(client, riya, brand); assert client.post(f"/me/enquiries/{eid}/quote", headers=brand, json=Q).status_code == 404 and client.post(f"/me/enquiries/{eid}/quote", headers=agent, json=Q).status_code == 404
    q = client.post(f"/me/enquiries/{eid}/quote", headers=riya, json=Q); assert q.status_code == 200, q.text
    q = q.json(); assert q["totalPaise"] == 650050 and q["state"] == "sent" and client.get("/me/enquiries", headers=riya).json()[0]["status"] == "replied"
    got = _quotes(client, brand)[0]; assert got["mine"] is False and "₹6,500.50" in got["text"] and "One round of changes" in got["text"] and "does not hold" in got["text"] and got["fp"] == q["fp"]
    client.post(f"/me/enquiries/{eid}/quote", headers=riya, json={"lines": [{"what": "One video", "pricePaise": 900000}]})      # changed behind the brand's back
    say = lambda h, fp, yes=True: client.post(f"/me/quotes/{eid}/answer", headers=h, json={"agree": yes, "fp": fp})
    assert say(brand, got["fp"]).status_code == 409 and say(riya, got["fp"]).status_code == 404 and say(agent, got["fp"]).status_code == 404
    new = _quotes(client, brand)[0]; assert say(brand, new["fp"]).json()["state"] == "agreed" and say(brand, new["fp"]).status_code == 409
    assert client.post(f"/me/enquiries/{eid}/quote", headers=riya, json=Q).status_code == 409 and client.post(f"/me/quotes/{eid}/withdraw", headers=riya).status_code == 409
    with SessionLocal() as db:
        u = db.get(M.User, _id(client, riya)); was = u.name; u.name = "Another Name"; db.commit()
        try: assert _quotes(client, brand)[0]["text"] == new["text"]      # the agreed words never change
        finally: db.get(M.User, u.id).name = was; db.commit()

def test_ended_withdrawn_and_blocked(client, riya, brand, on):
    on(); eid = _enquiry(client, riya, brand); fp = client.post(f"/me/enquiries/{eid}/quote", headers=riya, json=Q).json()["fp"]
    key = f"{_id(client, riya)}:{eid}:{_id(client, brand)}"
    with SessionLocal() as db: r = db.get(M.KV, ("brandquote", key)); r.value = {**r.value, "until": 1}; db.commit()
    assert _quotes(client, brand)[0]["state"] == "ended" and client.post(f"/me/quotes/{eid}/answer", headers=brand, json={"agree": True, "fp": fp}).status_code == 409
    q = client.post(f"/me/enquiries/{eid}/quote", headers=riya, json=Q).json(); assert client.post(f"/me/quotes/{eid}/withdraw", headers=riya).json()["state"] == "withdrawn"
    assert client.post(f"/me/quotes/{eid}/answer", headers=brand, json={"agree": True, "fp": q["fp"]}).status_code == 409
    q = client.post(f"/me/enquiries/{eid}/quote", headers=riya, json=Q).json()
    with SessionLocal() as db: db.add(M.Edge(user_id=_id(client, riya), kind="block", target=_id(client, brand))); db.commit()
    try: assert client.post(f"/me/quotes/{eid}/answer", headers=brand, json={"agree": True, "fp": q["fp"]}).status_code == 404 and _quotes(client, brand) == []
    finally:
        with SessionLocal() as db: db.delete(db.get(M.Edge, (_id(client, riya), "block", _id(client, brand)))); db.commit()

def test_an_agency_does_only_what_is_ticked(client, riya, brand, agent, on, monkeypatch):
    on(); eid = _enquiry(client, riya, brand); rid, aid = _id(client, riya), _id(client, agent); enq = lambda: client.get(f"/me/agency/{rid}/enquiries", headers=agent)
    assert client.post("/me/team/invite", headers=riya, json={"userId": aid, "role": "agency", "can": ["insights.read"]}).status_code == 200 and client.get("/me/agency", headers=agent).json()["creators"] == []
    client.post(f"/me/team/of/{rid}/accept", headers=agent); c = client.get("/me/agency", headers=agent).json()["creators"][0]; assert c["id"] == rid and c["can"] == ["insights.read"] and "followers" in c and enq().status_code == 404
    assert client.patch(f"/me/team/{aid}", headers=riya, json={"role": "agency", "can": ["brands.quote", "money"]}).status_code == 422
    assert client.patch(f"/me/team/{aid}", headers=riya, json={"role": "agency", "can": ["brands.quote"]}).json()["can"] == ["brands.read", "brands.quote"]
    x = enq().json(); assert x["mayQuote"] and x["items"][0]["id"] == eid and "email" not in x["items"][0] and "deals@" not in str(x) and "followers" not in client.get("/me/agency", headers=agent).json()["creators"][0]
    d = client.post(f"/me/enquiries/{eid}/quote", headers=agent, json=Q).json(); assert d["state"] == "draft" and _quotes(client, brand) == []      # an agency never sends
    assert client.post(f"/me/quotes/{eid}/send", headers=agent).status_code == 404 and client.put("/me/rate-card", headers=agent, json={"on": False}).status_code == 200 and client.get("/me/rate-card", headers=riya).json()["items"] == []
    mine = _quotes(client, riya)[0]; assert mine["byAgency"] and client.post(f"/me/quotes/{eid}/send", headers=riya).json()["state"] == "sent" and len(_quotes(client, brand)) == 1
    assert client.post(f"/me/enquiries/{eid}/quote", headers=agent, json=Q).status_code == 409      # not over what the creator sent
    monkeypatch.setitem(BASE["features"], "creatorAgency", False); assert enq().status_code == 404; on("creatorAgency"); assert enq().status_code == 200      # setitem drops the cached config
    gone = client.delete(f"/me/team/{aid}", headers=riya)
    assert gone.status_code == 200 and enq().status_code == 404 and client.get("/me/agency", headers=agent).json()["creators"] == []

def test_small_groups_are_never_shown(client, riya, admin, on, monkeypatch):
    on(); rid = _id(client, riya); r = client.get("/me/similar-creators", headers=riya).json(); assert "group" not in r
    with SessionLocal() as db:
        db.add(M.Post(author_id=rid, kind="text", text="peer", interest="Peertest", views=7)); db.commit()
        g = P.count_group(db, "peertest", 0); db.rollback(); assert g["n"] == 1 and g["mid"] is None
    assert client.put("/admin/similar-creators", headers=admin, json={"min": 5, "reason": "too small"}).status_code == 422 and client.get("/admin/similar-creators", headers=admin).json()["min"] == 20

def test_a_group_of_twenty_gives_the_middle_and_nobody(client, riya, on):
    on()
    with SessionLocal() as db:
        for n in range(25):
            db.add(M.User(id=f"usr_peer{n}", name=f"Peer {n}", handle=f"@peer{n}", email=f"peer{n}@t.example", password_hash="x", profile={"birthDate": "1990-01-01"} if n < 24 else {"teen": True})); db.flush(); db.add(M.Post(author_id=f"usr_peer{n}", kind="text", text="x", interest="Peermid", views=n))
        db.merge(M.KV(ns="peer_me", key="usr_peer0", value={"on": False})); db.flush(); g = P.count_group(db, "peermid", 0); db.rollback()
    assert g == {"n": 23, "at": g["at"], "mid": {"drops": 1, "views": 12}} and "peer" not in str(g)      # 1 to 23: the one who said no and the teen are not counted
    assert client.put("/me/similar-creators", headers=riya, json={"on": False}).status_code == 200 and client.get("/me/similar-creators", headers=riya).json() == {"on": False}

def test_admin_words_go_under_new_agreements_only(client, riya, brand, admin, on):
    on(); eid = _enquiry(client, riya, brand); client.post(f"/me/enquiries/{eid}/quote", headers=riya, json=Q)
    r = client.put("/admin/brand-enquiries/deals", headers=admin, json={"days": 3, "note": "House line", "reason": "test words"}); assert r.status_code == 200, r.text
    assert "House line" not in _quotes(client, brand)[0]["text"]; q = client.post(f"/me/enquiries/{eid}/quote", headers=riya, json=Q).json()
    assert "House line" in q["text"] and 2 * 86_400_000 < q["until"] - q["at"] <= 3 * 86_400_000 and client.put("/admin/brand-enquiries/deals", headers=riya, json={"days": 3, "reason": "not staff"}).status_code == 403

def test_staff_see_the_agency_links_and_may_end_one(client, riya, brand, agent, admin, on):
    """27 Dec: staff had no list of who looks after whose account. A plain list (campaigns.read) and an end with a reason that both sides read (campaigns.write)."""
    on(); rid, aid = _id(client, riya), _id(client, agent); links = lambda q="": client.get("/admin/agency-links" + q, headers=admin).json()["items"]  # noqa: E731
    assert links() == [] and client.get("/admin/agency-links", headers=brand).status_code == 403
    client.post("/me/team/invite", headers=riya, json={"userId": aid, "role": "agency", "can": ["insights.read"]})
    assert [(x["creator"]["id"], x["agency"]["id"], x["status"], x["live"]) for x in links()] == [(rid, aid, "invited", False)]
    client.post(f"/me/team/of/{rid}/accept", headers=agent); l = links()[0]; assert l["live"] is True and l["can"] == ["insights.read"] and links("?q=nobodyatall") == [] and len(links(f"?q={l['agency']['handle']}")) == 1
    end = lambda h, why: client.post(f"/admin/agency-links/{rid}/{aid}/end", headers=h, json={"reason": why})  # noqa: E731
    assert end(brand, "not my place").status_code == 403 and end(admin, "tiny").status_code == 422
    assert end(admin, "The creator asked us by mail").json()["ended"] is True
    assert links() == [] and client.get("/me/agency", headers=agent).json()["creators"] == [] and end(admin, "once more").status_code == 404
    with SessionLocal() as db:
        assert db.query(M.Notice).filter(M.Notice.user_id.in_((rid, aid)), M.Notice.title.like("LoopVib ended%")).count() == 2
        assert db.query(M.Audit).filter(M.Audit.action == "agency_link.end", M.Audit.detail.like(f"{rid}:{aid}%")).count() == 1
