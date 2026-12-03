"""A phone that times out on /complete retries while the first call is still working. Old code: FileNotFoundError (500)."""
import os
import threading

PNG = b"\x89PNG\r\n\x1a\n" + b"\0" * 64


def _upload(client, h):
    sid = client.post("/uploads", headers=h, json={"filename": "a.png", "size": len(PNG), "mime": "image/png"}).json()["uploadId"]
    assert client.put(f"/uploads/{sid}/chunk?offset=0", headers=h, content=PNG).status_code == 200
    return sid


def test_overlapping_complete_makes_one_file(client, riya, monkeypatch):
    from app import routes_trust
    sid = _upload(client, riya); real = routes_trust.on_new_media; got = []

    def slow(*a, **k):
        if not got:   # the first call is mid-way: the part file has already been moved
            got.append(None)
            def again():
                try: got[0] = client.post(f"/uploads/{sid}/complete", headers=riya)
                except Exception as e: got[0] = e
            t = threading.Thread(target=again); t.start(); t.join(20); assert not t.is_alive()
        return real(*a, **k)
    monkeypatch.setattr(routes_trust, "on_new_media", slow)
    first = client.post(f"/uploads/{sid}/complete", headers=riya)
    assert first.status_code == 200
    assert getattr(got[0], "status_code", got[0]) == 429 and got[0].headers["retry-after"] == "5"
    later = client.post(f"/uploads/{sid}/complete", headers=riya)
    assert later.status_code == 200 and later.json()["url"] == first.json()["url"]


def test_a_finish_that_died_half_way_lets_the_client_start_again(client, riya):
    from app.routes_uploads import part_path
    sid = _upload(client, riya); os.remove(part_path(sid))
    assert client.post(f"/uploads/{sid}/complete", headers=riya).status_code == 404
    assert client.get(f"/uploads/{sid}", headers=riya).status_code == 404   # the app sees this and uploads again


def test_a_finisher_that_takes_long_is_not_taken_for_dead(client, riya, monkeypatch):
    """Its time is renewed while it works: after FIN_MS a retry is still told to wait, and the clean-up leaves the upload alone."""
    import time
    from app import routes_trust, routes_uploads as U
    monkeypatch.setattr(U, "FIN_MS", 1000)
    sid = _upload(client, riya); real = routes_trust.on_new_media; got = []

    def slow(*a, **k):
        if not got:
            got.append(None); time.sleep(2.5)
            got[0] = client.post(f"/uploads/{sid}/complete", headers=riya).status_code
            U.cleanup_abandoned(max_age_ms=-60_000)
        return real(*a, **k)
    monkeypatch.setattr(routes_trust, "on_new_media", slow)
    first = client.post(f"/uploads/{sid}/complete", headers=riya)
    assert got == [429] and first.status_code == 200
    assert client.post(f"/uploads/{sid}/complete", headers=riya).json()["url"] == first.json()["url"]


def test_a_finisher_that_died_is_followed_by_the_next(client, riya):
    from app import models as M, routes_uploads as U
    from app.db import SessionLocal
    sid = _upload(client, riya)
    with SessionLocal() as db:
        db.add(M.KV(ns=U.FIN, key=sid, value={"at": M.now_ms() - U.FIN_MS - 1, "token": "gone"})); db.commit()
    assert client.post(f"/uploads/{sid}/complete", headers=riya).status_code == 200
