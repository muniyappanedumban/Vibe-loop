"""The shared board (features.sharedBoard OFF): only the chat's own people, sealed marks only, undo one's own, clean and close by whoever opened it, and nothing left behind."""
import base64, pytest
from app import models as M, shared_board as B
from app.config_resolver import BASE
from app.db import SessionLocal
from app.routes_chat import open_dm
from tests.conftest import login
pytestmark = pytest.mark.usefixtures("dated")
ID, K44 = "a1b2c3d4e5f60718", "A" * 43 + "="; ENC = {"v": 2, "nonce": "A" * 32, "senderKey": K44, "boxes": {K44: "QUJD" * 20}}; BOX = base64.b64encode(b"x" * 90).decode()

@pytest.fixture
def g(client, riya, admin, monkeypatch):
    from app.cache import cache
    monkeypatch.setitem(BASE["features"], "sharedBoard", True); cache.clear(); u1 = login(client, "u1@demo.vibeloop.app")
    with SessionLocal() as db:
        for ns in (B.NS, B.MARK): db.query(M.KV).filter(M.KV.ns == ns).delete()
        db.merge(M.Conv(id="cv_board", group=True, title="Class", members=["usr_riya", "u1"], state={})); db.commit()
    return u1

def at(p=""): return f"/conv/cv_board/board{p}"
def ok(r, code=200): assert r.status_code == code, (r.status_code, r.text[:300]); return r.json()
def marks():
    with SessionLocal() as db: return db.query(M.KV).filter(M.KV.ns == B.MARK).count()
def draw(client, h, ref, code=200, **k): return ok(client.post(at("/marks"), headers=h, json={"id": ID, "ref": ref, "box": BOX, **k}), code)

def test_off_and_strangers(client, riya, admin):
    assert client.get("/conv/cv_weekend/board", headers=riya).status_code == 404 and not BASE["features"]["sharedBoard"]

def test_draw_together(client, riya, admin, g, monkeypatch):
    assert ok(client.get(at(), headers=riya))["open"] is False and client.get(at(), headers=admin).status_code == 404
    d = ok(client.post(at(), headers=riya, json={"id": ID, "enc": ENC})); assert d["mine"] and d["key"]["enc"]["boxes"] and d["canClose"]
    assert ok(client.post(at(), headers=g, json={"id": "f" * 16, "enc": ENC}))["id"] == ID      # one board in a chat
    v = ok(client.get(at(), headers=g)); assert v["key"] is None and not v["mine"] and not v["canClose"]
    give = lambda h, to: client.post(at("/keys"), headers=h, json={"id": ID, "to": to, "enc": ENC})      # noqa: E731
    ok(give(riya, "u1")); assert ok(client.get(at(), headers=g))["key"] is None      # nobody asked: nothing is stored
    ok(client.post(at("/want"), headers=g, json={"id": ID})); assert ok(client.get(at("?peek=true"), headers=riya))["want"] == ["u1"] and give(g, "u1").status_code == 404 and give(riya, "usr_admin").status_code == 404
    ok(give(riya, "u1")); assert ok(client.get(at(), headers=g))["key"]["by"] == "usr_riya"
    draw(client, riya, "aaaaaaaa"); draw(client, riya, "aaaaaaaa"); draw(client, g, "bbbbbbbb"); draw(client, g, "aaaaaaaa", 409); draw(client, g, "cccccccc", 422, box='{"p": [[0.1, 0.2]], "c": "#000000", "words": "not sealed at all"}')
    v = ok(client.get(at(), headers=g)); assert [(m["ref"], m["by"]) for m in v["marks"]] == [("aaaaaaaa", "usr_riya"), ("bbbbbbbb", "u1")] and "marks" in ok(client.get(at("?peek=true"), headers=g)) and not ok(client.get(at("?peek=true"), headers=g))["marks"]
    ok(client.delete(at(f"/marks/bbbbbbbb?id={ID}"), headers=riya)); assert marks() == 2      # only one's own
    ok(client.delete(at(f"/marks/bbbbbbbb?id={ID}"), headers=g)); assert marks() == 1
    assert client.post(at("/clean"), headers=g, json={"id": ID}).status_code == 403; gone = client.delete(at(f"?id={ID}"), headers=g); assert gone.status_code == 403
    ok(client.post(at("/clean"), headers=riya, json={"id": ID})); assert marks() == 0; draw(client, g, "dddddddd")
    monkeypatch.setitem(BASE["features"], "sharedBoard", False)
    from app.cache import cache
    cache.clear(); assert client.get(at(), headers=g).status_code == 404
    ok(client.delete(at(f"?id={ID}"), headers=riya)); assert marks() == 0      # closing works with the switch off too

def test_full_old_and_erased(client, riya, g, monkeypatch):
    ok(client.post(at(), headers=riya, json={"id": ID, "enc": ENC})); monkeypatch.setattr(B, "most", lambda db: 2); draw(client, g, "aaaaaaaa"); draw(client, riya, "bbbbbbbb"); draw(client, g, "cccccccc", 409); draw(client, g, "aaaaaaaa")
    with SessionLocal() as db: assert B.sweep(db) == 0 and B.forget_person(db, "u1") == 1; db.commit()
    assert marks() == 1
    with SessionLocal() as db: r = db.get(M.KV, (B.NS, "cv_board")); r.value = {**r.value, "last": 1}; db.commit(); assert B.sweep(db) == 1
    assert marks() == 0 and ok(client.get(at(), headers=riya))["open"] is False
    ok(client.post(at(), headers=riya, json={"id": ID, "enc": ENC})); draw(client, g, "aaaaaaaa")
    with SessionLocal() as db: B.forget_person(db, "usr_riya"); db.commit()
    assert marks() == 0

def test_a_blocked_pair_has_no_board(client, riya, g, monkeypatch):
    with SessionLocal() as db: cid = open_dm(db, db.get(M.User, "usr_riya"), db.get(M.User, "u1")).id; db.commit()
    import app.v2common as V
    monkeypatch.setattr(V, "blocked_between", lambda db, a, b: True); assert client.post(f"/conv/{cid}/board", headers=riya, json={"id": ID, "enc": ENC}).status_code in (403, 404)
