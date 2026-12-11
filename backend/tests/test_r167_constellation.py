"""R167-04 VibeConstellation: admin OFF = 404; own off for the viewer and for who would be shown; never a person a minor may not meet; no storage."""
from tests.conftest import login
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal


def u(c, i): return login(c, f"{i}@demo.vibeloop.app")
def on(c, admin): assert c.put("/admin/config/base", headers=admin, json={"features": {"vibeConstellation": True, "extensions": True}}).status_code == 200


def _pick(c, h, name):
    r = c.put("/me/interests", headers=h, json={"module": "glow", "interests": [name]}); assert r.status_code == 200, r.text


def _people(c, h): return {n["person"]["id"] for n in c.get("/constellation", headers=h).json()["nodes"] if n["kind"] == "person"}


def _setup(c, admin):
    on(c, admin); one, two, three = u(c, "u1"), u(c, "u2"), u(c, "u3")
    cat = c.get("/interests/catalog?module=glow", headers=one).json()["items"]
    first = cat[0]; name = ((first.get("children") or [first])[0]).get("name") or first["name"]
    for h in (one, two, three): _pick(c, h, name)
    return one, two, three


def _teen(uid):
    with SessionLocal() as db:
        x = db.get(M.User, uid); x.profile = {**(x.profile or {}), "birthDate": "2012-01-01", "teen": True}; db.commit()


def test_off_by_default(client, riya):
    assert BASE["features"]["vibeConstellation"] is False
    assert client.get("/constellation", headers=riya).status_code == 404


def test_people_who_share_an_interest(client, admin, dated):
    one, two, three = _setup(client, admin)
    g = client.get("/constellation", headers=one).json()
    assert {"u2", "u3"} <= _people(client, one) and any(e["from"] == "me" for e in g["edges"])


def test_own_off(client, admin, dated):
    one, two, three = _setup(client, admin)
    assert client.put("/me/extensions/vibeConstellation", headers=two, json={"on": False}).status_code == 200
    assert client.get("/constellation", headers=two).status_code == 404
    assert "u2" not in _people(client, one)


def test_minors_only_meet_whom_they_may(client, admin, dated):
    one, two, three = _setup(client, admin); _teen("u3")
    assert "u3" not in _people(client, one)            # an adult never sees a minor stranger
    assert "u1" not in _people(client, u(client, "u3"))  # nor a minor an adult stranger


def test_keeps_nothing(client, admin, dated):
    one, *_ = _setup(client, admin)
    with SessionLocal() as db: n = db.query(M.KV).count()
    client.get("/constellation", headers=one)
    with SessionLocal() as db: assert db.query(M.KV).count() == n


def test_private_account_only_to_followers(client, admin, dated):
    one, two, three = _setup(client, admin)
    with SessionLocal() as db:
        x = db.get(M.User, "u2"); x.profile = {**(x.profile or {}), "social_private": True}
        db.query(M.Edge).filter(M.Edge.user_id == "u1", M.Edge.target == "u2", M.Edge.kind == "follow").delete(); db.commit()
    assert "u2" not in _people(client, one)
    with SessionLocal() as db: db.add(M.Edge(user_id="u1", target="u2", kind="follow")); db.commit()
    assert "u2" in _people(client, one)


def test_answer_says_when_more_may_exist(client, admin, dated):
    one, *_ = _setup(client, admin)
    assert client.get("/constellation", headers=one).json()["moreMayExist"] is False


def test_round_robin_and_may_is_bounded(client, admin, dated, monkeypatch):
    from app import vibe_constellation as V, feature_center as F
    assert V.round_robin([["a", "b", "c"], ["x"], []]) == ["a", "x", "b", "c"]
    one, *_ = _setup(client, admin); real, calls = F.may, []
    def counted(db, u, key, *a, **k):
        if key == V.KEY and u is not None and u.id != "u1": calls.append(u.id); return False
        return real(db, u, key, *a, **k)
    monkeypatch.setattr(F, "may", counted); monkeypatch.setattr(V, "MAX_PEOPLE", 1)
    assert client.get("/constellation", headers=one).status_code == 200 and len(calls) <= 2


def test_someone_leaving_is_not_a_star(client, admin, dated):
    from tests.r167_common import leaving
    one, *_ = _setup(client, admin); assert "u2" in _people(client, one)
    leaving("u2"); assert "u2" not in _people(client, one)
