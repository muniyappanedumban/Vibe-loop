"""LifeReel: owner-only live stats, PDF, snapshot sharing (sections, audience, expiry), send to chat."""
from app.db import SessionLocal
from app import models as M
from tests.test_v6 import u  # noqa: F401


def test_live_stats_and_pdf(client, riya):
    a1 = u(client, "u1")
    p = client.post("/posts", headers=riya, json={"kind": "thought", "text": "chai #morning", "place": "RS Puram", "tags": ["morning"]}).json()
    client.post(f"/posts/{p['id']}/react", headers=a1, json={"key": "heart"})
    d = client.get("/me/lifereel?period=all", headers=riya).json()
    assert d["glow"]["drops"] >= 1 and d["glow"]["reactions"] >= 1 and "RS Puram" in d["places"]["top"] and d["you"]["handle"] == "@riya.makes"
    assert d["credit"].startswith("A product of Dendo")
    r = client.get("/me/lifereel.pdf?period=year", headers=riya)
    assert r.status_code == 200 and r.headers["content-type"] == "application/pdf" and r.content[:5] == b"%PDF-" and len(r.content) > 1500


def test_share_friends_only_sections_and_delete(client, riya):
    s = client.post("/me/lifereel/share", headers=riya, json={"period": "all", "sections": ["glow", "friends"], "audience": "friends"}).json()
    friend, stranger = u(client, "u1"), u(client, "u2")                     # u1 is riya's friend, u2 is not
    v = client.get(f"/lifereel/{s['id']}", headers=friend).json()
    assert "glow" in v and "hush" not in v and "places" not in v          # only the chosen sections travel
    assert client.get(f"/lifereel/{s['id']}", headers=stranger).status_code == 404
    assert client.get(f"/lifereel/{s['id']}.pdf", headers=friend).content[:5] == b"%PDF-"
    assert any(x["id"] == s["id"] for x in client.get("/me/lifereel/shares", headers=riya).json())
    assert client.delete(f"/me/lifereel/shares/{s['id']}", headers=friend).status_code == 404     # not the owner
    assert client.delete(f"/me/lifereel/shares/{s['id']}", headers=riya).status_code == 200
    assert client.get(f"/lifereel/{s['id']}", headers=friend).status_code == 404


def test_link_share_expiry_and_send_to_chat(client, riya):
    s = client.post("/me/lifereel/share", headers=riya, json={"sections": ["glow"], "audience": "link"}).json()
    assert client.get(f"/lifereel/{s['id']}", headers=u(client, "u2")).status_code == 200      # link: any signed-in user
    m = client.post(f"/me/lifereel/shares/{s['id']}/send", headers=riya, json={"convId": "cv_u1"}).json()
    assert m["ref"]["type"] == "lifereel" and m["ref"]["id"] == s["id"]
    db = SessionLocal(); k = db.get(M.KV, ("lifereel", s["id"])); k.value = {**k.value, "expiresAt": 1}; db.commit(); db.close()
    assert client.get(f"/lifereel/{s['id']}", headers=riya).status_code == 404


def test_switch_off(client, riya, admin):
    client.put("/admin/config/base", headers=admin, json={"features": {"lifeReel": False}})
    assert client.get("/me/lifereel", headers=riya).status_code == 403
