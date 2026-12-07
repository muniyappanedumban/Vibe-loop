from app.config_resolver import BASE
from tests.conftest import login
import pytest
pytestmark = pytest.mark.usefixtures("dated", "fan0_dated")   # new members of a Loop are known adults


@pytest.fixture()
def fan0_dated(dated):
    """fan0 (m0) and fan9 (m9) join Loops here, so they are known adults too; conftest's SEED_ADULTS leaves m0 without a date on purpose."""
    from app import models as M
    from app.db import SessionLocal
    with SessionLocal() as db:
        for i in ("m0", "m9"):      # fan0 asks to join, fan9 is given a Loop
            u = db.get(M.User, i); u.profile = {**(u.profile or {}), "birthDate": "1995-01-01", "teen": False}
        db.commit()

D = {"title": "T", "hook": "h", "caption": "", "hue": 1, "durationSec": 30, "synthetic": False}


def _loop(client, riya):
    return client.post("/loops", headers=riya, json={"title": "Extras loop", "template": "Comedy short", "draft": D}).json()


def test_switch_off_by_default(client, riya):
    assert BASE["features"]["loopExtras"] is False
    l = _loop(client, riya)
    assert client.get(f"/loops/{l['id']}/heatmap", headers=riya).status_code == 404
    assert client.get("/loops-open", headers=riya).status_code == 404


def test_loop_extras_flow(client, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "loopExtras", True)
    l = _loop(client, riya); lid = l["id"]; m0 = "m0"
    from tests.test_api import join
    join(lid, *(f"m{i}" for i in range(6)))
    fan = login(client, "fan0@demo.vibeloop.app"); fan1 = login(client, "fan1@demo.vibeloop.app")
    assert m0 == "m0"
    # Q&A: member asks, owner answers, other members see only answered ones and never the asker
    q = client.post(f"/loops/{lid}/questions", headers=fan, json={"version": "A", "text": "Is the ending final?"}).json()
    assert client.post(f"/loops/{lid}/questions", headers=fan, json={"version": "Z", "text": "???"}).status_code == 400
    assert client.get(f"/loops/{lid}/questions", headers=fan1).json()["items"] == []
    assert client.post(f"/loops/{lid}/questions/{q['id']}/answer", headers=fan, json={"text": "x"}).status_code == 404
    client.post(f"/loops/{lid}/questions/{q['id']}/answer", headers=riya, json={"text": "Not yet"})
    seen = client.get(f"/loops/{lid}/questions", headers=fan1).json()["items"]
    assert seen[0]["answer"] == "Not yet" and seen[0]["by"] is None
    # private note: only the member
    client.put(f"/loops/{lid}/my-note", headers=fan, json={"text": "loved the hook"})
    assert client.get(f"/loops/{lid}/my-note", headers=fan).json()["text"] == "loved the hook"
    assert client.get(f"/loops/{lid}/my-note", headers=fan1).json()["text"] == ""
    assert client.get(f"/loops/{lid}/my-note", headers=riya).status_code == 403  # owner is not a member: can't read anyone's
    # reactions → report + heatmap
    client.post(f"/loops/{lid}/reactions", headers=fan, json={"version": "A", "kind": "share", "text": "great"})
    rep = client.get(f"/loops/{lid}/report", headers=riya).json()
    assert rep["versions"]["A"]["reactions"] == {"share": 1} and rep["comments"][0]["text"] == "great"
    assert "version,kind,count" in client.get(f"/loops/{lid}/report?format=csv", headers=riya).text
    assert sum(map(sum, client.get(f"/loops/{lid}/heatmap", headers=riya).json()["grid"])) == 1
    assert client.get(f"/loops/{lid}/report", headers=fan).status_code == 404
    # thanks
    assert client.post(f"/loops/{lid}/thanks", headers=riya, json={"memberIds": ["m0", "nobody"], "message": "Thank you!"}).json() == {"sent": 1}
    # leave with exit reason: owner sees counts, no names
    assert client.post(f"/loops/{lid}/leave", headers=fan, json={"reason": "bogus"}).status_code == 400
    assert client.post(f"/loops/{lid}/leave", headers=fan, json={"reason": "no_time", "note": "busy month"}).json() == {"ok": True}
    ex = client.get(f"/loops/{lid}/exits", headers=riya).json()
    assert ex["counts"]["no_time"] == 1 and ex["notes"] == ["busy month"]
    assert "m0" not in [m["id"] for m in client.get(f"/loops/{lid}", headers=riya).json()["members"]]
    # join requests
    assert client.post(f"/loops/{lid}/join-requests", headers=fan, json={}).status_code == 409  # closed
    client.put(f"/loops/{lid}/join", headers=riya, json={"open": True, "theme": "comedy"})
    assert any(x["id"] == lid for x in client.get("/loops-open?theme=com", headers=fan).json()["items"])
    assert client.post(f"/loops/{lid}/join-requests", headers=fan, json={"note": "back again"}).json() == {"status": "pending"}
    assert client.post(f"/loops/{lid}/join-requests", headers=fan, json={}).status_code == 409
    assert client.get(f"/loops/{lid}/join-requests", headers=riya).json()["items"][0]["status"] == "pending"
    assert client.post(f"/loops/{lid}/join-requests/m0", headers=riya, json={"approve": True}).json() == {"status": "approved"}
    assert "m0" in [m["id"] for m in client.get(f"/loops/{lid}", headers=riya).json()["members"]]


