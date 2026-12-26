# EM-17-086/087 followers/following lists: counts match, search, private + block rules, no last-seen leak.
from tests.conftest import login

def test_follow_lists(client, riya, admin):
    me = client.get("/me", headers=riya).json()["id"]; ad = client.get("/me", headers=admin).json()["id"]
    if not client.get(f"/users/{me}/followers", headers=admin).json()["items"] or ad not in [x["id"] for x in client.get(f"/users/{me}/followers", headers=admin).json()["items"]]:
        client.post(f"/edges/follow/{me}", headers=admin)
    r = client.get(f"/users/{me}/followers", headers=riya).json()
    assert ad in [x["id"] for x in r["items"]] and r["total"] >= 1 and all("lastSeen" not in x for x in r["items"])
    h = next(x["handle"] for x in r["items"] if x["id"] == ad)
    assert [x["id"] for x in client.get(f"/users/{me}/followers?q={h.lstrip('@')}", headers=riya).json()["items"]] == [ad]
    assert me in [x["id"] for x in client.get(f"/users/{ad}/following", headers=riya).json()["items"]]
    client.post(f"/edges/block/{ad}", headers=riya)
    assert client.get(f"/users/{me}/followers", headers=admin).status_code == 404
    assert ad not in [x["id"] for x in client.get(f"/users/{me}/followers", headers=riya).json()["items"]]
    client.post(f"/edges/block/{ad}", headers=riya, json={"on": False})   # said in words: a bare repeat doesn't unblock


def test_the_number_on_the_profile_is_the_length_of_the_list(client, riya, admin):
    """Found on the phone, 26 Dec: "Following 3" over a list of one. A closed account is on neither, and nobody is asked for one by one."""
    from sqlalchemy import event
    from app import models as M
    from app.db import SessionLocal, engine
    me = client.get("/me", headers=riya).json()["id"]; ids = [f"usr_fl{i}" for i in range(6)]
    with SessionLocal() as db:
        for i, x in enumerate(ids): db.merge(M.User(id=x, email=f"{x}@t.local", handle=f"@{x}", name=f"Fl {i}", password_hash="!", suspended=i == 0, settings={"deletedAt": 5} if i == 0 else {}))
        db.flush()
        for x in ids: db.merge(M.Edge(user_id=x, kind="follow", target=me)); db.merge(M.Edge(user_id=me, kind="follow", target=x))
        db.commit()
    try:
        asked = []; hear = lambda c, cur, sql, *a: asked.append(sql)  # noqa: E731
        event.listen(engine, "before_cursor_execute", hear)
        try: fs = client.get(f"/users/{me}/followers", headers=riya).json()
        finally: event.remove(engine, "before_cursor_execute", hear)
        assert len([s for s in asked if "FROM users" in s]) < 12, len(asked)      # not one question for each person
        fg = client.get(f"/users/{me}/following", headers=riya).json(); p = client.get("/users/me/posts", headers=riya).json()["user"]
        assert ids[0] not in [x["id"] for x in fs["items"] + fg["items"]] and set(ids[1:]) <= {x["id"] for x in fs["items"]}
        assert (p["followers"], p["following"]) == (fs["total"], fg["total"])
        assert client.get("/me/followers-count", headers=riya).json()["followers"] == fs["total"]
        assert client.get(f"/users/{me}/followers?q=fl%203", headers=riya).json()["total"] == 1 and client.get(f"/users/{me}/followers?q=%25", headers=riya).json()["total"] == 0
        client.post(f"/edges/block/{ids[1]}", headers=riya, json={"on": True}); p = client.get("/users/me/posts", headers=riya).json()["user"]
        assert p["followers"] == client.get(f"/users/{me}/followers", headers=riya).json()["total"]
    finally:
        with SessionLocal() as db:
            from sqlalchemy import delete
            db.execute(delete(M.Edge).where(M.Edge.user_id.in_(ids) | M.Edge.target.in_(ids))); db.commit()
