"""Switches of My Day, RAJI, pets and the studio's files, each by itself: with every other one of its group ON and this one OFF it is closed, with it ON it
works, and somebody it isn't for is refused. The groups' own tests turn them on together, or test only the words."""
import pytest
from app import models as M, my_day as MD, rji_ai
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login
from tests.test_more_switches_alone import sw      # noqa: F401
from tests.test_travel import _post

DAY = ("myDayWorkouts", "myDayYoga", "myDayActivities", "myDayActivityView", "myDayPlanner", "myDayHabits", "myDayVibe", "myDayCalendar", "myDaySleep", "myDayFocus", "myDayQuick", "myDayNearMe", "myDayRings",
       "myDayGarden", "myDayRoutines", "myDayFriend", "myDayEnergy", "myDayGratitude", "myDayStudy", "myDayBudget", "myDayWeekend", "myDayCommute", "myDayTimes")
PART = {s: (p, need) for p, (s, need) in MD.PARTS.items()}


@pytest.mark.parametrize("key", DAY)
def test_a_part_of_my_day_by_itself(client, riya, dated, sw, key):      # noqa: F811
    part, need = PART[key]; every = ("myDay", "rji", *PART)
    see = lambda: {p for p, v in client.get("/me/myday", headers=riya).json()["parts"].items() if v["on"]}      # noqa: E731
    for k in every: sw(k, k != key)
    assert part not in see() and see() >= {p for s, (p, n) in PART.items() if s != key and key not in n}
    for k in every: sw(k, k in ("myDay", key, *need))
    assert part in see() and see() <= {part, *(PART[n][0] for n in need if n in PART)} and client.get("/me/myday").status_code == 401
    sw("myDay", False); assert client.get("/me/myday", headers=riya).status_code == 404


RAJI = {      # switch: (the call, what else it stands on)
    "rajiErrands": (("POST", "/rji/life/errands", {"text": "buy milk and pay EB bill"}), ()),
    "rajiPacker": (("POST", "/rji/life/pack", {"place": "hills", "days": 3}), ()),
    "rajiRecap": (("POST", "/rji/life/recap", {"steps": 5000}), ()),
    "rajiCoach": (("POST", "/rji/life/coach", {"habits": {"walk": 6, "read": 2}}), ()),
    "rajiBillDue": (("GET", "/raji/bills/due", None), ("rajiBills",)),
    "rajiJobs": (("POST", "/rji/hush/find", {"q": "zzqqxx", "kind": "job"}), ("rajiHush",)),
    "rajiReelCart": (("GET", "/rji/reel-list/{post}", None), ("shop",)),
}

@pytest.mark.parametrize("key", RAJI)
def test_a_part_of_raji_by_itself(client, riya, sw, monkeypatch, key):      # noqa: F811
    from app import raji_bills
    monkeypatch.setattr(raji_bills, "rows", lambda db, u, m: []); (how, path, body), more = RAJI[key]; path = path.format(post=_post())
    go = lambda h: client.request(how, path, headers=h, **({"json": body} if body else {}))      # noqa: E731
    for k in ("rji", "raji01", "rajiBills", "rajiHush", "shop", *RAJI): sw(k, k != key)
    assert go(riya).status_code == 404
    for k in ("rji", "raji01", "rajiBills", "rajiHush", "shop", *RAJI): sw(k, k in ("rji", "raji01", key, *more))
    r = go(riya); assert r.status_code == 200, r.text
    assert go({}).status_code == 401
    monkeypatch.setattr(rji_ai, "on_for", lambda db, u: False); assert go(riya).status_code == 404      # the person has RAJI off


def test_reading_a_bill_by_itself(client, riya, sw, monkeypatch):      # noqa: F811
    from app import read_text
    monkeypatch.setattr(read_text, "words", lambda data: "TANGEDCO Electricity\nTotal Amount Rs. 1,845.50\nDue Date: 28/12/2026\n")
    go = lambda h: client.post("/rji/vision/bill", files={"file": ("b.png", b"x", "image/png")}, headers=h)      # noqa: E731
    for k in ("rji", "raji01", "rjiVision"): sw(k, True)
    sw("billReader", False); assert go(riya).status_code == 404
    sw("billReader", True); r = go(riya); assert r.status_code == 200 and r.json()["amount"] == 1845.5 and r.json()["suggestOnly"] is True and go({}).status_code == 401


def test_a_new_name_for_raji_reaches_nobody_before_the_switch(client, admin, riya, sw):      # noqa: F811
    from tests.test_rji_label import NEW, seen
    assert client.put("/admin/raji/label", headers=riya, json=NEW).status_code == 403 and client.put("/admin/raji/label", headers=admin, json=NEW).status_code == 200
    sw("rajiLabel", False); was = seen(client, riya)["label"]; assert was != "RAJI 1.1"
    sw("rajiLabel", True); assert seen(client, riya)["label"] == "RAJI 1.1"
    sw("rajiLabel", False); assert seen(client, riya)["label"] == was


def test_posts_of_a_pet_by_itself(client, riya, sw):      # noqa: F811
    other = login(client, "u4@demo.vibeloop.app"); post = _post()
    with SessionLocal() as db: db.get(M.Post, post).author_id = "usr_riya"; db.commit()
    pets = [k for k in BASE["features"] if k.startswith("pet")]
    for k in pets: sw(k, True)
    pid = client.post("/addons/b12/pets", headers=riya, json={"name": "Bruno", "species": "dog"}).json()["id"]; at = f"/pets/fun/{pid}/posts"; put = lambda h: client.post(at, headers=h, json={"post": post})      # noqa: E731
    sw("petStories", False); assert client.get(at, headers=riya).status_code == 404 and put(riya).status_code == 404
    for k in pets: sw(k, k == "petStories")
    assert put(riya).json()["posts"] == [post] and client.get(at, headers=riya).json()["posts"] == [post] and put(other).status_code in (403, 404)
    for k in pets: sw(k, True)
    client.delete(f"/addons/b12/pets/{pid}", headers=riya)


@pytest.mark.parametrize("kind", ["gif", "shrink", "photo_change", "photos_pdf"])
def test_changing_a_file_by_itself(client, riya, sw, kind):      # noqa: F811
    from fastapi import HTTPException
    from app import studio_jobs as SJ
    def ask():
        with SessionLocal() as db:
            try: SJ._tool(db, db.get(M.User, "usr_riya"), kind, "glow"); return 200
            except HTTPException as e: return e.status_code
    sw("studioJobs", True); sw("videoColour", True); sw("moodSplit", True); sw("fileChange", False); assert ask() == 404
    sw("videoColour", False); sw("moodSplit", False); sw("fileChange", True); assert ask() == 200
    sw("studioJobs", False); assert ask() == 404
