"""R67: many switches at once, all or none; "on" only lifts an admin's OFF."""
from app.db import SessionLocal
from app.feature_registry import NEVER_LIFTED, modes

URL = "/admin/features/bulk"


def now():
    with SessionLocal() as db: return modes(db)


def test_off_and_back_with_a_history_entry_each(client, admin, riya):
    send = lambda **b: client.post(URL, headers=admin, json={"reason": "testing many at once", **b})  # noqa: E731
    assert client.post(URL, headers=riya, json={"keys": ["loops"], "mode": "off", "reason": "testing many"}).status_code == 403
    r = send(keys=["loops", "insights", "loops"], mode="off"); assert r.status_code == 200 and r.json() == {"changed": ["loops", "insights"], "unchanged": []}, r.text
    assert now()["loops"]["mode"] == now()["insights"]["mode"] == "off"
    r = send(keys=["loops", "insights", "catalog"], mode="on").json(); assert r == {"changed": ["loops", "insights"], "unchanged": ["catalog"]} and not {"loops", "insights"} & set(now())
    h = client.get("/admin/features/switch/loops", headers=admin).json()["history"]; assert [x["reason"] for x in h[:2]] == ["testing many at once"] * 2


def test_all_or_none(client, admin):
    before = now()
    for b in ({"keys": ["loops", "no_such_switch_z"], "mode": "off"}, {"keys": ["loops", sorted(NEVER_LIFTED)[0]], "mode": "off"}, {"keys": [], "mode": "off"}, {"keys": ["loops"], "mode": "read_only"}, {"keys": "loops", "mode": "off"}):
        assert client.post(URL, headers=admin, json={"reason": "testing many at once", **b}).status_code in (400, 404, 422), b
    assert client.post(URL, headers=admin, json={"keys": ["loops"], "mode": "off"}).status_code in (400, 422)
    assert now() == before
