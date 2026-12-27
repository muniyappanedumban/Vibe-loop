"""Add-ons batch 17 (Hush): Silent Check, Shared Notes Pad, Group Anniversary, Poll of Plans — plus their admin switches."""
import time
from datetime import datetime, timezone
from sqlalchemy import select, func
from tests.conftest import login
from app.db import SessionLocal
from app import models as M
from app.addons.routes_addons_b17 import B17AnnivReminder, anniv_on

def u(c, id): return login(c, f"{id}@demo.vibeloop.app")
def cfg(client, admin, body): r = client.put("/admin/config/base", json=body, headers=admin); assert r.status_code == 200, r.text
def off(client, admin, key): cfg(client, admin, {"addons": {"hush": {key: False}}})
def soon(h=24): return int(time.time() * 1000) + h * 3_600_000

def test_silent_check(client, riya, admin):
    o = u(client, "u1"); h = u(client, "u4"); outsider = u(client, "u3")
    assert client.post("/addons/b17/silent", headers=riya, json={"to": "usr_riya"}).status_code == 400
    assert client.post("/addons/b17/silent", headers=riya, json={"to": "u2"}).status_code == 403  # not friends
    c = client.post("/addons/b17/silent", headers=riya, json={"to": "u1"}); assert c.status_code == 200, c.text; c = c.json()
    assert c["answer"] is None and c["mine"]
    assert client.post("/addons/b17/silent", headers=riya, json={"to": "u1"}).status_code == 409  # one open check per friend
    # u1 picks helpers among their own friends only
    assert client.put("/addons/b17/silent/helpers", headers=o, json={"ids": ["u2"]}).status_code == 403
    r = client.put("/addons/b17/silent/helpers", headers=o, json={"ids": ["u4", "u6"]}); assert r.status_code == 200 and len(r.json()["helpers"]) == 2
    home = client.get("/addons/b17/silent", headers=o).json(); assert home["incoming"][0]["id"] == c["id"] and len(home["helpers"]) == 2
    assert client.post(f"/addons/b17/silent/{c['id']}/reply", headers=riya, json={"answer": "ok"}).status_code == 404  # only the friend asked can answer
    assert client.post(f"/addons/b17/silent/{c['id']}/reply", headers=o, json={"answer": "maybe"}).status_code == 422
    r = client.post(f"/addons/b17/silent/{c['id']}/reply", headers=o, json={"answer": "need_help", "note": "Stuck at the station"}).json()
    assert r["answer"] == "need_help" and r["alerted"] == 3
    assert client.post(f"/addons/b17/silent/{c['id']}/reply", headers=o, json={"answer": "ok"}).status_code == 409
    assert [a["id"] for a in client.get("/addons/b17/silent", headers=h).json()["alerts"]] == [c["id"]]
    assert client.get("/addons/b17/silent", headers=outsider).json()["alerts"] == []  # not a helper → sees nothing
    assert client.get("/addons/b17/silent", headers=riya).json()["sent"][0]["answer"] == "need_help"
    gone = client.delete(f"/addons/b17/silent/{c['id']}", headers=riya); assert gone.status_code == 409  # answered → can't withdraw
    c2 = client.post("/addons/b17/silent", headers=riya, json={"to": "u4"}).json()
    gone = client.delete(f"/addons/b17/silent/{c2['id']}", headers=h); assert gone.status_code == 404  # only the asker can withdraw
    assert client.post(f"/addons/b17/silent/{c2['id']}/reply", headers=outsider, json={"answer": "ok"}).status_code == 404
    gone = client.delete(f"/addons/b17/silent/{c2['id']}", headers=riya); assert gone.status_code == 200
    cfg(client, admin, {"addons": {"hush": {"silentCheckPerDay": 1}}})
    assert client.post("/addons/b17/silent", headers=riya, json={"to": "u3"}).status_code == 429
    s = client.get("/admin/addons/b17/silent/stats", headers=admin).json(); assert s["asked"] == 1 and s["need_help"] == 1
    assert client.get("/admin/addons/b17/silent/stats", headers=riya).status_code == 403
    off(client, admin, "silentCheck"); assert client.get("/addons/b17/silent", headers=outsider).status_code == 403 and client.get("/addons/b17/silent", headers=riya).status_code == 200      # whoever was called for help today still finds the call
    gone = client.delete(f"/addons/b17/silent/{c['id']}", headers=riya); assert gone.status_code == 403
    assert client.put("/addons/b17/silent/helpers", headers=o, json={"ids": []}).status_code == 403

