"""Another person's file that isn't public can't be put in a post, comment or Blink, and the video worker never makes a public copy of it."""
import os, secrets
import pytest
from sqlalchemy import func, select
from app import models as M, render
from app.db import SessionLocal


def upload(owner, public=False, kind="video"):
    mid, ext, mime = secrets.token_hex(12), *(("mp4", "video/mp4") if kind == "video" else ("jpg", "image/jpeg"))
    with SessionLocal() as db: db.add(M.MediaFile(id=mid, owner_id=owner, mime=mime, size=5, kind=kind, duration_sec=3 if kind == "video" else None, public=public)); db.commit()
    with open(os.path.join(render.media_dir(), f"{mid}.{ext}"), "wb") as f: f.write(b"bytes")
    return f"/media/{mid}.{ext}"

def is_public(url):
    with SessionLocal() as db: return db.get(M.MediaFile, url[7:].split(".")[0]).public

@pytest.fixture()
def worker(monkeypatch):
    """The worker without ffmpeg: `run` writes a file where the real one would."""
    ran = []
    def run(cmd):
        ran.append(cmd)
        with open(cmd[-1], "wb") as f: f.write(b"made")
    monkeypatch.setattr(render, "FFMPEG", "ffmpeg"); monkeypatch.setattr(render, "run", run); monkeypatch.setattr(render, "has_audio", lambda p: False)
    return ran

def job(author, src, **more):
    """A post that is already there, however it came to be, with its video waiting for the worker."""
    with SessionLocal() as db:
        p = M.Post(id=M.nid("p"), author_id=author, kind="motion", text="x", interest="Life", mood="Happy", tags=[], at=M.now_ms(), audience="public", media_url=src, media_kind="video"); db.add(p); db.flush()
        row = M.KV(ns=render.NS, key=p.id, value={"postId": p.id, "src": src, "status": "queued", "attempts": 0, "at": M.now_ms(), "error": None, **more}); db.add(row); db.commit()
        n = db.scalar(select(func.count()).select_from(M.MediaFile))
        st = render.process(db, row); db.commit()
        return st, db.scalar(select(func.count()).select_from(M.MediaFile)) - n

WHERE = ["post", "quiet post", "comment", "blink"]
def put(client, h, where, url):
    if where == "comment":
        pid = client.post("/posts", json={"kind": "thought", "text": "hi"}, headers=h).json()["id"]
        return client.post(f"/posts/{pid}/comments", json={"text": "x", "mediaUrl": url}, headers=h).status_code
    if where == "blink": return client.post("/sparks", json={"text": "x", "mediaUrl": url}, headers=h).status_code
    return client.post("/posts", json={"kind": "photo", "text": "x", "mediaUrl": url, "audience": "quiet" if where == "quiet post" else "public"}, headers=h).status_code

@pytest.mark.parametrize("where", WHERE)
def test_somebody_elses_private_file_is_refused(client, riya, where):
    url = upload("u4", kind="image")
    assert put(client, riya, where, url) == 400
    assert not is_public(url)

@pytest.mark.parametrize("where", WHERE)
@pytest.mark.parametrize("whose", ["own", "public"])
def test_an_own_file_or_a_public_one_is_accepted(client, riya, where, whose):
    url = upload("usr_riya", kind="image") if whose == "own" else upload("u4", public=True, kind="image")
    if (where, whose) == ("comment", "public"): assert put(client, riya, where, url) == 400; return   # a comment takes own uploads only, as before
    assert put(client, riya, where, url) == 200
    assert is_public(url)

def test_the_worker_makes_no_copy_of_somebody_elses_private_file(client, worker):
    st, made = job("usr_riya", upload("u4"))
    assert made == 0 and worker == [] and st == "failed"

def test_nor_of_a_duets_other_half(client, worker):
    st, made = job("usr_riya", upload("usr_riya", public=True), duet={"other": upload("u4"), "layout": "side"})
    assert made == 0 and worker == [] and st == "failed"

