"""Load older: hidden ("delete for me") rows must not use up the page, and before+beforeId covers the chat with no gap or repeat."""
from conftest import login


def test_hidden_rows_do_not_shorten_a_page(client, riya):
    other = login(client, "u4@demo.vibeloop.app")
    uid = client.get("/me", headers=other).json()["id"]
    c = client.post("/conv", headers=riya, json={"members": [uid], "title": "Paging"}).json()["id"]
    from app.db import SessionLocal
    from app import models as M
    with SessionLocal() as db:
        conv = db.get(M.Conv, c); me = next(i for i in conv.members if i != uid)
        for i in range(12): db.add(M.ChatMsg(id=f"pg{i:02d}", conv_id=c, sender=me, kind="text", text=str(i), at=1_000 + i // 2))
        db.commit()
    for i in (7, 8, 9, 10, 11): assert client.post(f"/messages/pg{i:02d}/hide", headers=riya).status_code == 200
    got, cur = [], ""
    for _ in range(10):
        page = client.get(f"/conv/{c}/messages?limit=3{cur}", headers=riya).json()
        got = [m["id"] for m in page] + got
        if len(page) < 3: break
        cur = f"&before={page[0]['at']}&beforeId={page[0]['id']}"
    assert got == [f"pg{i:02d}" for i in range(7)]
    # everything hidden: an empty page really means the start of the chat
    for i in range(7): assert client.post(f"/messages/pg{i:02d}/hide", headers=riya).status_code == 200
    assert client.get(f"/conv/{c}/messages?limit=3", headers=riya).json() == []
    # only my copy: the other member still has all twelve
    assert len(client.get(f"/conv/{c}/messages?limit=50", headers=other).json()) == 12