def test_shared_notes_pad(client, riya, admin):
    o = u(client, "u1"); out = u(client, "u2"); cid = "cv_weekend"
    g = client.get(f"/addons/b17/convs/{cid}/pad", headers=riya); assert g.status_code == 200 and g.json()["version"] == 0 and g.headers["etag"] == '"0"'
    assert client.put(f"/addons/b17/convs/{cid}/pad", headers=riya, json={"text": "Bring snacks"}).status_code == 428
    r = client.put(f"/addons/b17/convs/{cid}/pad", headers=riya, json={"text": "Bring snacks", "baseVersion": 0}).json()
    assert r["version"] == 1 and r["editedBy"]["id"] == "usr_riya"
    stale = client.put(f"/addons/b17/convs/{cid}/pad", headers={**o, "If-Match": '"0"'}, json={"text": "Overwrite!"}); assert stale.status_code == 409
    r = client.put(f"/addons/b17/convs/{cid}/pad", headers={**o, "If-Match": '"1"'}, json={"text": "Bring snacks\nI'll bring chai"})
    assert r.status_code == 200 and r.json()["version"] == 2 and r.headers["etag"] == '"2"'
    assert client.put(f"/addons/b17/convs/{cid}/pad", headers={**o, "If-Match": "abc"}, json={"text": "x"}).status_code == 400
    assert client.get(f"/addons/b17/convs/{cid}/pad", headers=riya).json()["text"].endswith("chai")
    assert client.get(f"/addons/b17/convs/{cid}/pad", headers=out).status_code == 404  # not a member
    assert client.put(f"/addons/b17/convs/{cid}/pad", headers=out, json={"text": "hi", "baseVersion": 2}).status_code == 404
    cfg(client, admin, {"addons": {"hush": {"notesPadMaxChars": 200}}})
    assert client.put(f"/addons/b17/convs/{cid}/pad", headers=riya, json={"text": "x" * 201, "baseVersion": 2}).status_code == 400
    off(client, admin, "sharedNotesPad"); assert client.get(f"/addons/b17/convs/{cid}/pad", headers=riya).status_code == 403
    assert client.put(f"/addons/b17/convs/{cid}/pad", headers=riya, json={"text": "x", "baseVersion": 2}).status_code == 403

def test_group_anniversary(client, riya, admin):
    o = u(client, "u1"); out = u(client, "u3"); cid = "cv_weekend"
    from app.activity import today_date; today = today_date(); born = anniv_on(today, today.year - 2)      # India days (DUP-backend-1)
    db = SessionLocal()
    try:
        db.get(M.Conv, cid).at = int(datetime(born.year, born.month, born.day, 12, tzinfo=timezone.utc).timestamp() * 1000)
        db.add(M.ChatMsg(conv_id=cid, sender="u1", text="hello crew")); db.commit()
        msgs = db.scalar(select(func.count()).select_from(M.ChatMsg).where(M.ChatMsg.conv_id == cid, M.ChatMsg.deleted == False))  # noqa: E712
    finally: db.close()
    r = client.get(f"/addons/b17/convs/{cid}/anniversary", headers=riya); assert r.status_code == 200, r.text; r = r.json()
    if born.month == today.month and born.day == today.day:  # (not on 29 Feb)
        assert r["isToday"] and r["years"] == 2 and r["inDays"] == 0
    assert r["stats"]["messages"] == msgs and r["stats"]["members"] == 4
    client.get(f"/addons/b17/convs/{cid}/anniversary", headers=o)  # second open must not re-send
    db = SessionLocal()
    try: n = db.scalar(select(func.count()).select_from(B17AnnivReminder).where(B17AnnivReminder.conv_id == cid))
    finally: db.close()
    assert n == (1 if r["isToday"] else 0)
    assert client.post("/admin/addons/b17/anniversaries/remind", headers=admin).json()["sent"] == 0  # already reminded this year
    assert client.post("/admin/addons/b17/anniversaries/remind", headers=riya).status_code == 403
    assert client.get("/addons/b17/convs/cv_u1/anniversary", headers=riya).status_code == 400  # DMs aren't groups
    assert client.get(f"/addons/b17/convs/{cid}/anniversary", headers=out).status_code == 404
    assert client.put(f"/addons/b17/convs/{cid}/anniversary/mute", headers=o, json={"muted": True}).json()["muted"]
    assert client.get(f"/addons/b17/convs/{cid}/anniversary", headers=o).json()["muted"]
    assert client.put(f"/addons/b17/convs/{cid}/anniversary/mute", headers=o, json={"muted": "loud"}).status_code == 422
    up = client.get("/addons/b17/anniversaries", headers=riya).json(); assert any(x["convId"] == cid for x in up)
    assert all(x["convId"] != cid for x in client.get("/addons/b17/anniversaries", headers=out).json())
    off(client, admin, "groupAnniversary"); assert client.get(f"/addons/b17/convs/{cid}/anniversary", headers=riya).status_code == 403

