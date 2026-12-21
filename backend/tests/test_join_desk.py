"""Joining and fees: a right of its own, the admin's own words in the notices, and help that answers while an account waits."""
# ruff: noqa: F811
from app import models as M, notice_words as NW, perms as P
from app.db import SessionLocal
from tests.conftest import login
from tests.test_join_fee import WHY, open_, pay, person  # noqa: F401

def test_the_right_for_joining_alone(client, admin, open_, monkeypatch):
    e = P.expand_actions
    assert {"joining.read", "joining.write"} <= e({"finance.read", "finance.write"}) and "joining.write" not in e({"finance.read"})
    assert not any(g.startswith("finance") for g in e({"joining.read", "joining.write"}))
    assert not any(g.startswith("joining") for g in P.DEFAULT_MATRIX["read_only"] + P.DEFAULT_MATRIX["support"])
    monkeypatch.setattr(P, "granular_on", lambda db, u: True)
    wait, _ = person(client)
    with SessionLocal() as db:
        u = db.get(M.User, "u5"); u.role = "custom"; email = u.email
        db.merge(M.KV(ns=P.CUSTOM_NS, key="def:door", value={"perms": ["joining.read", "joining.write"]})); db.merge(M.KV(ns=P.CUSTOM_NS, key="user:u5", value={"name": "door"})); db.commit()
    h = login(client, email)
    for p in ("/admin/join", "/admin/join/people", "/admin/account-kinds"): assert client.get(p, headers=h).status_code == 200, p
    assert client.get("/admin/money/pay-kinds", headers=h).status_code == 403 == client.put("/admin/join/settings", headers=h, json={"minors": True, **WHY}).status_code
    r = client.post(f"/admin/join/people/{wait}", headers=h, json={"to": "open", **WHY}); assert r.status_code == 200 and r.json()["state"] == "open", r.text

def test_the_words_of_the_admin(client, admin, open_):
    assert client.put("/admin/notice-words/join.paid", headers=admin, json={"title": "Come in, friend", "body": "All is ready.", **WHY}).status_code == 200
    uid, h = person(client); pay(client, uid, h)
    with SessionLocal() as db: got = [(n.title, n.body, n.route) for n in db.query(M.Notice).filter_by(user_id=uid)]
    assert got.count(("Come in, friend", "All is ready.", "Home")) == 1
    assert {"join.paid", "join.place_ok", "join.place_no", "join.open", "join.back"} <= set(NW.WORDS)

def test_help_and_complaints_answer_while_waiting(client, open_):
    """Paid but not open, or can't pay: the person writes, reads the answer page and raises it, without paying first."""
    uid, h = person(client); assert client.get("/me/join", headers=h).json()["state"] == "wait"
    r = client.post("/support/tickets", headers=h, json={"category": "payment", "module": "glow", "subject": "Money was taken", "details": "I paid but my account is not open yet."}); assert r.status_code in (200, 201), r.text
    assert client.get(f"/support/tickets/{r.json()['id']}", headers=h).status_code == 200
    r = client.post("/speakup", headers=h, json={"category": "other", "details": "I paid but my account is not open yet."}); assert r.status_code in (200, 201), r.text
    assert client.get("/me/export", headers=h).status_code != 403 and client.get("/notices", headers=h).status_code == 403
