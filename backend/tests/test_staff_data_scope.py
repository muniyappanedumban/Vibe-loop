"""What staff screens and exports contain, and what is written down about it."""
import pytest
from app.db import SessionLocal
from app import models as M

MINE, THEIRS = "canary-mine-71c2", "canary-theirs-93fe"


@pytest.fixture()
def chat(client, riya):
    uid = client.get("/me", headers=riya).json()["id"]
    with SessionLocal() as db:
        c = next(c for c in db.query(M.Conv).all() if uid in (c.members or []) and len(c.members) == 2); other = next(x for x in c.members if x != uid)
        a = M.ChatMsg(conv_id=c.id, sender=uid, text=MINE, at=M.now_ms()); b = M.ChatMsg(conv_id=c.id, sender=other, text=THEIRS, at=M.now_ms())
        db.add_all([a, b]); db.commit(); return {"uid": uid, "conv": c.id, "mine": a.id, "theirs": b.id}


def _ask(uid, kind="access", status="pending"):
    with SessionLocal() as db: db.add(M.PrivacyRequest(user_id=uid, kind=kind, status=status)); db.commit()


def _clear(uid):
    with SessionLocal() as db: db.query(M.PrivacyRequest).filter_by(user_id=uid).delete(); db.commit()


def _url(uid, reason=""): return f"/admin/privacy/users/{uid}/export" + (f"?reason={reason}" if reason else "")


@pytest.mark.parametrize("kind,status,reason", [(None, None, "Access request 12"), ("access", "pending", ""), ("access", "pending", "short"),
                                                ("access", "fulfilled", "Access request 12"), ("access", "rejected", "Access request 12"), ("deletion", "pending", "Access request 12")])
def test_no_chats_without_an_open_request_and_a_reason(client, admin, chat, kind, status, reason):
    _clear(chat["uid"])
    if kind: _ask(chat["uid"], kind, status)
    r = client.get(_url(chat["uid"], reason), headers=admin); d = r.json()
    assert r.status_code == 200 and d["chats"] == [] and d["chatsNote"] and MINE not in r.text and THEIRS not in r.text


def test_someone_elses_request_does_not_count(client, admin, chat):
    _clear(chat["uid"]); _ask("u5")
    try: assert client.get(_url(chat["uid"], "Access request 12"), headers=admin).json()["chats"] == []
    finally: _clear("u5")


def test_with_a_request_only_the_persons_own_words(client, admin, chat):
    _clear(chat["uid"]); _ask(chat["uid"])
    r = client.get(_url(chat["uid"], "Access request 12"), headers=admin); d = r.json()
    assert MINE in r.text and THEIRS not in r.text and "[message from another person]" in r.text
    assert all("members" not in c and (c["group"] or not c.get("title")) for c in d["chats"])
    assert all(m["from"] in ("me", "other") for c in d["chats"] for m in c["messages"])


def test_what_is_written_down(client, admin, chat):
    _clear(chat["uid"]); _ask(chat["uid"]); staff = client.get("/me", headers=admin).json()["handle"]
    with SessionLocal() as db: h = db.get(M.User, chat["uid"]).handle; last = max([x.id for x in db.query(M.Audit).all()], default=0); n = db.query(M.SecurityEvent).filter_by(user_id=chat["uid"], kind="data_exported").count()
    client.get(_url(chat["uid"], "Access request 12"), headers=admin)
    with SessionLocal() as db:
        new = [x for x in db.query(M.Audit).all() if x.id > last and x.action in ("hush.export", "privacy.export")]
        assert {x.action for x in new} == {"hush.export", "privacy.export"}
        assert all(x.actor == staff and x.actor != h for x in new) and any("Access request 12" in (x.detail or "") for x in new)
        assert db.query(M.SecurityEvent).filter_by(user_id=chat["uid"], kind="data_exported").count() == n + 1


def test_a_failed_part_is_stated(client, admin, riya, chat, monkeypatch):
    from app import routes_hush_settings as H
    def boom(*a, **k): raise RuntimeError("x")
    _clear(chat["uid"]); _ask(chat["uid"]); monkeypatch.setattr(H, "collect_chats", boom)
    assert "chats" in client.get(_url(chat["uid"], "Access request 12"), headers=admin).json()["incomplete"]
    assert "chats" in client.get("/me/export", headers=riya).json()["incomplete"]


def test_a_persons_own_download_is_as_before(client, riya, chat):
    r = client.get("/me/export", headers=riya); d = r.json()
    assert MINE in r.text and THEIRS in r.text and d["incomplete"] == [] and all("members" in c for c in d["chats"])


def test_a_staff_filed_order_does_not_show_the_message(client, admin, chat):
    b = {"authority": "Test court", "reference": "R-1", "orderDate": "2026-11-29", "targetType": "message", "targetId": chat["theirs"]}
    r = client.post("/admin/speakup/legal-order", headers=admin, json=b); assert r.status_code == 200 and THEIRS not in r.text
    tid = r.json()["id"]; assert r.json()["target"]["userId"]
    for u in (f"/admin/speakup/{tid}", "/admin/speakup", "/admin/speakup?category=legal_order", f"/admin/support/tickets/{tid}/view"): assert THEIRS not in client.get(u, headers=admin).text, u
    assert THEIRS not in client.patch(f"/admin/speakup/{tid}", headers=admin, json={"note": "seen"}).text


def test_a_reported_message_is_shown_until_it_is_deleted(client, admin, riya, chat):
    t = client.post("/speakup", headers=riya, json={"category": "harassment", "targetType": "message", "targetId": chat["theirs"], "details": "x"}); assert t.status_code == 200, t.text
    u = f"/admin/speakup/{t.json()['id']}"; assert THEIRS in client.get(u, headers=admin).text
    with SessionLocal() as db: db.get(M.ChatMsg, chat["theirs"]).deleted = True; db.commit()   # the row keeps its text
    assert THEIRS not in client.get(u, headers=admin).text
