"""R187 §2 search tabs: each tab is its own kinds, each has a switch (released ON, Audio new and OFF); a tab switched off is refused and leaves All."""
from app import models as M
from app.db import SessionLocal
from tests.test_v5 import set_features


def _ask(client, h, **kw): return client.get("/search/all", headers=h, params={"q": "zqtab", **kw})


def _seed():
    with SessionLocal() as db:
        for pid, kind in (("tb_audio", "audio"), ("tb_text", "thought")):
            if not db.get(M.Post, pid): db.add(M.Post(id=pid, author_id="usr_riya", kind=kind, text=f"zqtab {kind}"))
        db.commit()


def test_a_tab_is_its_own_kinds_and_unknown_tabs_are_refused(client, riya, admin):
    set_features(client, admin, unifiedSearch=True)
    try:
        assert set(_ask(client, riya, tab="people").json()["results"]) == {"people", "creators"}
        assert set(_ask(client, riya, tab="videos").json()["results"]) == {"flicks"}
        assert _ask(client, riya, tab="nope").status_code == 404
    finally: set_features(client, admin, unifiedSearch=False)


def test_audio_is_off_until_switched_on_and_finds_audio_posts_only(client, riya, admin):
    _seed()
    set_features(client, admin, unifiedSearch=True)
    try:
        assert _ask(client, riya, tab="audio").status_code == 404                  # new tab: OFF
        assert "audio" not in _ask(client, riya).json()["results"]                  # and not in All
        set_features(client, admin, searchTabAudio=True)
        ids = {x["id"] for x in _ask(client, riya, tab="audio").json()["results"]["audio"]}
        assert "tb_audio" in ids and "tb_text" not in ids
    finally: set_features(client, admin, unifiedSearch=False, searchTabAudio=False)


def test_a_released_tab_switched_off_is_refused_and_leaves_all(client, riya, admin):
    set_features(client, admin, unifiedSearch=True, searchTabPlaces=False)
    try:
        assert _ask(client, riya, tab="places").status_code == 404
        assert "places" not in _ask(client, riya).json()["results"]
    finally: set_features(client, admin, unifiedSearch=False, searchTabPlaces=True)


def test_audio_is_never_crowded_out_by_newer_posts_of_other_kinds(client, riya, admin):
    with SessionLocal() as db:
        if not db.get(M.Post, "tb_old_audio"): db.add(M.Post(id="tb_old_audio", author_id="usr_riya", kind="audio", text="zqcrowd audio", at=1))
        for i in range(30):
            if not db.get(M.Post, f"tb_new_{i}"): db.add(M.Post(id=f"tb_new_{i}", author_id="usr_riya", kind="thought", text=f"zqcrowd note {i}"))
        db.commit()
    set_features(client, admin, unifiedSearch=True, searchTabAudio=True)
    try:
        r = client.get("/search/all", headers=riya, params={"q": "zqcrowd", "tab": "audio", "limit": 5}); assert r.status_code == 200, r.text
        assert [x["id"] for x in r.json()["results"]["audio"]] == ["tb_old_audio"]
    finally: set_features(client, admin, unifiedSearch=False, searchTabAudio=False)