def test_loop_extras_part2(client, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "loopExtras", True)
    from app.routes_loop_extras import script_lang
    assert script_lang("சூப்பர்!") == "ta" and script_lang("बहुत बढ़िया") == "hi" and script_lang("nice one") == "latin" and script_lang("🔥") == "none"
    l = _loop(client, riya); lid = l["id"]
    from tests.test_api import join
    join(lid, "m0", "m1", "m2")      # nobody is a member without joining
    fan = login(client, "fan0@demo.vibeloop.app"); fan1 = login(client, "fan1@demo.vibeloop.app")
    client.post(f"/loops/{lid}/reactions", headers=fan, json={"version": "A", "kind": "forme", "text": "சூப்பர் இது எனக்கு தான்"})
    client.post(f"/loops/{lid}/reactions", headers=fan1, json={"version": "A", "kind": "skip", "text": "too slow", "anonymous": True})
    lg = client.get(f"/loops/{lid}/languages", headers=riya).json()
    assert lg["counts"] == {"ta": 1, "latin": 1} and len(client.get(f"/loops/{lid}/languages?lang=ta", headers=riya).json()["items"]) == 1
    hl = client.get(f"/loops/{lid}/highlights", headers=riya).json()["items"]
    assert hl[0]["kind"] == "forme" and hl[1]["by"] is None  # anonymous stays anonymous
    ps = {p["memberId"]: p["persona"] for p in client.get(f"/loops/{lid}/personas", headers=riya).json()["items"]}
    assert ps["m0"] == "Champion" and ps["m1"] == "Quiet" and ps["m2"] == "Quiet"      # m1 said it without a name: no card beside it
    rid = client.get(f"/loops/{lid}", headers=riya).json()["reactions"][0]["id"]
    assert client.post(f"/loops/{lid}/kudos", headers=riya, json={"reactionId": rid}).json()["points"] == 1
    assert client.post(f"/loops/{lid}/kudos", headers=riya, json={"reactionId": rid}).status_code == 409
    assert client.post(f"/loops/{lid}/kudos", headers=fan, json={"reactionId": rid}).status_code == 404
    assert client.get("/me/loop-kudos", headers=fan).json()["points"] + client.get("/me/loop-kudos", headers=fan1).json()["points"] == 1
    r = client.post(f"/loops/{lid}/resend", headers=riya, json={"version": "A", "note": "Tighter cut", "draft": {"hook": "new hook", "evil": 1}}).json()
    assert r == {"version": "A", "cleared": 2, "round": 2}
    d = client.get(f"/loops/{lid}", headers=riya).json()
    assert d["drafts"][0]["hook"] == "new hook" and "evil" not in d["drafts"][0] and d["reactions"] == []
    assert client.post(f"/loops/{lid}/reactions", headers=fan, json={"version": "A", "kind": "share"}).status_code == 200  # can react again


