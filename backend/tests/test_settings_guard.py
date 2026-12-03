"""An old admin page never undoes somebody else's save, and only finance changes the money switches, whichever way is used (vibeloop1, 3 Dec 2026)."""
from concurrent.futures import ThreadPoolExecutor
import pytest
from app import models as M
from app.db import SessionLocal
from tests.test_admin_roles import as_role

def get(c, h): return c.get("/admin/config/layers", headers=h).json()
def base(c, h): return get(c, h)["layers"].get("base") or {}
def put(c, h, body, layer="base", **q): return c.put(f"/admin/config/{layer}", headers=h, json=body, params=q)
def feats(b, **kw): return {**b, "features": {**(b.get("features") or {}), **kw}}
def money(c, admin, on): r = c.put("/admin/money/settings", headers=admin, json={"money": on}); assert r.status_code == 200, r.text
def refused(r): assert r.status_code == 403 and r.json()["detail"]["code"] == "money_switch", r.text; return r.json()["detail"]["switches"]

def test_old_page_cannot_undo(client, admin):
    money(client, admin, True); old = get(client, admin); money(client, admin, False)
    r = put(client, admin, feats(old["layers"]["base"], blog=False), was=old["tags"]["base"])
    assert r.status_code == 409 and r.json()["detail"]["code"] == "settings_changed" and base(client, admin)["features"]["money"] is False
    now = get(client, admin); assert r.json()["detail"]["tag"] == now["tags"]["base"]
    assert put(client, admin, feats(now["layers"]["base"], blog=False), was=now["tags"]["base"]).status_code == 200

def test_same_content_same_tag_and_other_layers_do_not_matter(client, admin):
    t = get(client, admin); b = t["layers"]["base"]
    assert put(client, admin, dict(reversed(list(b.items())))).status_code == 200 and get(client, admin)["tags"]["base"] == t["tags"]["base"]
    assert put(client, admin, {"features": {"blog": False}}, layer="role:moderator", was="none").status_code == 200
    assert put(client, admin, {"features": {"blog": True}}, layer="role:moderator", was="none").status_code == 409
    assert put(client, admin, b, was=t["tags"]["base"]).status_code == 200

def test_two_saves_at_once_only_one_passes(client, admin):
    t = get(client, admin)
    with ThreadPoolExecutor(6) as ex: codes = list(ex.map(lambda i: put(client, admin, feats(t["layers"]["base"], blog=bool(i % 2), news=i > 2, live=i in (0, 5)), was=t["tags"]["base"]).status_code, range(6)))
    assert codes.count(200) == 1 and codes.count(409) == 5, codes

@pytest.mark.parametrize("how", ["put", "left_out", "country", "role", "user", "draft", "rollback", "delete"])
def test_config_staff_cannot_change_money_by_any_way(client, admin, how):
    money(client, admin, False); h = as_role(client, "ops_admin"); b = base(client, admin)
    if how == "put": r = put(client, h, feats(b, money=True))
    elif how == "left_out": r = put(client, h, {**b, "features": {k: v for k, v in b["features"].items() if k != "money"}})
    elif how in ("country", "role", "user"): r = put(client, h, {"features": {"money": True}}, layer={"country": "country:IN", "role": "role:moderator", "user": "user:u2"}[how])
    elif how == "draft":
        assert client.put("/admin/config/base/draft", headers=admin, json=feats(b, money=True)).status_code == 200
        r = client.post("/admin/config/base/publish", headers=h, json={"reason": "go live now"})
    elif how == "rollback":
        assert put(client, admin, feats(b, money=True)).status_code == 200; assert put(client, admin, b).status_code == 200
        v = client.get("/admin/config/base/history", headers=admin).json()[0]["version"]; r = client.post(f"/admin/config/base/rollback/{v}", headers=h)
    else:
        assert put(client, admin, {"features": {"money": False}}, layer="country:IN").status_code == 200; r = client.delete("/admin/config/country:IN", headers=h)
    assert refused(r) == ["money"] and base(client, admin)["features"]["money"] is False

def test_config_staff_still_save_the_rest(client, admin):
    money(client, admin, True); h = as_role(client, "ops_admin"); r = put(client, h, feats(base(client, h), blog=False)); assert r.status_code == 200, r.text
    assert base(client, admin)["features"]["money"] is True and base(client, admin)["features"]["blog"] is False

def test_finance_changes_money_the_proper_way(client, admin):
    money(client, admin, False); h = as_role(client, "finance_admin"); money(client, h, True); assert base(client, admin)["features"]["money"] is True

def test_schedules_modes_holds_and_bulk(client, admin):
    h = as_role(client, "ops_admin"); why = {"reason": "testing this"}; item = {"key": "m1", "feature": "money", "on": True, "startAt": M.now_ms()}
    refused(client.put("/admin/feature-schedules", headers=h, json=[item])); assert client.put("/admin/feature-schedules", headers=admin, json=[item]).status_code == 200
    refused(client.put("/admin/feature-schedules", headers=h, json=[])); other = {**item, "key": "m2", "feature": "blog"}
    assert client.put("/admin/feature-schedules", headers=h, json=[item, other]).status_code == 200
    assert client.put("/admin/features/modes/money", headers=h, json={"mode": "off", **why}).status_code == 200      # stopping is for everybody with the page
    refused(client.put("/admin/features/modes/money", headers=h, json={"mode": "on", **why})); refused(client.post("/admin/features/bulk", headers=h, json={"mode": "on", "keys": ["blog", "money"], **why}))
    refused(client.post("/admin/features/history/money/rollback", headers=h, json={"index": 0, **why}))
    assert client.put("/admin/features/holds/money", headers=h, json={"kind": "legal", **why}).status_code == 200; refused(client.request("DELETE", "/admin/features/holds/money", headers=h, json=why))
    assert client.put("/admin/features/rollouts/money", headers=h, json={"pct": 50, **why}).status_code == 200; refused(client.post("/admin/features/rollouts/money/submit", headers=h, json=why))
