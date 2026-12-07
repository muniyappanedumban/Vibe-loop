"""Curated #026: search inside one conversation — scoped to that chat, and only chats you're in."""
from tests.test_v6 import u


def test_search_scoped_to_one_chat(client, riya):
    hit = client.get("/search/messages?q=sip", headers=riya).json()
    assert hit and all(m["convId"] for m in hit)
    conv = hit[0]["convId"]
    inside = client.get(f"/search/messages?q=sip&convId={conv}", headers=riya).json()
    assert inside and all(m["convId"] == conv for m in inside)
    other = next(c["id"] for c in client.get("/conv", headers=riya).json() if c["id"] != conv)
    assert all(m["convId"] == other for m in client.get(f"/search/messages?q=sip&convId={other}", headers=riya).json())
    # someone who isn't in the chat can't search it (same answer as a missing chat)
    assert client.get(f"/search/messages?q=sip&convId={conv}", headers=u(client, "u2")).status_code == 404


def test_search_filters_sender_date_type(client, riya):
    """Curated #022: filters by person, date and kind; filters alone (no text) are allowed."""
    from tests.test_hush_media import upload_png
    img = upload_png(client, riya)
    client.post("/conv/cv_u1/messages", headers=riya, json={"id": "sf-img-1", "attachment": {"url": img}})
    client.post("/conv/cv_u1/messages", headers=riya, json={"id": "sf-link-1", "text": "see https://example.org/menu"})
    u1 = u(client, "u1"); client.post("/conv/cv_u1/messages", headers=u1, json={"id": "sf-u1-1", "text": "menu from u1"})
    assert client.get("/search/messages", headers=riya).status_code == 400                      # nothing to search
    media = client.get("/search/messages?type=media&convId=cv_u1", headers=riya).json()
    assert "sf-img-1" in [m["id"] for m in media] and all((m["attachment"] or {}).get("kind") in ("image", "video") for m in media)
    links = [m["id"] for m in client.get("/search/messages?type=link&q=menu", headers=riya).json()]
    assert "sf-link-1" in links and "sf-u1-1" not in links
    mine = [m["id"] for m in client.get("/search/messages?q=menu&sender=me", headers=riya).json()]
    assert "sf-link-1" in mine and "sf-u1-1" not in mine
    assert client.get("/search/messages?q=menu&since=99999999999999", headers=riya).json() == []


def test_a_locked_chat_is_searched_only_from_inside(client, riya):
    from app import models as M
    from app.db import SessionLocal
    def lock(cid, on):
        with SessionLocal() as db:
            c = db.get(M.Conv, cid); st = {k: dict(v) for k, v in (c.state or {}).items()}; st["usr_riya"] = {**st.get("usr_riya", {}), "locked": on}; c.state = st; db.commit()
    client.post("/conv/cv_u1/messages", headers=riya, json={"id": "lk-1", "text": "zebracrossing"})
    ids = lambda q: [m["id"] for m in client.get("/search/messages?q=zebracrossing" + q, headers=riya).json()]
    assert ids("") == ["lk-1"]
    lock("cv_u1", True)
    try: assert ids("") == [] and ids("&convId=cv_u1") == ["lk-1"]
    finally: lock("cv_u1", False)
    assert ids("") == ["lk-1"]
