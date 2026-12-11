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
