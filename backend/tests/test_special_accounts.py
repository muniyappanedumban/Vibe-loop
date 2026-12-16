"""One special account for brands, creators, ambassadors and editions (specialAccounts, OFF): nothing before the person's yes and the codes, everything ends with the dates."""
from app import models as M, people_groups as PG, special_accounts as SA
from app.db import SessionLocal
from app.entitlements import has
from tests.test_app_family import second_staff
from tests.test_trust_safety import cfg

WHY = {"reason": "a test of it"}; DAY = 86_400_000


def _proved(uid, yes):
    with SessionLocal() as db: u = db.get(M.User, uid); u.phone_verified = u.email_verified = yes; u.profile = {**(u.profile or {}), "birthDate": "1990-01-01"}; db.commit()

def _has(uid, key):
    with SessionLocal() as db: return has(db, db.get(M.User, uid), key)

def _level(client, admin, **k):
    d = {"name": "Gold", "kinds": ["brand", "ambassador"], "tools": ["priority_support", "studio_video"], "badge": True, "contact": True, "open": True, "terms": "You say when you are paid for a post.", **k}
    r = client.put("/admin/special/levels", headers=admin, json={"items": [d], **WHY}); assert r.status_code == 200, r.text; return r.json()["items"][0]["id"]


def test_invite_yes_codes_benefits_pause_renew_end(client, admin, riya):
    me = client.get("/me", headers=riya).json()["id"]; _proved(me, False); now = M.now_ms(); g = {"who": me, "level": "x", "kind": "ambassador", "end": now + 10 * DAY, **WHY}
    assert client.get("/me/special", headers=riya).status_code == 404 and client.get("/admin/special", headers=riya).status_code == 403
    lid = _level(client, admin); g["level"] = lid; assert client.post("/admin/special", headers=admin, json=g).status_code == 409      # the switch is off
    cfg(client, admin, {"features": {"specialAccounts": True}})
    assert client.post("/admin/special", headers=admin, json={**g, "end": now - 1}).status_code == 400 and client.post("/admin/special", headers=admin, json={**g, "kind": "college"}).status_code == 400
    r = client.post("/admin/special", headers=admin, json={**g, "goalWhat": "orders", "goalN": 5, "brands": ["One", "One", "Two"]}); assert r.status_code == 200, r.text
    e = r.json(); p = f"/me/special/{e['id']}"; a = f"/admin/special/{me}/{e['id']}"; assert e["state"] == "invited" and e["brands"] == ["One", "Two"] and not _has(me, "priority_support")
    assert client.post("/admin/special", headers=admin, json=g).status_code == 409                                                     # not twice
    assert client.post(p + "/yes", headers=riya).json()["state"] == "proof" and not _has(me, "priority_support")
    _proved(me, True); d = client.get("/me/special", headers=riya).json()["items"][0]; assert d["state"] == "on" and d["month"]["goal"] == {"what": "orders", "n": 5} and d["month"]["reached"] is False
    assert _has(me, "priority_support") and _has(me, "studio_video") and not _has(me, "extra_storage") and client.get("/me/features", headers=riya).json()["features"]["priority_support"] is True
    h = client.get("/me", headers=riya).json()["handle"].lstrip("@"); other = second_staff(client); assert client.get(f"/people/{h}/special", headers=other).json()["badges"] == [{"name": "Gold", "kind": "ambassador"}]
    client.put("/me/special/badge", headers=riya, json={"show": False}); assert client.get(f"/people/{h}/special", headers=other).json()["badges"] == []
    assert client.post(a + "/suspend", headers=admin, json=WHY).status_code == 400
    assert client.post(a + "/suspend", headers=admin, json={"days": 3, **WHY}).json()["state"] == "paused" and not _has(me, "priority_support")
    assert client.post(a + "/back", headers=admin, json=WHY).json()["state"] == "on" and _has(me, "priority_support")
    assert client.post(a + "/renew", headers=admin, json={"end": now + 5 * DAY, **WHY}).status_code == 409
    assert client.post(a + "/renew", headers=admin, json={"end": now + 30 * DAY, **WHY}).json()["end"] == now + 30 * DAY
    with SessionLocal() as db:
        u = db.get(M.User, me); assert SA.holds(db, u, [lid]) and SA.holds(db, u, []) and not SA.holds(db, u, ["other"])
        assert PG.in_group(db, me, f"special:{lid}") and PG.in_group(db, me, "special:*") and not PG.in_group(db, me, "special:other")
        assert [x["id"] for x in SA._group_names(db, "gol")] == [lid] and SA._group_names(db, "zzz") == []
        assert SA.edition_at(db, me, M.now_ms())[0]["level"] == lid and SA.edition_at(db, me, now - DAY) == []
        assert SA.state(db.get(M.KV, ("special", f"{me}:{e['id']}")).value, u, now + 31 * DAY) == "ended"
    cfg(client, admin, {"features": {"specialAccounts": False}}); assert not _has(me, "priority_support")
    with SessionLocal() as db: assert not PG.in_group(db, me, "special:*")      # the switch is off: nobody is in the group
    assert client.post(p + "/leave", headers=riya).json()["state"] == "left"


