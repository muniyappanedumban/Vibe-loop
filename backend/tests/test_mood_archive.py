"""Old Moods (features.moodArchive): only the person's own, only those posted after they turned it on, and every way out still works."""
import pytest
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from app.routes_chat import purge_moods
from tests.r167_common import kv, on, own_off, u
from tests.test_v6 import upload_png

H = 3600_000; A, SET = "/me/moods/archive", "/me/moods/archive/setting"

def post(c, h, text="hi", **k): r = c.post("/status", headers=h, json={"kind": "text", "text": text, "audience": "public", **k}); assert r.status_code == 200, r.text; return r.json()["id"]
def photo(c, h): f = upload_png(c, h); return post(c, h, "terrace", kind="photo", attachment={"url": f, "kind": "image"}), f.split("/")[-1].split(".")[0]
def age(hours, *ids):
    with SessionLocal() as db:
        for i in ids: db.get(M.Status, i).at = M.now_ms() - hours * H
        db.commit()
def clean():
    with SessionLocal() as db: return purge_moods(db)
def there(i):
    with SessionLocal() as db: return db.get(M.Status, i) is not None
def ids(c, h): return [x["id"] for x in c.get(A, headers=h).json()["items"]]
def turn(c, h, yes=True, **k): return c.put(SET, headers=h, json={"on": yes, **k})

@pytest.fixture
def open_(client, admin): on(client, admin, "moodArchive", "vibeArchive", "statuses", "moodMedia")


def test_off_by_default(client, riya):
    assert BASE["features"]["moodArchive"] is False and client.get(A, headers=riya).status_code == 404 and turn(client, riya).status_code == 404
    assert client.get("/me/moods/rules", headers=riya).json()["archive"] == {"offered": False, "on": False, "kept": 0, "max": 1000, "full": False}

def test_only_mine_only_after_turning_it_on(client, riya, open_):
    one = u(client, "u1"); before = post(client, riya); assert turn(client, riya).json()["on"] is True
    after, (pic, _), his = post(client, riya, "after"), photo(client, riya), post(client, one)
    assert ids(client, riya) == []      # they still show to others; they come when they end
    client.post(f"/status/{after}/view", headers=one, json={"moji": 5}); age(100, before, after, pic, his); clean()
    assert not there(before) and not there(his) and set(ids(client, riya)) == {after, pic}
    for h in (one, riya): assert client.get(f"/status/{after}/mood", headers=h).status_code == 404 and after not in [x["id"] for x in client.get("/status", headers=h).json()]      # ended for everyone, as before
    assert turn(client, one).json()["kept"] == 0; assert client.get(f"{A}/{after}", headers=one).status_code == 404; got = client.delete(f"{A}/{after}", headers=one); assert got.status_code == 404
    x = client.get(f"{A}/{after}", headers=riya).json(); assert (x["views"], x["reactions"]) == (1, 1) and "u1" not in str(x)
    assert client.get(client.get(f"{A}/{pic}", headers=riya).json()["media"]["url"]).status_code == 200

def test_pages_go_back_in_time(client, riya, open_):
    turn(client, riya); all_ = [post(client, riya, str(i)) for i in range(5)]; age(100, *all_)
    a = client.get(f"{A}?limit=2", headers=riya).json(); seen = [x["id"] for x in a["items"]]
    while a["next"]: a = client.get(f"{A}?limit=2&before={a['next']}", headers=riya).json(); seen += [x["id"] for x in a["items"]]
    assert sorted(seen) == sorted(all_) and len(set(seen)) == 5 and client.get(f"{A}?before=x", headers=riya).status_code == 400

def test_delete_one_takes_its_file(client, riya, open_):
    turn(client, riya); s, f = photo(client, riya); got = client.delete(f"{A}/{s}", headers=riya); assert got.status_code == 404      # still showing: deleted from the Mood itself
    age(100, s); clean(); got = client.delete(f"{A}/{s}", headers=riya); assert got.status_code == 200; assert not there(s); assert not kv("mood_kept")
    with SessionLocal() as db: assert db.get(M.MediaFile, f).scan_status == "blocked"

def test_stopping_keeps_or_deletes(client, riya, open_):
    turn(client, riya); old = post(client, riya); age(100, old); assert turn(client, riya, False).json() == {"offered": True, "on": False, "kept": 1, "max": 1000, "full": False}
    new = post(client, riya); age(100, new); clean(); assert not there(new) and ids(client, riya) == [old]
    turn(client, riya); live = post(client, riya); r = turn(client, riya, False, delete=True).json(); assert r["kept"] == 0 and not there(old) and there(live)
    age(100, live); clean(); assert not there(live)

def test_delete_current_leaves_the_kept_ones(client, riya, open_):
    turn(client, riya); old = post(client, riya); age(100, old); now = post(client, riya)
    client.delete("/me/moods", headers=riya); assert there(old) and not there(now) and ids(client, riya) == [old]

