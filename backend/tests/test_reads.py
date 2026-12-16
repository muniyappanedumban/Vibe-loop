"""Read and save, 16 Dec: long stories with their reading time, parts of a board, what is known about me. OFF; only what a person may see; only their own."""
import pytest
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from app.reads import minutes, split_title
from tests.conftest import login

STORY = "The long way home\n" + "We walked along the river and talked about the old days. " * 40

@pytest.fixture
def on(monkeypatch):
    for k in ("reads", "readsPage", "boardParts", "knownAboutMe"): assert BASE["features"][k] is False; monkeypatch.setitem(BASE["features"], k, True)

def story(uid, text=STORY, **k):
    with SessionLocal() as db: p = M.Post(author_id=uid, kind="thought", text=text, **k); db.add(p); db.commit(); return p.id

def test_title_and_time():
    assert split_title(STORY)[0] == "The long way home" and not split_title(STORY)[1].startswith("The long way") and minutes(STORY) == 2
    t, b = split_title("One sentence here. " * 60); assert t == "One sentence here." and b.startswith("One sentence") and len(split_title("word " * 200)[0]) <= 89

def test_off(client, riya):
    assert all(client.get(p, headers=riya).status_code == 404 for p in ("/reads", "/reads/x", "/me/known", "/collections/x/board"))

def test_reads(client, riya, on):
    friend = login(client, "u1@demo.vibeloop.app"); me = client.get("/me", headers=riya).json()["id"]
    a = story("u1", tags=["#travel"], audience="public"); short = story("u1", "Short one", audience="public"); gone = story("u1", audience="public", hidden=True)
    r = client.get("/reads", headers=riya).json(); ids = [x["id"] for x in r["items"]]; assert a in ids and short not in ids and gone not in ids
    c = next(x for x in r["items"] if x["id"] == a); assert c["title"] == "The long way home" and c["minutes"] == 2 and c["by"]["id"] == "u1" and "travel" in c["topics"] and "email" not in c["by"]
    assert a in [x["id"] for x in client.get("/reads?topic=travel", headers=riya).json()["items"]] and a not in [x["id"] for x in client.get("/reads?topic=cooking", headers=riya).json()["items"]]
    one = client.get(f"/reads/{a}", headers=riya).json(); assert one["body"].startswith("We walked") and one["mine"] is False and client.get(f"/reads/{short}", headers=riya).status_code == 404 and client.get(f"/reads/{gone}", headers=riya).status_code == 404
    with SessionLocal() as db: db.add(M.Edge(user_id=me, kind="block", target="u1")); db.commit()
    try: assert a not in [x["id"] for x in client.get("/reads", headers=riya).json()["items"]] and client.get(f"/reads/{a}", headers=riya).status_code == 404
    finally:
        with SessionLocal() as db: db.execute(M.Edge.__table__.delete().where(M.Edge.user_id == me, M.Edge.kind == "block", M.Edge.target == "u1")); db.commit()
    for i in range(14): story("u1", f"Part {i}\n" + "long words here. " * 60, audience="public")
    p1 = client.get("/reads", headers=riya).json(); p2 = client.get(f"/reads?before={p1['next']}", headers=riya).json(); assert len(p1["items"]) == 12 and p2["items"] and not {x["id"] for x in p1["items"]} & {x["id"] for x in p2["items"]}

def test_board_parts(client, riya, admin, on):
    a, b = story("usr_riya"), story("usr_riya"); cid = client.post("/collections", headers=riya, json={"name": "Goa"}).json()["id"]; B = f"/collections/{cid}"
    for p in (a, b): client.post(f"{B}/items", headers=riya, json={"postId": p})
    v = client.put(f"{B}/parts", headers=riya, json={"parts": [{"name": " Food "}, {"name": "Beaches"}]}).json(); food = v["parts"][0]; assert food["name"] == "Food"
    assert client.put(f"{B}/items/{a}/part", headers=riya, json={"part": food["id"]}).json()["of"] == {a: food["id"]} and client.put(f"{B}/items/{a}/part", headers=riya, json={"part": "nope"}).status_code == 404 and client.put(f"{B}/items/zzz/part", headers=riya, json={"part": food["id"]}).status_code == 404
    g = client.get(f"{B}/board", headers=riya).json(); assert {p["id"] for p in g["posts"]} == {a, b} and g["of"] == {a: food["id"]}
    for m, u, j in (("get", "/board", None), ("put", "/parts", {"parts": []}), ("put", f"/items/{a}/part", {"part": None})): assert client.request(m, B + u, headers=admin, json=j).status_code == 404      # somebody else's board
    assert client.put(f"{B}/parts", headers=riya, json={"parts": [{"id": food["id"], "name": "Eating out"}]}).json()["of"] == {a: food["id"]} and client.put(f"{B}/parts", headers=riya, json={"parts": []}).json()["of"] == {}
    assert client.put(f"{B}/parts", headers=riya, json={"parts": [{"name": " "}]}).status_code == 422 and client.put(f"{B}/parts", headers=riya, json={"parts": [{"name": "x"}] * 13}).status_code == 422

def test_known_about_me(client, riya, on):
    r = client.get("/me/known", headers=riya).json()["items"]; by = {x["name"]: x for x in r}; me = client.get("/me", headers=riya).json()
    assert by["Name and username"]["what"].endswith("@" + me["handle"]) and "Posts" in by and "Phones and browsers that are signed in" in by and all(x["who"] for x in r)
    with SessionLocal() as db: mail = db.get(M.User, me["id"]).email
    assert mail not in str(r) and "password" not in str(r).lower()      # shown half hidden, as on the other pages

def test_parts_go_with_the_board(client, riya, on):
    from app.erase_extra import _board_parts
    cid = client.post("/collections", headers=riya, json={"name": "Old"}).json()["id"]; client.put(f"/collections/{cid}/parts", headers=riya, json={"parts": [{"name": "Amma"}]})
    with SessionLocal() as db:
        db.merge(M.KV(ns="boardparts", key="gone", value={"parts": []})); db.commit(); _board_parts(db, "nobody"); assert db.get(M.KV, ("boardparts", cid)) and not db.scalar(M.KV.__table__.select().where(M.KV.ns == "boardparts", M.KV.key == "gone"))
        _board_parts(db, db.get(M.Collection, cid).owner_id); assert db.scalar(M.KV.__table__.select().where(M.KV.ns == "boardparts", M.KV.key == cid)) is None; db.rollback()

def test_moving_wallpaper(client, riya, monkeypatch):
    cid = client.get("/bootstrap", headers=riya).json()["convs"][0]["id"]; me = client.get("/me", headers=riya).json()["id"]
    with SessionLocal() as db:
        for i, o, s in (("mwok", me, 8), ("mwlong", me, 30), ("mwother", "u1", 5)): db.merge(M.MediaFile(id=i + "00000000", owner_id=o, mime="video/mp4", size=1, kind="video", duration_sec=s, scan_status="clean"))
        db.commit()
    put = lambda n: client.patch(f"/conv/{cid}", headers=riya, json={"wallpaper": f"video:/media/{n}00000000.mp4"})  # noqa: E731
    assert put("mwok").status_code == 404; monkeypatch.setitem(BASE["features"], "movingWallpaper", True); r = put("mwok"); assert r.status_code == 200, r.text
    assert put("mwlong").status_code == 400 and put("mwother").status_code == 400; c = next(x for x in client.get("/bootstrap", headers=riya).json()["convs"] if x["id"] == cid); assert c["wallpaper"].startswith("video:") and "mwok" in (c["wallpaperUrl"] or "")
