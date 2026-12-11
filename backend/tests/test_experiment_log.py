"""L1644 / L1649 experiment log: OFF by default, staff only, append-only, and kept after what it was about is gone."""

E = {"key": "polls", "title": "Polls on the home feed", "hypothesis": "Polls raise replies", "result": "neutral",
     "learning": "No change in replies; keep polls in groups only", "reason": "test entry"}


def on(c, admin):
    base = (c.get("/admin/config/layers", headers=admin).json()["layers"].get("base") or {})
    assert c.put("/admin/config/base", headers=admin, json={**base, "features": {**(base.get("features") or {}), "experimentLog": True}}).status_code == 200


def test_off_by_default_and_staff_only(client, admin, riya):
    assert client.get("/admin/experiments/log", headers=admin).status_code == 404
    on(client, admin)
    assert client.post("/admin/experiments/log", headers=riya, json=E).status_code == 403


def test_append_only_and_kept(client, admin):
    on(client, admin)
    e = client.post("/admin/experiments/log", headers=admin, json=E).json()
    assert client.post("/admin/experiments/log", headers=admin, json={**E, "result": "maybe"}).status_code == 422
    n = client.post(f"/admin/experiments/log/{e['id']}/note", headers=admin, json={"text": "Rechecked after a month: same", "reason": "follow up"}).json()
    assert n["learning"] == E["learning"] and [x["text"] for x in n["notes"]] == ["Rechecked after a month: same"]      # the entry itself is unchanged
    assert client.put(f"/admin/experiments/log/{e['id']}", headers=admin, json=E).status_code in (404, 405)            # no edit
    assert client.delete(f"/admin/experiments/log/{e['id']}", headers=admin).status_code in (404, 405)                # no delete
    assert [x["id"] for x in client.get("/admin/experiments/log?key=polls", headers=admin).json()["items"]] == [e["id"]]


def test_a_mistake_is_blanked_by_two_staff(client, admin):
    from tests.conftest import login
    from app import models as M
    from app.db import SessionLocal
    on(client, admin)
    two = login(client, "u2@demo.vibeloop.app")
    with SessionLocal() as db: db.get(M.User, client.get("/me", headers=two).json()["id"]).role = "ops_admin"; db.commit()
    e = client.post("/admin/experiments/log", headers=admin, json={**E, "evidence": "Asked Ravi on 98765 43210"}).json()
    assert client.post(f"/admin/experiments/log/{e['id']}/redact", headers=admin, json={"field": "evidence", "reason": "a person's number"}).status_code == 200
    assert client.post(f"/admin/experiments/log/{e['id']}/redact/approve", headers=admin, json={"reason": "fine by me"}).status_code == 403      # not the asker
    out = client.post(f"/admin/experiments/log/{e['id']}/redact/approve", headers=two, json={"reason": "checked"}).json()
    assert out["evidence"] == "[removed]" and out["learning"] == E["learning"] and out["redacted"][0]["field"] == "evidence"
    assert client.post(f"/admin/experiments/log/{e['id']}/redact/approve", headers=two, json={"reason": "again"}).status_code == 409
    assert all("by" not in (x.get("redactPending") or {}) for x in client.get("/admin/experiments/log", headers=admin).json()["items"])