def test_staff_off_closes_and_never_deletes(client, admin, riya, open_):
    turn(client, riya); old = post(client, riya); age(100, old); on(client, admin, moodArchive=False)
    assert client.get(A, headers=riya).status_code == 404 and client.get(f"{A}/{old}", headers=riya).status_code == 404
    new = post(client, riya); age(100, new); clean(); assert there(old) and not there(new)
    assert client.get("/me/moods/rules", headers=riya).json()["archive"]["kept"] == 1
    got = client.delete(A, headers=riya); assert got.json()["deleted"] == 1; assert not there(old)

def test_staff_one_person_numbers_and_most(client, admin, riya, open_):
    P = "/admin/moods/archive/person"; turn(client, riya); s, _ = photo(client, riya); n = client.get("/admin/moods/archive", headers=admin).json()
    assert n["people"] == 1 and n["moods"] == 1 and n["bytes"] > 0 and n["off"] == [] and s not in str(n)
    assert client.get("/admin/moods/archive", headers=riya).status_code == 403 and client.put(P, headers=admin, json={"user": "usr_riya", "on": False, "reason": "x"}).status_code == 422
    assert [x["id"] for x in client.put(P, headers=admin, json={"user": "usr_riya", "on": False, "reason": "asked by support"}).json()["off"]] == ["usr_riya"]
    assert client.get(A, headers=riya).status_code == 404 and turn(client, u(client, "u1")).status_code == 200
    assert client.put(P, headers=admin, json={"user": "usr_riya", "on": True, "reason": "asked by support"}).json()["off"] == [] and client.get(A, headers=riya).status_code == 200
    assert client.put("/admin/moods", headers=admin, json={"reason": "smaller archive", "values": {"limits.moodKeepMax": 9}}).status_code == 400
    assert client.put("/admin/moods", headers=admin, json={"reason": "smaller archive", "values": {"limits.moodKeepMax": 10}}).status_code == 200
    more = [post(client, riya, str(i)) for i in range(11)]; assert len(kv("mood_kept")) == 10 and client.get(A, headers=riya).json()["full"] is True
    with SessionLocal() as db: assert db.query(M.Notice).filter(M.Notice.user_id == "usr_riya", M.Notice.route == "OldMoods").count() == 1      # told once
    age(100, *more); clean(); assert there(more[0]) and not there(more[-1])

def test_raji_knows():
    from app.raji_basics import basic
    a = basic("How do I see my old moods?"); assert "Keep my old Moods" in str(a) and "MoodSettings" in str(a)

def test_own_off_of_the_archive(client, riya, open_): turn(client, riya); own_off(client, riya, "moodArchive"); assert client.get(A, headers=riya).status_code == 404

def test_a_reported_one_is_decided_as_before(client, admin, riya, open_):
    turn(client, riya); s, f = photo(client, riya); assert client.post("/reports", headers=u(client, "u1"), json={"target": f"status:{s}", "reason": "Bullying"}).status_code == 200
    age(100, s); clean(); rep = client.get("/admin/moods/reports", headers=admin).json()[0]; assert rep["state"] == "here"
    got = client.delete(f"{A}/{s}", headers=riya); assert got.status_code == 200; assert client.get("/admin/moods/reports", headers=admin).json()[0]["state"] == "held"      # the person deletes it; staff still decide
    s2 = post(client, riya); client.post("/reports", headers=u(client, "u1"), json={"target": f"status:{s2}", "reason": "Bullying"}); age(100, s2); clean()
    r2 = next(x for x in client.get("/admin/moods/reports", headers=admin).json() if x["state"] == "here")
    assert client.patch(f"/admin/reports/{r2['id']}", headers=admin, json={"status": "removed", "reasonCode": "spam"}).status_code == 200 and not there(s2) and not kv("mood_kept")

def test_download_and_erasure(client, riya, open_):
    from app import routes_trust as T
    turn(client, riya); s, f = photo(client, riya); age(2000, s); clean()
    with SessionLocal() as db: assert s in str(T.export_other_tables(db, "usr_riya")[0]["statuses"])
    with SessionLocal() as db: T.purge_user(db, db.get(M.User, "usr_riya"), "system"); db.commit()
    assert not there(s) and not kv("mood_kept") and not kv("mood_keep")
    with SessionLocal() as db: assert (m := db.get(M.MediaFile, f)) is None or m.scan_status == "blocked"

def test_given_back_to_its_own_day(client, admin, riya, open_):
    """An appeal that succeeds: the kept Mood is kept again, on the day it was posted."""
    from app import removed_content as R
    from app.moods import remove
    turn(client, riya); s = post(client, riya); age(500, s)
    with SessionLocal() as db:
        at = db.get(M.Status, s).at
        with R.recording(db) as seen: remove(db, db.get(M.Status, s))
        assert R.save(db, "usr_riya", "Mood", "mood", "staff", seen); db.commit(); assert R.undo(db, "usr_riya", R.items(db, "usr_riya")[0]["id"]); db.commit()
        assert db.get(M.Status, s).at == at
    assert ids(client, riya) == [s]
