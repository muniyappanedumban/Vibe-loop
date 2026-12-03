"""R155 shared posts (HelpLoop, LoopMarket, FindBack, ReuseLoop): OFF by default, from posting to both sides confirming, and what must never be public."""
import pytest
from app import loop_posts as P, models as M
from app.db import SessionLocal
from tests.conftest import login
from tests.test_loop_sessions import base, handle, rule
pytestmark = pytest.mark.usefixtures("dated")

def body(**kw): return {"module": "loopMarket", "side": "glow", "type": "sell", "kind": "books", "title": "Physics books", "area": "Adyar", "price": 400, **kw}
@pytest.fixture()
def u1(client): return login(client, "u1@demo.vibeloop.app")
@pytest.fixture()
def u3(client): return login(client, "u3@demo.vibeloop.app")

def test_off_by_default_and_kinds_open_one_by_one(client, riya, admin):
    assert client.post("/loop-posts", headers=riya, json=body()).status_code == 404
    rule(client, admin, "loopMarket", "anyHost", "kind_home")
    assert client.post("/loop-posts", headers=riya, json=body()).status_code == 400
    assert client.post("/loop-posts", headers=riya, json=body(kind="home")).json()["status"] == "review"

def test_from_posting_to_done(client, riya, admin, u1, u3):
    rule(client, admin, "loopMarket", "anyHost", "kind_books")
    pid = client.post("/loop-posts", headers=riya, json=body()).json()["id"]; go = lambda h, path, j=None: client.post(f"/loop-posts/{pid}/{path}", headers=h, json=j or {})      # noqa: E731
    assert client.get(f"/loop-posts/{pid}", headers=u1).status_code == 404
    assert client.post(f"/admin/loop-posts/{pid}", headers=admin, json={"action": "approve", "reason": "fine to show"}).json()["status"] == "open"
    assert [x["id"] for x in client.get("/loop-posts?module=loopMarket&side=glow&q=adyar", headers=u1).json()["items"]] == [pid]
    assert go(u1, "reply", {"text": "I'd like them", "amount": 350}).status_code == 200 and go(u1, "reply", {"text": "again"}).status_code == 409
    assert go(u3, "reply", {"text": "Me too"}).status_code == 200
    assert "replies" not in client.get(f"/loop-posts/{pid}", headers=u3).json()      # offers are for the owner
    rep = lambda h: client.post("/speakup", headers=h, json={"category": "harassment", "targetType": "loop_reply", "targetId": f"{pid}:u3", "details": "rude"}).status_code      # noqa: E731
    from app.routes_speakup import REPORT_TARGETS
    assert rep(u1) == 404 and rep(riya) == 200      # only who reads the reply can report it; staff empty its words
    with SessionLocal() as db: assert REPORT_TARGETS["loop_reply"]["remove"](db, f"{pid}:u3") and db.get(P.LoopReply, (pid, "u3")).text == ""
    assert go(u1, "choose", {"userId": "u1"}).status_code == 403
    r = go(riya, "choose", {"userId": "u1"}).json(); assert r["status"] == "agreed" and r["convId"]
    assert client.get("/loop-posts?module=loopMarket&side=glow", headers=u3).json()["items"] == [] and go(riya, "choose", {"userId": "u3"}).status_code == 409
    assert go(u3, "confirm").status_code == 409 and go(u1, "confirm").json()["my"]["confirmed"] is True
    assert go(riya, "complete").json()["status"] == "done"

def test_the_chosen_person_can_always_get_out(client, riya, admin, u1):
    rule(client, admin, "loopMarket", "anyHost", "noReview", "kind_books")
    pid = client.post("/loop-posts", headers=riya, json=body()).json()["id"]
    client.post(f"/loop-posts/{pid}/reply", headers=u1, json={"text": "I'd like them"}); client.post(f"/loop-posts/{pid}/choose", headers=riya, json={"userId": "u1"})
    base(client, admin, {"features": {"loopMarket": False}})
    assert client.get(f"/loop-posts/{pid}", headers=u1).status_code == 404 and client.delete(f"/loop-posts/{pid}/reply", headers=u1).status_code == 200
    with SessionLocal() as db: p = db.get(P.LoopPost, pid); assert p.status == "open" and p.chosen_id is None

