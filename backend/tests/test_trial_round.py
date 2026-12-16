"""Trial videos (features.trialVideo OFF) and round video messages (features.roundVideo OFF)."""
import pytest
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from app.routes_chat import open_dm
from tests.conftest import login
from tests.test_v6 import upload_png
pytestmark = pytest.mark.usefixtures("dated")

def on(mp, *keys):
    from app.cache import cache
    for k in keys: mp.setitem(BASE["features"], k, True)
    mp.setattr("app.adult.is_known_adult", lambda u, *a: True); cache.clear()
def video(client, h):
    """An uploaded picture's row turned into a clip: the rules read the row, not the bytes."""
    url = upload_png(client, h)
    with SessionLocal() as db: f = db.get(M.MediaFile, url.split("/")[-1].split(".")[0]); f.kind, f.mime, f.duration_sec = "video", "video/mp4", 8.0; db.commit()
    return url
def mail(uid):
    with SessionLocal() as db: return db.get(M.User, uid).email
def follow(a, b, at):
    with SessionLocal() as db: db.merge(M.Edge(user_id=a, kind="follow", target=b, at=at)); db.commit()
def unfollow(a, b):
    with SessionLocal() as db:
        if e := db.get(M.Edge, (a, "follow", b)): db.delete(e)
        for k in ((a, b), (b, a)):
            if f := db.get(M.Friend, k): db.delete(f)
        db.commit()
def post(client, h, url, **x): return client.post("/posts", headers=h, json={"kind": "motion", "text": "Dosa at 7 am", "mediaUrl": url, "audience": "trial", **x})
def sees(client, h, pid): return client.get(f"/posts/{pid}", headers=h).status_code

def test_trial_off_and_rules(client, riya, monkeypatch):
    u = video(client, riya); assert post(client, riya, u).status_code == 403
    on(monkeypatch, "trialVideo")
    assert post(client, riya, upload_png(client, riya), kind="photo").status_code == 400

def test_trial_new_people_only_then_everyone(client, riya, monkeypatch):
    on(monkeypatch, "trialVideo"); fan, new = login(client, mail("u2")), login(client, mail("u3"))
    for x in ("u2", "u3"): unfollow(x, "usr_riya")
    follow("u2", "usr_riya", M.now_ms() - 60_000)
    r = post(client, riya, video(client, riya)); assert r.status_code == 200, r.text
    pid = r.json()["id"]; assert r.json()["audience"] == "trial"
    assert sees(client, fan, pid) == 404 and sees(client, new, pid) == 200 and sees(client, riya, pid) == 200
    shown = client.get(f"/posts/{pid}", headers=new).json(); assert (shown.get("post") or shown).get("audience") != "trial"
    assert pid not in [p["id"] for p in client.get("/users/usr_riya/posts", headers=new).json()["items"]] and pid in [p["id"] for p in client.get("/users/me/posts", headers=riya).json()["items"]]
    follow("u3", "usr_riya", M.now_ms() + 1000); assert sees(client, new, pid) == 200      # followed because of it: keeps it
    t = next(x for x in client.get("/me/trials", headers=riya).json()["items"] if x["id"] == pid); assert t["state"] == "running" and t["compared"] is None
    assert client.post(f"/posts/{pid}/trial/share", headers=new).status_code == 404
    assert client.post(f"/posts/{pid}/trial/share", headers=riya).json()["audience"] == "public" and sees(client, fan, pid) == 200
    assert client.post(f"/posts/{pid}/trial/end", headers=riya).status_code == 404
    for x in ("u2", "u3"): unfollow(x, "usr_riya")

def test_trial_time_over_and_end(client, riya, monkeypatch):
    on(monkeypatch, "trialVideo"); new = login(client, mail("u3")); unfollow("u3", "usr_riya"); pid = post(client, riya, video(client, riya)).json()["id"]; assert sees(client, new, pid) == 200
    with SessionLocal() as db: r = db.get(M.KV, ("trialvid", pid)); r.value = {**r.value, "until": M.now_ms() - 1}; db.commit()
    assert sees(client, new, pid) == 404 and next(x for x in client.get("/me/trials", headers=riya).json()["items"] if x["id"] == pid)["state"] == "over"
    assert client.post(f"/posts/{pid}/trial/end", headers=riya).json()["audience"] == "quiet" and sees(client, riya, pid) == 200

def test_round_video(client, riya, monkeypatch):
    with SessionLocal() as db: cid = open_dm(db, db.get(M.User, "usr_riya"), db.get(M.User, "usr_admin")).id; db.commit()
    v = video(client, riya); send = lambda url: client.post(f"/conv/{cid}/messages", headers=riya, json={"text": "", "kind": "file", "round": True, "attachment": {"url": url}})
    assert send(v).status_code == 403
    on(monkeypatch, "roundVideo"); r = send(v); assert r.status_code == 200, r.text
    assert r.json()["round"] is True and send(upload_png(client, riya)).status_code == 400
    with SessionLocal() as db: f = db.get(M.MediaFile, v.split("/")[-1].split(".")[0]); f.duration_sec = 61.0; db.commit()
    assert send(v).status_code == 400