def test_poll_of_plans(client, riya, admin):
    o = u(client, "u1"); p4 = u(client, "u4"); out = u(client, "u2"); cid = "cv_weekend"
    base = f"/addons/b17/convs/{cid}/plan-polls"
    assert client.post(base, headers=riya, json={"title": "Brunch", "slots": [soon()]}).status_code == 422
    assert client.post(base, headers=riya, json={"title": "Brunch", "slots": [(same := soon()), same, soon(48)]}).status_code == 400
    assert client.post(base, headers=riya, json={"title": "Brunch", "slots": [soon(-1), soon()]}).status_code == 400
    assert client.post(base, headers=riya, json={"title": "Brunch", "slots": [soon(i) for i in range(1, 6)]}).status_code == 422
    p = client.post(base, headers=riya, json={"title": "Brunch", "place": "Indiranagar", "slots": [soon(48), soon(24), soon(72)]}); assert p.status_code == 200, p.text
    p = p.json(); assert [s["startsAt"] for s in p["slots"]] == sorted(s["startsAt"] for s in p["slots"]) and p["best"] is None
    client.put(f"/addons/b17/plan-polls/{p['id']}/ticks", headers=o, json={"slots": [1, 2]})
    r = client.put(f"/addons/b17/plan-polls/{p['id']}/ticks", headers=p4, json={"slots": [1]}).json()
    assert r["best"] == 1 and r["slots"][1]["count"] == 2 and r["myTicks"] == [1]
    assert client.put(f"/addons/b17/plan-polls/{p['id']}/ticks", headers=o, json={"slots": [7]}).status_code == 400
    assert client.put(f"/addons/b17/plan-polls/{p['id']}/ticks", headers=out, json={"slots": [0]}).status_code == 404
    assert client.get(base, headers=out).status_code == 404
    assert client.post(f"/addons/b17/plan-polls/{p['id']}/close", headers=o, json={}).status_code == 403
    gone = client.delete(f"/addons/b17/plan-polls/{p['id']}", headers=o); assert gone.status_code == 403
    gone = client.delete(f"/addons/b17/plan-polls/{p['id']}", headers=out); assert gone.status_code == 404  # outsider can't probe
    assert client.post(f"/addons/b17/plan-polls/{p['id']}/close", headers=out, json={}).status_code == 404
    c = client.post(f"/addons/b17/plan-polls/{p['id']}/close", headers=riya, json={}).json(); assert c["closed"] and c["finalSlot"] == 1
    assert client.put(f"/addons/b17/plan-polls/{p['id']}/ticks", headers=o, json={"slots": [0]}).status_code == 409
    assert client.get(base, headers=o).json()[0]["id"] == p["id"]
    cfg(client, admin, {"addons": {"hush": {"pollOfPlansMaxOpen": 1}}})
    client.post(base, headers=riya, json={"title": "Movie", "slots": [soon(5), soon(6)]})
    assert client.post(base, headers=riya, json={"title": "Game", "slots": [soon(5), soon(6)]}).status_code == 429
    off(client, admin, "pollOfPlans"); assert client.get(base, headers=riya).status_code == 403
    gone = client.delete(f"/addons/b17/plan-polls/{p['id']}", headers=riya); assert gone.status_code == 403
    assert client.put(f"/addons/b17/plan-polls/{p['id']}/ticks", headers=o, json={"slots": []}).status_code == 403

def test_admin_overview_b17(client, admin, riya):
    r = client.get("/admin/addons/b17", headers=admin).json()
    assert r["module"] == "hush" and len(r["items"]) == 4 and all(i["on"] for i in r["items"]) and {"name", "flag", "on", "week"} <= set(r["items"][0])
    assert client.get("/admin/addons/b17", headers=riya).status_code == 403

def test_a_new_years_group_is_told_once_in_indias_year(client, monkeypatch):
    """Early on 1 January the UTC year is still the old one: the notice was kept under it and came again at 05:30."""
    import datetime as dt
    from app.addons import routes_addons_b17 as B
    with SessionLocal() as db:
        c = db.get(M.Conv, "cv_weekend"); c.at = int(dt.datetime(2024, 1, 1, 12, tzinfo=dt.timezone.utc).timestamp() * 1000); db.commit()
        real = B._today_date; monkeypatch.setattr(B, "_today_date", lambda *a: real(*a) if a else dt.date(2031, 1, 1)); monkeypatch.setattr(B, "push", lambda *a, **k: None)
        assert B.remind_one(db, c) > 0 and B.remind_one(db, c) == 0; db.commit()
        assert db.scalars(select(B17AnnivReminder.year).where(B17AnnivReminder.conv_id == "cv_weekend")).all() == [2031]
