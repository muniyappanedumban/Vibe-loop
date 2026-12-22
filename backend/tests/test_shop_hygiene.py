"""Kitchen hygiene checks (shop_hygiene.py): OFF by default; the admin's days and random check; 6 live photos; RAJI's honest first look;
a person decides each step; a second look is by another person."""
from datetime import timedelta
import pytest
from app import models as M, models_shop as S, shop_hygiene as H
from app.config_resolver import BASE
from app.db import SessionLocal
from app.kvutil import kv_put
from tests.test_shop_admin import R

SID = "sst_hyg1"; SHA = lambda i: f"{i:064x}"      # noqa: E731

@pytest.fixture
def store(client, admin, monkeypatch):
    for k in ("shop", "shopHygiene"): monkeypatch.setitem(BASE["features"], k, True)
    with SessionLocal() as db:
        db.merge(S.ShopStore(id=SID, owner_id="usr_riya", name="Annapoorna Mess", kind="home_food", state="open", state_code="TN", district="TN:dharmapuri", town="Dharmapuri"))
        kv_put(db, H.NS, "rules", {"days": [0, 1, 2, 3, 4, 5, 6], "perWeek": 7, "random": False}); db.commit()
        s = db.get(S.ShopStore, SID); H.due(db, s, int((H._week(M.now_ms()) + timedelta(days=7)).timestamp() * 1000) - 1)
        for k in db.query(M.KV).filter(M.KV.ns == H.CK, M.KV.key.startswith(SID)): k.value = {**k.value, "status": "open", "strike": False, "openAt": M.now_ms() - 60_000}
        db.commit()
    client.put("/admin/shop/places/TN", headers=admin, json={"values": {"shopHygiene": True}, "reason": R})
    yield
    client.put("/admin/shop/places/TN", headers=admin, json={"values": {"shopHygiene": None}, "reason": R})
    with SessionLocal() as db:
        db.query(M.KV).filter(M.KV.ns.in_([H.CK, H.NS])).delete(); db.query(S.ShopStore).filter(S.ShopStore.id == SID).delete(); db.commit()

def test_off_by_default(client, riya):
    assert BASE["features"]["shopHygiene"] is False and "shopHygiene" in H.SA.SERVICES
    assert client.get(f"/shop/stores/{SID}/hygiene", headers=riya).status_code == 404

def test_plan_fixed_and_random():
    wk = H._week(M.now_ms()); r = {**H.DEFAULT, "days": [0, 3], "perWeek": 2, "random": True, "salt": "x"}
    p = H.plan(r, "a", wk); assert [h for _, h in p] in (["fixed", "random"], ["random", "fixed"]) and p == H.plan(r, "a", wk)
    assert all(wk.timestamp() * 1000 <= t < (wk + timedelta(days=7)).timestamp() * 1000 for t, _ in p)
    assert [h for _, h in H.plan({**r, "random": False}, "a", wk)] == ["fixed", "fixed"]

def test_six_photos_first_look_and_a_person_decides(client, riya, admin, store):
    items = client.get(f"/shop/stores/{SID}/hygiene", headers=riya).json()["items"]; assert len(items) == 7
    c = items[0]["id"]; base = f"/shop/stores/{SID}/hygiene/{c}"
    assert client.post(base + "/send", headers=riya).status_code == 422
    for i in range(6):
        assert client.put(f"{base}/photos/{i}", headers=riya, json={"url": f"/media/k{i}.jpg", "sha256": SHA(i + 1), "takenAt": M.now_ms(), "camera": i != 5}).status_code == 200
    assert client.put(f"{base}/photos/1", headers=riya, json={"url": "https://x.test/a.jpg", "sha256": SHA(9), "takenAt": M.now_ms(), "camera": True}).status_code == 422
    raji = client.post(base + "/send", headers=riya).json()["raji"]; assert [f["flag"] for f in raji] == ["gallery"]
    assert client.put(f"{base}/photos/0", headers=riya, json={"url": "/media/z.jpg", "sha256": SHA(1), "takenAt": M.now_ms(), "camera": True}).status_code == 409
    d = f"/admin/shop/desks/hygiene/{c}"
    assert c in {r["id"] for r in client.get("/admin/shop/desks/hygiene?tab=sent", headers=admin).json()["rows"]}
    assert client.post(d, headers=admin, json={"action": "fix", "reason": R}).status_code == 200
    with SessionLocal() as db: assert db.get(S.ShopStore, SID).settings["hygiene"]["strikes"] == 1 and not H.hidden(db.get(S.ShopStore, SID))
    assert client.post(f"{base}/appeal", headers=riya, json={"why": "The bin has a lid now"}).status_code == 200
    assert client.post(d, headers=admin, json={"action": "ok", "reason": R}).status_code == 403      # a second look is by another person
    c2 = items[1]["id"]
    client.put(f"/shop/stores/{SID}/hygiene/{c2}/photos/0", headers=riya, json={"url": "/media/k.jpg", "sha256": SHA(2), "takenAt": M.now_ms(), "camera": True})
    with SessionLocal() as db: k = db.get(M.KV, (H.CK, c2)); assert [f for f in H.first_look(db, SID, c2, k.value) if f["flag"] == "repeat"]
    assert client.post(f"/admin/shop/desks/hygiene/{c2}", headers=admin, json={"action": "block", "reason": R}).status_code == 200
    with SessionLocal() as db: assert H.hidden(db.get(S.ShopStore, SID))

def test_admin_settings(client, admin, store):
    s = "/admin/shop/desks/hygiene"
    assert client.put(s, headers=admin, json={"values": {"slots": "a, b"}, "reason": R}).status_code == 422
    assert client.put(s, headers=admin, json={"values": {"days": "mon, fri", "feePaise": 50000, "hideAfter": 3}, "reason": R}).status_code == 200
    with SessionLocal() as db: r = H.rules(db); assert r["days"] == [0, 4] and r["feePaise"] == 50000 and r["salt"]