def test_numbers_and_contacts_stay_out_of_public_words(client, riya, admin):
    rule(client, admin, "findBack", "anyHost", "noReview", "kind_phone", "kind_papers"); b = body(module="findBack", type="lost", kind="phone", price=None, title="Black phone")
    for bad in ("IMEI 356938035643809", "Serial C02XK1ABJG5H99", "Call 98765 43210", "see www.example.com"): assert client.post("/loop-posts", headers=riya, json={**b, "about": bad}).status_code == 422, bad
    assert client.post("/loop-posts", headers=riya, json={**b, "price": 100}).status_code == 400
    assert client.post("/loop-posts", headers=riya, json={**b, "about": "Lost near the station on 02-12-2026"}).status_code == 200

def test_a_found_report_matches_a_lost_one(client, riya, admin, u1):
    rule(client, admin, "findBack", "anyHost", "noReview", "kind_phone"); b = body(module="findBack", kind="phone", price=None, title="Black phone")
    pid = client.post("/loop-posts", headers=riya, json={**b, "type": "lost"}).json()["id"]; fid = client.post("/loop-posts", headers=u1, json={**b, "type": "found", "area": "adyar"}).json()["id"]
    assert [m["id"] for m in client.get(f"/loop-posts/{pid}", headers=riya).json()["matches"]] == [fid]

def test_private_posts_are_for_who_they_are_shared_with(client, riya, admin, u1, u3):
    rule(client, admin, "helpLoop", "kind_tech"); b = body(module="helpLoop", side="hush", type="need", kind="tech", price=None, title="Printer trouble")
    assert client.post("/loop-posts", headers=riya, json=b).status_code == 400
    pid = client.post("/loop-posts", headers=riya, json={**b, "share": [handle(client, u1)]}).json()["id"]
    assert client.get(f"/loop-posts/{pid}", headers=u3).status_code == 404 and client.get("/admin/loop-posts?status=open", headers=admin).json()["items"] == []
    assert client.get("/loop-posts?module=helpLoop&side=hush", headers=u1).json()["items"][0]["id"] == pid and client.get("/loop-posts?module=helpLoop&side=hush", headers=u3).json()["items"] == []
    with SessionLocal() as db: db.add(M.Edge(user_id="usr_riya", target="u1", kind="block")); db.commit()
    assert client.get(f"/loop-posts/{pid}", headers=u1).status_code == 404 and client.get("/loop-posts?module=helpLoop&side=hush", headers=u1).json()["items"] == []

def test_posts_end_by_themselves(client, riya, admin):
    rule(client, admin, "reuseLoop", "anyHost", "noReview", "kind_paper"); pid = client.post("/loop-posts", headers=riya, json=body(module="reuseLoop", type="give", kind="paper", price=None, title="Old newspapers")).json()["id"]
    with SessionLocal() as db:
        assert P.tidy(db) == 0; db.get(P.LoopPost, pid).expires_at = 1; db.commit(); assert P.tidy(db) == 1 and db.get(P.LoopPost, pid).status == "closed"

def test_only_verified_professionals_quote_for_a_service(client, riya, admin, u1):
    rule(client, admin, "loopServices", "anyHost", "noReview", "kind_repair")
    pid = client.post("/loop-posts", headers=riya, json=body(module="loopServices", type="need", kind="repair", price=None, title="Fan repair")).json()["id"]; url = f"/loop-posts/{pid}/reply"
    assert client.post(url, headers=u1, json={"text": "I can do it", "amount": 300}).status_code == 403
    with SessionLocal() as db: db.add(M.KV(ns="pro_verify", key="u1", value={"status": "verified"})); db.commit()
    assert client.post(url, headers=u1, json={"text": "I can do it"}).status_code == 400 and client.post(url, headers=u1, json={"text": "I can do it", "amount": 300}).json()["my"]["amount"] == 300

