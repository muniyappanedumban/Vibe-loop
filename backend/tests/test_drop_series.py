"""Gap L850 series: OFF = nothing; own Drops only; a viewer gets only the Drops can_see allows, and a series with nothing they may see
doesn't exist for them (a members-only series is invisible to non-members, no title, no count); erased with the creator."""
from app import models as M
from app.config_resolver import BASE
from app.erase_extra import BY_PERSON
from app.export_kv import GIVEN


def _posts():
    from app.db import SessionLocal
    with SessionLocal() as db:
        a = M.Post(id="ser_pub", author_id="usr_riya", kind="thought", text="open", audience="public", at=M.now_ms())
        b = M.Post(id="ser_mem", author_id="usr_riya", kind="thought", text="members", audience="members", at=M.now_ms())
        db.add_all([a, b]); db.commit()


def test_series_show_only_what_the_viewer_may_see(client, riya, monkeypatch):
    from app.cache import cache
    from app.db import SessionLocal
    from tests.conftest import login
    _posts(); db = SessionLocal(); email = db.get(M.User, "u1").email; db.close(); u1 = login(client, email)
    assert client.post("/me/series", headers=riya, json={"title": "Mine", "postIds": ["ser_pub"]}).status_code == 404      # OFF
    monkeypatch.setitem(BASE["features"], "dropSeries", True); cache.clear()
    open_id = client.post("/me/series", headers=riya, json={"title": "Open", "postIds": ["ser_pub", "ser_mem"]}).json()["id"]
    mem_id = client.post("/me/series", headers=riya, json={"title": "Members", "postIds": ["ser_mem"]}).json()["id"]
    assert client.post("/me/series", headers=u1, json={"title": "Not mine", "postIds": ["ser_pub"]}).status_code == 400     # own Drops only
    items = client.get("/creators/usr_riya/series", headers=u1).json()["items"]
    assert [x["title"] for x in items] == ["Open"]                                                    # the members-only series isn't listed
    assert all(x["title"] != "Members" for x in items) and items[0]["count"] == 1                       # the members' Drop isn't counted
    one = client.get(f"/creators/usr_riya/series/{open_id}", headers=u1).json()
    assert [p["id"] for p in one["posts"]] == ["ser_pub"]
    assert client.get(f"/creators/usr_riya/series/{mem_id}", headers=u1).status_code == 404               # nothing to see: as if none
    assert len(client.get(f"/creators/usr_riya/series/{mem_id}", headers=riya).json()["posts"]) == 1      # the creator sees it
    assert client.delete(f"/me/series/{mem_id}", headers=riya).json()["removed"] is True


def test_series_follow_the_creator():
    assert "dropseries" in BY_PERSON and "dropseries" in GIVEN
