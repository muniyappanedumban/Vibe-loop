"""R167-01 VibeID: admin OFF = 404; the person's own off; per-viewer parts; minors; trust rules from bg vibeloop2 (.coord/R167_VIBEID_TRUST_RULES); erase and export."""
from tests.conftest import login
from app import models as M, erase_extra as E, export_kv as X
from app.config_resolver import BASE
from app.db import SessionLocal

ALL = ("/me/vibe-id", "/vibe-id/u2", "/vibe-id/verify/abc")


def u(c, i): return login(c, f"{i}@demo.vibeloop.app")
def on(c, admin, **f): assert c.put("/admin/config/base", headers=admin, json={"features": {"vibeId": True, "extensions": True, **f}}).status_code == 200


def _teen(uid, teen=True):
    with SessionLocal() as db:
        x = db.get(M.User, uid); x.profile = {**(x.profile or {}), "birthDate": "2012-01-01" if teen else "1995-01-01", "teen": teen}; db.commit()


def _fake_seals(monkeypatch, calls=None):
    import app.trust as T
    def f(db, ids, side):
        if calls is not None: calls.append(side)
        return {i: [{"type": "realmark", "doc": "SECRET-NUMBER"}] for i in ids}
    monkeypatch.setattr(T, "seals_for", f)


def test_off_by_default(client, riya):
    assert BASE["features"]["vibeId"] is False
    for p in ALL: assert client.get(p, headers=riya).status_code == 404
    assert client.post("/me/vibe-id/link", headers=riya).status_code == 404


def test_own_off_is_asked_by_the_server(client, admin, dated):
    on(client, admin); one = u(client, "u1"); two = u(client, "u2")
    assert client.get("/me/vibe-id", headers=one).status_code == 200
    assert client.put("/me/extensions/vibeId", headers=two, json={"on": False}).status_code == 200
    assert client.get("/me/vibe-id", headers=two).status_code == 404
    assert client.get("/vibe-id/u2", headers=one).status_code == 404       # nobody sees the card of one who switched it off


def test_parts_per_viewer(client, admin, dated):
    on(client, admin); one = u(client, "u1"); two = u(client, "u2")
    assert client.put("/me/vibe-id", headers=two, json={"shortId": "nobody", "seals": "friends"}).json()["show"]["shortId"] == "nobody"
    c = client.get("/vibe-id/u2", headers=one).json()
    assert c["shortId"] is None and c["id"] == "u2" and "show" not in c


def test_minors_and_seals(client, admin, dated, monkeypatch):
    on(client, admin); calls = []; _fake_seals(monkeypatch, calls); one = u(client, "u1")
    c = client.get("/vibe-id/u2", headers=one).json()
    assert c["seals"] == [{"type": "realmark"}] and "SECRET" not in str(c) and set(calls) == {"glow"}     # rule 5 the type only, rule 7 Glow only
    _teen("u2")
    assert client.get("/vibe-id/u2", headers=one).status_code == 404       # may_meet: an adult stranger never reaches a minor's card
    assert client.get("/me/vibe-id", headers=u(client, "u2")).json()["seals"] == []    # rule 4: a minor never shows a seal
    assert client.post("/me/vibe-id/link", headers=u(client, "u2")).status_code == 403


def test_trust_off_looks_like_no_seal(client, admin, dated):
    on(client, admin, trust=False); c = client.get("/me/vibe-id", headers=u(client, "u1")).json()
    assert c["seals"] == [] and "unverified" not in str(c).lower()


def test_verify_link_is_a_signed_expiring_code(client, admin, dated, monkeypatch):
    on(client, admin); _fake_seals(monkeypatch); two = u(client, "u2")
    r = client.post("/me/vibe-id/link", headers=two).json(); code = r["code"]
    assert code != "u2" and not code.startswith("u2:") and len(code) >= 20      # random letters: "u2" may be among them by chance
    with SessionLocal() as db:
        row = db.query(M.KV).filter(M.KV.ns == "vibeid_link").one(); assert row.key != code and code not in str(row.value)
    v = client.get(f"/vibe-id/verify/{code}", headers=u(client, "u1")).json()
    assert v["handle"] and v["seals"] == [{"type": "realmark"}] and "name" not in v
    assert client.post("/me/vibe-id/link", headers=two).json()["code"] != code
    assert client.get(f"/vibe-id/verify/{code}", headers=u(client, "u1")).status_code == 404    # a new one ends the last
    with SessionLocal() as db:
        row = db.query(M.KV).filter(M.KV.ns == "vibeid_link").one(); row.value = {**row.value, "until": 1}; db.commit()
    assert client.get("/vibe-id/verify/anything", headers=u(client, "u1")).status_code == 404


def test_erased_and_exported(client, admin, dated):
    on(client, admin); two = u(client, "u2")
    client.put("/me/vibe-id", headers=two, json={"interests": "nobody"}); client.post("/me/vibe-id/link", headers=two)
    with SessionLocal() as db:
        got, _ = X.export(db, "u2"); assert got["vibeid"][0]["show"]["interests"] == "nobody" and "vibeid_link" not in got
        E.run(db, "u2"); db.commit()
        assert db.query(M.KV).filter(M.KV.ns.in_(["vibeid", "vibeid_link", "vibeid_link_of"])).count() == 0


def test_someone_leaving_has_no_card_and_no_verify(client, admin, dated):
    from tests.r167_common import leaving
    on(client, admin); two = u(client, "u2"); code = client.post("/me/vibe-id/link", headers=two).json()["code"]
    leaving("u2")
    assert client.get("/vibe-id/u2", headers=u(client, "u1")).status_code == 404
    assert client.get(f"/vibe-id/verify/{code}", headers=u(client, "u1")).status_code == 404