@pytest.mark.parametrize("gone", ["src", "other"])
def test_a_file_without_a_record_is_not_read(client, worker, gone):
    name = secrets.token_hex(12) + ".mp4"
    with open(os.path.join(render.media_dir(), name), "wb") as f: f.write(b"x")
    lost, mine = f"/media/{name}", upload("usr_riya", public=True)
    st, made = job("usr_riya", lost) if gone == "src" else job("usr_riya", mine, duet={"other": lost, "layout": "side"})
    assert made == 0 and worker == [] and st == "failed"

@pytest.mark.parametrize("owner,public", [("usr_riya", False), ("usr_riya", True), ("u4", True)])
def test_the_worker_still_makes_the_allowed_ones(client, worker, owner, public):
    st, made = job("usr_riya", upload(owner, public))
    assert made >= 1 and worker and st == "done"

def test_the_worker_still_makes_a_duet_of_a_public_video(client, worker):
    st, made = job("usr_riya", upload("usr_riya", public=True), duet={"other": upload("u4", public=True), "layout": "side"})
    assert made >= 1 and worker and st == "done"


def grant(url):
    with SessionLocal() as db: db.add(M.MediaGrant(media_id=url[7:].split(".")[0], conv_id=db.scalar(select(M.Conv.id).limit(1)))); db.commit()

def test_a_public_file_that_was_sent_in_a_chat_later_still_renders(client, worker):
    url = upload("usr_riya", public=True); grant(url)
    st, made = job("usr_riya", url)
    assert made >= 1 and st == "done"

def test_an_old_job_with_an_own_private_chat_file_fails_and_the_post_stays_as_it_was(client, riya, worker):
    """Can't come from the app (posting made the file public); a row like this still ends without a copy and without a lost post."""
    url = upload("usr_riya"); grant(url)
    st, made = job("usr_riya", url)
    assert made == 0 and st == "failed" and not is_public(url)
    with SessionLocal() as db: p = db.scalar(select(M.Post).where(M.Post.media_url == url)); assert p.edit["render"] == "failed" and not p.hidden; pid = p.id
    got = client.get(f"/posts/{pid}", headers=riya).json(); assert got["id"] == pid and url[7:] in str(got["mediaUrl"])
    r = client.get(f"/posts/{pid}/render", headers=riya); assert r.status_code == 200 and r.json()["status"] == "failed" and "Upload it again" in r.json()["error"]


@pytest.mark.parametrize("change", ["choices", "captions", "replaced", "removed"])
def test_what_the_author_changed_while_the_video_was_being_made_stays(client, worker, monkeypatch, change):
    """The worker read the post before ffmpeg started: it must not write that old copy back."""
    src, other = upload("usr_riya", public=True), upload("usr_riya", public=True); made, nxt = render.run, [{"label": "Run", "post": "x"}]
    def run(cmd):
        made(cmd)
        with SessionLocal() as db:
            p = db.scalar(select(M.Post).where(M.Post.media_url == src))
            if p and change == "choices": p.edit = {"next": nxt}
            elif p and change == "captions": p.edit = {"captions": [{"text": "new words", "at": 1}]}
            elif p and change == "replaced": p.media_url, p.edit = other, None
            elif p: p.hidden = True
            db.commit()
    monkeypatch.setattr(render, "run", run)
    st, new = job("usr_riya", src)
    with SessionLocal() as db:
        if change == "choices": assert st == "done" and db.scalar(select(M.Post).where(M.Post.edit["source"].as_string() == src)).edit["next"] == nxt
        elif change == "captions": assert st == "done" and [c["text"] for c in db.scalar(select(M.Post).where(M.Post.edit["source"].as_string() == src)).edit["captions"]] == ["new words"]
        elif change == "replaced": assert (st, new) == ("dropped", 0) and db.scalar(select(M.Post).where(M.Post.media_url == other)).edit is None
        else: assert (st, new) == ("dropped", 0) and db.scalar(select(M.Post).where(M.Post.media_url == src)).hidden