def test_loop_gift_and_thumbnails(client, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "loopExtras", True)
    from app.db import SessionLocal
    from app import models as M
    l = _loop(client, riya); lid = l["id"]
    g = login(client, "fan9@demo.vibeloop.app"); gh = client.get("/me", headers=g).json()["handle"]
    assert client.post(f"/loops/{lid}/gift", headers=riya, json={"handle": gh, "hours": 5}).status_code == 400
    assert client.post(f"/loops/{lid}/gift", headers=riya, json={"handle": gh, "hours": 24}).json()["offered"] is True
    offers = lambda who: [(o["id"], o["hours"], o["from"]["handle"]) for o in client.get("/me/loop-offers", headers=who).json()["items"]]
    assert offers(g) == [(lid, 24, client.get("/me", headers=riya).json()["handle"])] and offers(riya) == []   # only the person offered it sees it
    assert client.get(f"/loops/{lid}", headers=g).status_code == 404 and client.post(f"/loops/{lid}/gift/accept", headers=g).json()["joined"] is True   # an offer is no membership
    assert offers(g) == []   # answered
    assert client.get(f"/loops/{lid}", headers=g).status_code == 200
    db = SessionLocal(); x = db.get(M.Loop, lid); x.members = [({**m, "giftUntil": 1} if m.get("giftUntil") else m) for m in x.members]; db.commit(); db.close()
    assert client.get(f"/loops/{lid}", headers=g).status_code == 404                                    # expired → gone
    # thumbnails: own uploads only
    assert client.post(f"/loops/{lid}/thumbnails", headers=riya, json={"urls": ["https://x/a.png", "https://x/b.png"]}).status_code == 400
    db = SessionLocal(); rid = "usr_riya"
    for k in ("tha", "thb"): db.merge(M.MediaFile(id=k, owner_id=rid, mime="image/png", size=10, kind="image"))
    db.commit(); db.close()
    t = client.post(f"/loops/{lid}/thumbnails", headers=riya, json={"urls": ["/media/tha.png", "/media/thb.png"]})
    assert t.status_code == 200, t.text
    if True:
        from tests.test_api import join
        join(lid, "m0")
        fan = login(client, "fan0@demo.vibeloop.app")
        assert client.post(f"/loops/{lid}/thumbnails/vote", headers=fan, json={"index": 1}).json() == {"ok": True}
        assert client.post(f"/loops/{lid}/thumbnails/vote", headers=fan, json={"index": 0}).status_code == 409
        assert client.get(f"/loops/{lid}/thumbnails", headers=riya).json()["test"]["votes"] == [0, 1]
        assert "votes" not in client.get(f"/loops/{lid}/thumbnails", headers=fan).json()["test"]


def test_text_another_person_reads_follows_the_safety_rules(client, riya, monkeypatch):
    """Questions, answers, thank-yous, notes and reactions are refused like a post; a private note isn't looked at."""
    from fastapi import HTTPException
    from app import safety_rules
    from tests.test_api import join
    monkeypatch.setitem(BASE["features"], "loopExtras", True); lid = _loop(client, riya)["id"]; join(lid, "m0"); fan = login(client, "fan0@demo.vibeloop.app")
    q = client.post(f"/loops/{lid}/questions", headers=fan, json={"version": "A", "text": "Is it final?"}).json()
    def no(db, u, app, text, *a, **k):
        if "BADWORD" in (text or ""): raise HTTPException(403, "blocked")
    monkeypatch.setattr(safety_rules, "check", no); bad = "BADWORD here"
    for who, path, body in ((fan, "questions", {"version": "A", "text": bad}), (riya, f"questions/{q['id']}/answer", {"text": bad}), (riya, "thanks", {"memberIds": ["m0"], "message": bad}),
                            (fan, "reactions", {"version": "A", "kind": "share", "text": bad}), (riya, "resend", {"version": "A", "draft": {"title": bad}}), (fan, "leave", {"reason": "other", "note": bad})):
        assert client.post(f"/loops/{lid}/{path}", headers=who, json=body).status_code == 403, path
    assert client.put(f"/loops/{lid}/my-note", headers=fan, json={"text": bad}).status_code == 200


def test_a_kudos_given_is_remembered(client, riya, monkeypatch):
    from tests.test_api import join
    monkeypatch.setitem(BASE["features"], "loopExtras", True); lid = _loop(client, riya)["id"]; join(lid, "m0"); fan = login(client, "fan0@demo.vibeloop.app")
    client.post(f"/loops/{lid}/reactions", headers=fan, json={"version": "A", "kind": "share", "text": "great"})
    rid = client.get(f"/loops/{lid}", headers=riya).json()["reactions"][0]["id"]
    assert client.get(f"/loops/{lid}/highlights", headers=riya).json()["kudos"] == []
    assert client.post(f"/loops/{lid}/kudos", headers=riya, json={"reactionId": rid}).status_code == 200
    assert client.get(f"/loops/{lid}/highlights", headers=riya).json()["kudos"] == [rid]