def test_a_poll_counts_votes_and_names_nobody(client, riya, admin, u1, u3, monkeypatch):
    assert P.VOTES_SHOWN == 3; monkeypatch.setattr(P, "VOTES_SHOWN", 2)
    rule(client, admin, "decisionHub", "anyHost", "noReview", "kind_fun"); b = body(module="decisionHub", type="poll", kind="fun", price=None, area="", title="Film night?")
    assert client.post("/loop-posts", headers=riya, json=b | {"options": ["Yes", "yes ", ""][:1]}).status_code == 400
    pid = client.post("/loop-posts", headers=riya, json=b | {"options": ["Yes", "No"]}).json()["id"]; vote = lambda h, t: client.post(f"/loop-posts/{pid}/reply", headers=h, json={"text": t})      # noqa: E731
    assert "votes" not in client.get(f"/loop-posts/{pid}", headers=u1).json() and vote(u1, "Maybe").status_code == 400
    assert vote(u1, "No").json()["votes"] is None and vote(u1, "Yes").status_code == 409 and vote(u3, "No").json()["votes"] == [0, 2]
    mine = client.get(f"/loop-posts/{pid}", headers=riya).json(); assert mine["votes"] == [0, 2] and "replies" not in mine
    assert client.post(f"/loop-posts/{pid}/choose", headers=riya, json={"userId": "u1"}).status_code == 400

def test_the_private_side_of_chat_modules_is_not_a_post(client, riya, admin):
    rule(client, admin, "splitNow", "anyHost", "noReview", "kind_home")
    assert client.get("/loop-posts/options?module=splitNow", headers=riya).json()["sides"] == ["glow"]

def test_a_found_document_has_no_photo(client, riya, admin):
    rule(client, admin, "findBack", "anyHost", "noReview", "photos", "kind_papers")
    assert client.post("/loop-posts", headers=riya, json=body(module="findBack", type="found", kind="papers", price=None, photo="/media/x.jpg")).status_code == 400

def test_people_discuss_a_poll_only_where_that_is_on(client, riya, admin, u1, u3, monkeypatch):
    b = body(module="decisionHub", type="poll", kind="fun", price=None, area="", title="Film night?", options=["Yes", "No"])
    rule(client, admin, "decisionHub", "anyHost", "noReview", "kind_fun"); pid = client.post("/loop-posts", headers=riya, json=b).json()["id"]; url = f"/loop-posts/{pid}/comments"
    assert client.get(f"/loop-posts/{pid}", headers=u1).json()["discussion"] is False and client.post(url, headers=u1, json={"text": "Friday?"}).status_code == 404
    rule(client, admin, "decisionHub", "anyHost", "noReview", "kind_fun", "discussion")
    x = client.post(url, headers=u1, json={"text": "Friday?"}).json()["items"]; assert [(i["text"], i["user"]["id"], i["mine"]) for i in x] == [("Friday?", "u1", True)]
    seen = client.get(url, headers=u3).json()["items"][0]; assert not seen["canDelete"] and client.delete(f"/loop-posts/comments/{x[0]['id']}", headers=u3).status_code == 404
    with monkeypatch.context() as m: m.setattr("app.adult.is_known_adult", lambda u: False); assert client.get(url, headers=u3).status_code == 403
    with SessionLocal() as db: db.add(M.Edge(user_id="u3", target="u1", kind="block")); db.commit()
    assert client.get(url, headers=u3).json()["items"] == []
    assert client.delete(f"/loop-posts/comments/{x[0]['id']}", headers=riya).status_code == 200 and client.get(url, headers=riya).json()["items"] == []
    client.post(f"/loop-posts/{pid}/close", headers=riya); assert client.post(url, headers=riya, json={"text": "Too late"}).status_code == 409