def test_asking_papers_and_who_decides(client, admin, riya):
    me = client.get("/me", headers=riya).json()["id"]; _proved(me, True); cfg(client, admin, {"features": {"specialAccounts": True}}); now = M.now_ms(); lid = _level(client, admin, needs={"phone": True, "email": True, "papers": True})
    ask = {"level": lid, "kind": "brand", "words": "I sell sarees and film them"}
    r = client.post("/me/special/ask", headers=riya, json=ask); assert r.status_code == 200, r.text; e = r.json(); a = f"/admin/special/{me}/{e['id']}"
    assert client.post("/me/special/ask", headers=riya, json=ask).status_code == 409 and [x["id"] for x in client.get("/admin/special", headers=admin).json()["items"]] == [e["id"]]
    assert client.post(a + "/allow", headers=riya, json=WHY).status_code == 403 and client.post(a + "/allow", headers=admin, json=WHY).status_code == 400      # a last day is needed
    assert client.post(a + "/allow", headers=admin, json={"end": now + DAY, **WHY}).json()["state"] == "proof"
    assert client.post(a + "/papers", headers=admin, json=WHY).status_code == 409
    with SessionLocal() as db:
        for i, pub in (("e" * 32, False), ("f" * 32, True)): db.merge(M.MediaFile(id=i, owner_id=me, mime="image/png", kind="image", size=10, public=pub))
        db.commit()
    f = lambda c: {"files": [f"/media/{c * 32}.png"]}      # noqa: E731
    assert client.put(f"/me/special/{e['id']}/papers", headers=riya, json=f("f")).status_code == 400 and client.put(f"/me/special/{e['id']}/papers", headers=riya, json=f("e")).status_code == 200
    assert client.post(a + "/papers", headers=admin, json=WHY).json()["state"] == "on" and _has(me, "priority_support")
    assert client.get(f"/admin/special/{me}/{e['id']}/month?month=2026-13", headers=admin).status_code == 400 and client.get(f"/admin/special/{me}/{e['id']}/month", headers=admin).json()["orders"] == 0
    boss = client.get("/me", headers=admin).json()["id"]; _proved(boss, True); assert client.post("/admin/special", headers=admin, json={"who": boss, "level": lid, "kind": "brand", "end": now + DAY, **WHY}).status_code == 403
    assert client.put("/admin/special/levels", headers=admin, json={"items": [], **WHY}).status_code == 409                          # somebody has it


def test_a_month_ends_where_the_edition_ends():
    m, a, b = SA._month("2026-12"); assert (b - a) == 31 * DAY and SA._month("2027-01")[1] == b
