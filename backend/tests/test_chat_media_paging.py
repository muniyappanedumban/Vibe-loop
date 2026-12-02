"""Media & files of a chat: every photo can be reached, whatever lies in front of it; nothing is skipped or repeated."""
import pytest
from app import models as M
from app.db import SessionLocal
from tests.test_signature import u

C = "cv_u1"
IMG = {"url": "/media/aaaaaaaaaaaa.jpg", "kind": "image", "mime": "image/jpeg"}
DOC = {"url": "/media/bbbbbbbbbbbb.pdf", "kind": "file", "mime": "application/pdf", "name": "a.pdf"}


def add(rows):
    with SessionLocal() as db:
        for i, at, kw in rows:
            db.add(M.ChatMsg(**{"id": i, "conv_id": C, "sender": "usr_riya", "kind": "file", "text": "", "at": at, **kw}))
        db.commit()


def walk(client, h, kind, limit, by_id):
    got, cur = [], ""
    for _ in range(200):
        r = client.get(f"/conv/{C}/media?kind={kind}&limit={limit}{cur}", headers=h).json(); got += [x["id"] for x in r["items"]]
        if r["next"] is None: assert r["nextId"] is None; return got
        cur = f"&before={r['next']}" + (f"&beforeId={r['nextId']}" if by_id else "")
    raise AssertionError("never ended")


@pytest.mark.parametrize("by_id", [False, True])
@pytest.mark.parametrize("front", ["files", "text", "voice"])
def test_photo_behind_200_other_messages(client, riya, front, by_id):
    kw = {"files": {"attachment": DOC}, "text": {"kind": "text", "text": "hi", "attachment": None}, "voice": {"kind": "voice", "attachment": {**DOC, "kind": "audio", "mime": "audio/mp4"}}}[front]
    add([("ph_old", 1000, {"attachment": IMG})] + [(f"fr{i:03d}", 2000 + i, kw) for i in range(200)])
    assert "ph_old" in client.get(f"/conv/{C}/media?kind=media&limit=60", headers=riya).json()["items"][-1]["id"]
    assert walk(client, riya, "media", 2, by_id)[-1] == "ph_old"


@pytest.mark.parametrize("by_id", [False, True])
def test_same_millisecond_rows_are_neither_skipped_nor_repeated(client, riya, by_id):
    ids = [f"tie{i:02d}" for i in range(10)]
    add([(i, 5000, {"attachment": IMG}) for i in ids] + [("tie_old", 4000, {"attachment": IMG})])
    for limit in (1, 2, 3, 7, 10, 11):
        got = [x for x in walk(client, riya, "media", limit, by_id) if x.startswith("tie")]
        assert got == sorted(ids, reverse=True) + ["tie_old"], limit


def test_what_never_shows_and_pages_stay_full(client, riya):
    now = M.now_ms()
    bad = [("no_del", {"deleted": True}), ("no_snap", {"kind": "snap"}), ("no_vo", {"kind": "viewonce"}), ("no_vo2", {"attachment": {**IMG, "viewOnce": True}}), ("no_exp", {"expires_at": 1}),
           ("no_later", {"send_at": now + 10**7}), ("no_enc", {"enc": {"v": 1}}), ("no_att", {"attachment": None}), ("no_hidden", {})]
    add([(i, 9000 + n, {"attachment": IMG, **kw}) for n, (i, kw) in enumerate(bad)] + [(f"ok{n}", 8000 + n, {"attachment": IMG}) for n in range(3)])
    assert client.post("/messages/no_hidden/hide", headers=riya).status_code == 200
    r = client.get(f"/conv/{C}/media?limit=3", headers=riya).json()
    assert not [x["id"] for x in r["items"] if x["id"].startswith("no_")] and len(r["items"]) == 3      # a full page, not what was left of one
    assert "no_hidden" in walk(client, u(client, "u1"), "media", 5, True)                                # hidden for me only
    assert not [x for k in ("media", "files") for x in walk(client, riya, k, 5, True) if x.startswith("no_")]


def test_kinds_split_and_every_row_lands_in_one(client, riya):
    add([("k_img", 100, {"attachment": {"url": "/media/c1c1c1c1c1c1.png", "mime": "image/png"}}), ("k_vid", 101, {"attachment": {"url": "/media/c2c2c2c2c2c2.mp4", "kind": "video"}}),
         ("k_doc", 102, {"attachment": DOC}), ("k_bare", 103, {"attachment": {"url": "/media/c3c3c3c3c3c3.zip"}})])
    media, files = walk(client, riya, "media", 50, True), walk(client, riya, "files", 50, True)
    assert {"k_img", "k_vid"} <= set(media) and {"k_doc", "k_bare"} <= set(files) and not set(media) & set(files)


def test_links_page_through_lookalikes(client, riya):
    add([("ln_old", 100, {"kind": "text", "text": "see HTTPS://example.com/a?b=1 ok", "attachment": None})] + [(f"ln{i:03d}", 200 + i, {"kind": "text", "text": "http isn't a link, nor http://", "attachment": None}) for i in range(200)])
    got = walk(client, riya, "links", 1, True); assert got[-1] == "ln_old" and not [x for x in got if x.startswith("ln") and x != "ln_old"]
    last = client.get(f"/conv/{C}/media?kind=links&before=150", headers=riya).json()
    assert last["items"][0]["links"] == ["HTTPS://example.com/a?b=1"] and last["next"] is None


def test_exact_page_and_empty_end_cleanly(client, riya):
    r = client.get(f"/conv/{C}/media?before=1", headers=riya).json(); assert r == {"items": [], "next": None, "nextId": None}
    add([(f"ex{i}", 10 + i, {"attachment": IMG}) for i in range(2)])
    r = client.get(f"/conv/{C}/media?before=12&limit=2", headers=riya).json(); assert [x["id"] for x in r["items"]] == ["ex1", "ex0"] and r["next"] is None
    assert client.get(f"/conv/{C}/media", headers=u(client, "u2")).status_code == 404
