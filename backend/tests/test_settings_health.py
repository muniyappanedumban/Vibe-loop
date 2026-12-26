"""R67 settings health: staff only, switch OFF by default, finds what can't work, never shows a key's value, changes nothing."""
from app import models as M
from app.db import SessionLocal


def _feats(client, admin, **f):
    r = client.put("/admin/config/base", headers=admin, json={"features": f}); assert r.status_code == 200, r.text


def _ids(client, admin):
    r = client.get("/admin/settings/health", headers=admin); assert r.status_code == 200, r.text
    return {x["id"]: x for x in r.json()["items"]}, r


def test_staff_only_and_off_by_default(client, admin, riya):
    assert client.get("/admin/settings/health").status_code in (401, 403)
    assert client.get("/admin/settings/health", headers=riya).status_code == 403
    assert client.get("/admin/settings/health", headers=admin).status_code == 404


def test_finds_what_cannot_work_and_never_shows_a_key(client, admin):
    _feats(client, admin, settingsHealth=True, calls=False, groupCalls=True, places=True)
    assert "key:maps" not in _ids(client, admin)[0]                             # our own map needs no key
    _feats(client, admin, settingsHealth=True, calls=False, groupCalls=True, places=True, mapGoogle=True)
    ids, _ = _ids(client, admin)
    assert "calls" in ids["depends:groupCalls"]["detail"] and ids["depends:groupCalls"]["level"] == "problem"
    assert "key:maps" in ids and "key:turn" not in ids                          # calls are off: no relay needed
    secret = "maps-secret-value-4321"
    client.put("/admin/integrations", headers=admin, json={"maps": {"key": secret}})
    ids, r = _ids(client, admin); assert "key:maps" not in ids and secret not in r.text and "4321" not in r.text
    _feats(client, admin, settingsHealth=True, calls=True, groupCalls=True)
    ids, _ = _ids(client, admin); assert "depends:groupCalls" not in ids and "key:turn" in ids


def test_money_contradictions(client, admin):
    _feats(client, admin, settingsHealth=True, money=False, subscriptions=True)
    ids, _ = _ids(client, admin); assert "subscriptions" in ids["money:master"]["detail"] and "money:plans" not in ids
    _feats(client, admin, settingsHealth=True, money=True, subscriptions=True)
    db = SessionLocal()
    for p in db.query(M.Plan): p.active = False
    db.commit(); n = db.query(M.Audit).count(); db.close()
    ids, r = _ids(client, admin); assert "money:master" not in ids and "money:plans" in ids
    assert r.json()["problems"] == sum(x["level"] == "problem" for x in ids.values())
    db = SessionLocal(); assert db.query(M.Audit).count() == n; db.close()      # looking writes nothing
