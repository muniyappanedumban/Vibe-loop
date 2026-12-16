"""Promotion Centre (PROMO-2): unified promotion — review states, four-eyes, brand rules, serving, events, in-app messages."""
import uuid
from app.db import SessionLocal
from app import models as M
from tests.conftest import login

DEV = "dev-1234567"
IMG = {"url": "https://cdn.example.in/a.jpg", "kind": "image"}


def staff(client, uid, role="marketing_admin"):
    db = SessionLocal(); u = db.get(M.User, uid); u.role = role; db.commit(); email = u.email; db.close()
    return login(client, email)

def brand(client, h, name="Shopkart Store", ownership="own", **k):
    r = client.post("/admin/brands", json={"name": name, "ownership": ownership, "verified": True, **k}, headers=h); assert r.status_code == 200, r.text
    return r.json()["id"]

def P(bid, **k): return {"brandId": bid, "title": "Diwali drop", "format": "card", "surfaces": ["home"], **k}
def TOAST(bid, **k): return {"brandId": bid, "channel": "inapp", "title": "Welcome", "text": "Hi there", "format": "toast_top", "modules": ["glow"], **k}

def act(client, h, pid, action, **body): return client.post(f"/admin/promotions/{pid}/{action}", json=body, headers=h)

def live(client, author, reviewer, body):
    r = client.post("/admin/promotions", json=body, headers=author); assert r.status_code == 200, r.text
    act(client, author, r.json()["id"], "submit")
    r = act(client, reviewer, r.json()["id"], "approve"); assert r.status_code == 200, r.text
    return r.json()

def slot(client, h, surface="home", dev=DEV, **q):
    qs = "".join(f"&{k}={v}" for k, v in q.items())
    return client.get(f"/promos/slot?surface={surface}&deviceId={dev}{qs}", headers=h).json()["item"]

def sid(client, h, **q): return (slot(client, h, **q) or {}).get("id")

def send(client, h, pid, type="render", dev=DEV, n=1, **k):
    evs = [{"eventId": "ev_" + uuid.uuid4().hex, "promoId": pid, "type": type, "deviceId": dev, **k} for _ in range(n)]
    return client.post("/promos/events", json={"events": evs}, headers=h).json()

def reach(client, h, pid): return client.get(f"/admin/promotions/{pid}/reach", headers=h).json()["byType"]

def place(uid="usr_riya", state="", **profile):
    db = SessionLocal(); u = db.get(M.User, uid); u.state = state; u.profile = {**(u.profile or {}), "country": None, "teen": False, "birthDate": None, **profile}; db.commit(); db.close()


def test_states_publish_hold_release_stop_archive(client, admin, riya):
    rev = staff(client, "u5"); bid = brand(client, admin); place()
    p = client.post("/admin/promotions", json=P(bid), headers=admin).json(); pid = p["id"]
    assert p["status"] == "draft" and p["label"] == "From LoopVib" and p["mine"] is True
    assert act(client, rev, pid, "approve").status_code == 409  # not submitted yet
    assert act(client, admin, pid, "submit").json()["status"] == "in_review"
    assert act(client, admin, pid, "approve").status_code == 403  # you can't review what you wrote
    assert act(client, rev, pid, "approve", publish=False).json()["status"] == "approved"
    assert sid(client, riya) is None  # approved isn't live
    assert act(client, admin, pid, "publish").json()["status"] == "live"
    assert sid(client, riya) == pid
    assert act(client, admin, pid, "pause").json()["status"] == "paused" and sid(client, riya) is None
    assert act(client, rev, pid, "hold").status_code == 400  # needs a reason
    assert act(client, rev, pid, "hold", reason="legal check").json()["status"] == "on_hold"
    assert client.put(f"/admin/promotions/{pid}", json=P(bid, title="New"), headers=admin).status_code == 409  # an edit can't lift a hold
    assert act(client, rev, pid, "rollback", version=1).status_code == 409
    r = act(client, rev, pid, "release").json(); assert r["status"] == "paused" and r["heldFrom"] is None  # back where it was held from
    assert act(client, admin, pid, "resume").json()["status"] == "live"
    act(client, rev, pid, "hold", reason="again")
    assert act(client, rev, pid, "release").json()["status"] == "live" and sid(client, riya) == pid
    assert act(client, admin, pid, "stop").status_code == 400
    assert act(client, admin, pid, "stop", reason="wrong date").json()["status"] == "stopped" and sid(client, riya) is None
    assert act(client, admin, pid, "resume").status_code == 409  # Instant Stop is final: edit and review again, or archive
    assert act(client, admin, pid, "archive").json()["status"] == "archived"
    assert client.put(f"/admin/promotions/{pid}", json=P(bid), headers=admin).status_code == 409
    vs = client.get(f"/admin/promotions/{pid}/versions", headers=admin).json()
    assert [v["action"] for v in vs] == ["create", "submit", "approve", "publish", "pause", "hold", "release", "resume", "hold", "release", "stop", "archive"]
    assert vs[0]["snapshot"]["title"] == "Diwali drop" and vs[5]["note"] == "legal check" and all(v["version"] == 1 for v in vs)
    assert act(client, admin, pid, "nonsense").status_code == 404 and act(client, admin, "prm_nope", "submit").status_code == 404
    now = M.now_ms()
    assert live(client, admin, rev, P(bid, startAt=now + 3_600_000))["status"] == "scheduled"
    done = live(client, admin, rev, P(bid, startAt=now - 7_200_000, endAt=now - 3_600_000)); assert done["status"] == "completed"
    assert sid(client, riya) is None
    assert act(client, admin, done["id"], "archive").json()["status"] == "archived"
    db = SessionLocal(); acts = {x.action for x in db.query(M.Audit).filter(M.Audit.action.like("promotion.%"))}; db.close()
    assert {"promotion.create", "promotion.approve", "promotion.hold", "promotion.stop", "promotion.archive"} <= acts

def test_every_content_change_needs_review_by_someone_else(client, admin, riya):
    bob = staff(client, "u5"); bid = brand(client, admin); place()
    p = client.post("/admin/promotions", json=P(bid, title="First draft"), headers=admin).json(); pid = p["id"]
    act(client, admin, pid, "submit")
    assert act(client, bob, pid, "request_changes").status_code == 400  # say what to change
    assert act(client, bob, pid, "request_changes", reason="fix the title").json()["status"] == "changes_requested"
    e = client.put(f"/admin/promotions/{pid}", json=P(bid, title="Bob's version"), headers=bob).json()
    assert e["version"] == 2 and e["status"] == "changes_requested" and e["editedBy"] == "@rohan.plays"
    r = client.put(f"/admin/promotions/{pid}", json={**P(bid, title="Opened before Bob's change"), "version": 1}, headers=admin)
    assert r.status_code == 409 and "@rohan.plays" in r.json()["detail"]  # Bob's change isn't overwritten
    act(client, bob, pid, "submit")
    assert act(client, bob, pid, "approve").status_code == 403  # Bob changed it last
    assert act(client, admin, pid, "approve").json()["status"] == "live" and slot(client, riya)["title"] == "Bob's version"
    e = client.put(f"/admin/promotions/{pid}", json=P(bid, title="Edited live"), headers=admin).json()
    assert e["status"] == "in_review" and e["version"] == 3 and sid(client, riya) is None  # not served until reviewed again
    assert act(client, bob, pid, "approve").json()["status"] == "live"
    # rollback is a content change too: whoever rolls back can't approve it — even back to a version that was never reviewed
    r = act(client, bob, pid, "rollback", version=1).json()
    assert r["title"] == "First draft" and r["version"] == 4 and r["status"] == "in_review" and r["mine"] is True
    assert act(client, bob, pid, "approve").status_code == 403
    assert act(client, bob, pid, "rollback", version=4).status_code == 404 and act(client, bob, pid, "rollback", version=99).status_code == 404
    assert act(client, bob, pid, "rollback").status_code == 404
    # the check is on the account, not on the handle (a handle can be changed)
    db = SessionLocal(); db.get(M.User, "u5").handle = "@someone.else"; db.commit(); db.close()
    assert act(client, bob, pid, "approve").status_code == 403
    assert act(client, admin, pid, "approve").json()["status"] == "live"
    assert [v["action"] for v in client.get(f"/admin/promotions/{pid}/versions", headers=admin).json()][-2:] == ["rollback", "approve"]

def test_brand_rules_labels_and_assigned_admins(client, admin, riya):
    amy, zed = staff(client, "u5"), staff(client, "u6"); place()
    own = brand(client, admin); partner = brand(client, admin, "Acme Foods", "partner")
    assert client.post("/admin/promotions", json=P(own, klass="commercial"), headers=admin).status_code == 400
    assert client.post("/admin/promotions", json=P(own, klass="external"), headers=admin).status_code == 400
    bad = client.post("/admin/promotions", json=P(partner, klass="official"), headers=admin)
    assert bad.status_code == 400 and "From LoopVib" in bad.json()["detail"]  # a partner can never be labelled as ours
    sp = live(client, admin, amy, P(partner, klass="commercial", title="Acme offer"))
    it = slot(client, riya)
    assert it["id"] == sp["id"] and it["label"] == "Sponsored" and it["labelText"] == "Sponsored · Acme Foods" and it["brand"]["name"] == "Acme Foods"
    assert it["skippable"] is True and it["skipAfterSec"] == 0 and it["maxSec"] == 0 and it["priority"] == "commercial"
    ours = live(client, admin, amy, P(own, klass="internal"))
    assert slot(client, riya)["labelText"] == "From LoopVib"  # own brands outrank sponsored on the ladder
    # an archived brand stops serving at once, and can't take new promotions
    client.post(f"/admin/brands/{own}/archive", headers=admin)
    assert sid(client, riya) == sp["id"]
    assert client.post("/admin/promotions", json=P(own), headers=admin).status_code == 400
    assert act(client, admin, ours["id"], "pause").status_code == 200 and act(client, admin, ours["id"], "resume").status_code == 409  # can't go live again under an archived brand
    client.post(f"/admin/brands/{own}/restore", headers=admin)
    assert act(client, admin, ours["id"], "resume").json()["status"] == "live"
    # ownership can't flip between ours and partner while promotions run (the label would become wrong)
    flip = client.put(f"/admin/brands/{partner}", json={"name": "Acme Foods", "ownership": "own"}, headers=admin)
    assert flip.status_code == 409 and "1 promotion" in flip.json()["detail"]
    # assigned admins
    assert client.put(f"/admin/brands/{partner}/admins", json={"userIds": ["u5"]}, headers=admin).status_code == 200
    assert client.post("/admin/promotions", json=P(partner, klass="commercial"), headers=zed).status_code == 403
    assert client.put(f"/admin/promotions/{sp['id']}", json=P(partner, klass="commercial", title="Zed's edit"), headers=zed).status_code == 403
    assert act(client, zed, sp["id"], "pause").status_code == 403
    mine = client.post("/admin/promotions", json=P(partner, klass="external", title="Amy's"), headers=amy); assert mine.status_code == 200
    assert client.put(f"/admin/promotions/{mine.json()['id']}", json=P(own, title="Moved"), headers=amy).status_code == 200  # may move it to a brand anyone can manage
    assert client.put(f"/admin/promotions/{ours['id']}", json=P(partner, klass="commercial"), headers=zed).status_code == 403  # …but nobody else can move one in
    act(client, amy, mine.json()["id"], "submit")
    assert act(client, zed, mine.json()["id"], "approve").status_code == 200  # review stays open to all marketing staff
    assert act(client, zed, sp["id"], "stop", reason="complaint").json()["status"] == "stopped"  # so does Instant Stop
    assert client.post("/admin/promotions", json=P(partner, klass="commercial"), headers=admin).status_code == 200  # the owner always can

def test_validation(client, admin):
    bid = brand(client, admin); partner = brand(client, admin, "Acme", "partner")
    def code(body): return client.post("/admin/promotions", json=body, headers=admin).status_code
    full = {"format": "fullscreen", "surfaces": ["launch"], "media": IMG}
    assert code(P(bid, **full)) == 200
    assert code(P(bid, format="fullscreen", surfaces=["home"], media=IMG)) == 400 and code(P(bid, surfaces=["launch"])) == 400 and code(P(bid, **{**full, "surfaces": ["launch", "home"]})) == 400
    assert code(P(bid, **{**full, "media": None})) == 400 and code(P(bid, format="image")) == 400 and code(P(bid, format="video", media=IMG)) == 400
    assert code(P(bid, format="text", media=IMG)) == 400 and code(P(bid, format="carousel")) == 400 and code(P(bid, surfaces=["chat_list"])) == 400 and code(P(bid, surfaces=[])) == 400
    assert code(P(bid, skippable=False, maxSec=5)) == 400  # only the full-screen slot can be non-skippable
    WHY = {"mandatoryReason": "Safety update every person must see once"}
    assert code(P(bid, **full, skippable=False, maxSec=10, **WHY)) == 400 and code(P(bid, **full, skippable=False, maxSec=6, **WHY)) == 200
    assert code(P(bid, **full, skippable=False, maxSec=6)) == 400 and code(P(bid, **full, skippable=False, maxSec=6, mandatoryReason="short")) == 400   # gap L1554: a mandatory one says why
    assert code(P(bid, modules=["hush"])) == 400  # Hush stays ad-free
    assert code(P(bid, cta={"label": "Open"})) == 400 and code(P(bid, cta={"label": "Open", "deepLink": "vibeloop://open/Stash?id=1"})) == 200
    assert code(P(bid, cta={"label": "Open", "deepLink": "javascript:alert(1)"})) == 422 and code(P(bid, cta={"label": "Open", "url": "http://insecure.example"})) == 422
    assert code(P(bid, zone={"strict": True})) == 400 and code(P(bid, zone={"pins": ["012345"]})) == 422 and code(P(bid, zone={"states": ["Tamil Nadu"]})) == 422
    assert code(P(bid, startAt=2000, endAt=1000)) == 400 and code(P(bid, perUserDaily=0)) == 422 and code(P("brd_nope")) == 400
    assert code(TOAST(bid)) == 200 and code(TOAST(bid, text=" ")) == 400 and code(TOAST(bid, modules=[])) == 400 and code(TOAST(bid, media=IMG)) == 400
    assert code(TOAST(bid, format="carousel")) == 400 and code(TOAST(bid, screens=["Home", "bad screen!"])) == 422
    assert code(TOAST(bid, style={"durationSec": 999})) == 422 and code(TOAST(bid, style={"colors": {"fg": "red", "bg": "#000000"}})) == 422
    low = client.post("/admin/promotions", json=TOAST(bid, style={"colors": {"fg": "#777777", "bg": "#888888"}}), headers=admin)
    assert low.status_code == 400 and "4.5:1" in low.json()["detail"]
    assert code(TOAST(bid, style={"colors": {"fg": "#FFFFFF", "bg": "#1B2F86"}})) == 200
    assert code(TOAST(bid, format="popup", style={"dismissible": False})) == 400  # a modal nobody can close
    assert code(TOAST(partner, klass="commercial")) == 200 and code(TOAST(partner, klass="commercial", modules=["glow", "hush"])) == 400
    assert code(TOAST(partner, klass="commercial", format="popup")) == 400 and code(TOAST(partner, klass="commercial", style={"dismissible": False})) == 400
    assert code(TOAST(bid, modules=["glow", "hush"], format="popup")) == 200  # our own notices may show in Hush

def test_ladder_location_caps_and_teens(client, admin, riya):
    rev = staff(client, "u5"); bid = brand(client, admin); place()
    a = live(client, admin, rev, P(bid, klass="internal", priority=50, title="internal", perUserDaily=20))
    b = live(client, admin, rev, P(bid, klass="essential", title="essential TN", zone={"strict": True, "states": ["tn"]}, perUserDaily=1))
    assert sid(client, riya) == a["id"]  # strict: no known location, no serve
    assert sid(client, riya, state="TN") == b["id"]  # essential outranks internal
    assert sid(client, riya, state="TN") == a["id"]  # b's daily cap (1) is used up
    c = live(client, admin, rev, P(bid, klass="essential", title="not KA", zone={"excludeStates": ["KA"]}))
    assert sid(client, riya, state="KA") == a["id"] and sid(client, riya, state="AP") == c["id"]
    act(client, admin, c["id"], "stop", reason="done")
    d = live(client, admin, rev, P(bid, klass="essential", title="loose TN", zone={"states": ["TN"]}, perUserDaily=20))
    assert sid(client, riya) == d["id"] and sid(client, riya, state="KA") == a["id"]  # not strict: unknown location still gets it, a known other state doesn't
    assert sid(client, riya, pin="636701") == a["id"]  # some location known, no match
    place(state="TN"); assert sid(client, riya) == d["id"]  # falls back to the saved state when the app sends none
    act(client, admin, d["id"], "stop", reason="done"); place()
    e = live(client, admin, rev, P(bid, klass="essential", title="IN strict", segment={"countries": ["in"]}, zone={"strict": True}, perUserDaily=20))
    assert sid(client, riya) == a["id"]
    place(country="IN"); assert sid(client, riya) == e["id"]
    place(country="AE"); assert sid(client, riya) == a["id"]
    act(client, admin, e["id"], "stop", reason="done"); place()
    f = live(client, admin, rev, P(bid, klass="essential", title="adults", segment={"adultsOnly": True}, perUserDaily=20))
    assert f["segment"] == {"countries": [], "adultsOnly": True, "includeTeens": False}
    assert sid(client, riya) == a["id"]  # age unknown: not shown, like business ads
    place(birthDate="1995-01-01"); assert sid(client, riya) == f["id"]
    place(birthDate="2011-01-01", teen=True); assert sid(client, riya) == a["id"]
    act(client, admin, f["id"], "stop", reason="done")
    g = live(client, admin, rev, P(bid, format="fullscreen", surfaces=["launch"], media=IMG, perUserDaily=20))
    assert sid(client, riya, surface="launch") is None  # teens never get the full-screen slot
    place(birthDate="1995-01-01")
    it = slot(client, riya, surface="launch"); assert it["id"] == g["id"] and it["format"] == "fullscreen" and it["skipAfterSec"] == 5 and it["media"] == IMG
    act(client, admin, g["id"], "stop", reason="done")
    # non-skippable: off unless switched on, then at most two a day
    ns = live(client, admin, rev, P(bid, format="fullscreen", surfaces=["launch"], media=IMG, skippable=False, maxSec=5, perUserDaily=20, mandatoryReason="Launch notice everyone sees once"))
    assert sid(client, riya, surface="launch") is None
    client.put("/admin/promotions/settings", json={"nonSkippable": True}, headers=admin)
    got = [sid(client, riya, surface="launch") for _ in range(3)]
    assert got == [ns["id"], ns["id"], None]
    client.put("/admin/promotions/settings", json={"maxNonSkipSec": 3}, headers=admin)
    assert sid(client, login(client, "u4@demo.vibeloop.app"), surface="launch") is None  # longer than the cap now allows
    # format switch, then the kill switch
    client.put("/admin/promotions/settings", json={"formats": {"card": False}}, headers=admin)
    assert sid(client, riya) is None
    client.put("/admin/promotions/settings", json={"formats": {"card": True}}, headers=admin)
    assert sid(client, riya) == a["id"]
    client.post("/admin/promotions/kill", headers=admin)
    assert sid(client, riya) is None and client.get("/inapp/messages?screen=Home", headers=riya).json() == []

def test_events_count_only_for_what_was_served(client, admin, riya):
    rev = staff(client, "u5"); bid = brand(client, admin); place()
    a = live(client, admin, rev, P(bid, perUserDaily=20)); pid = a["id"]
    assert send(client, riya, pid) == {"accepted": 0, "ignored": 1}  # never served to this person
    assert sid(client, riya) == pid
    one = {"eventId": "ev_" + uuid.uuid4().hex, "promoId": pid, "type": "render", "deviceId": DEV, "surface": "home"}
    assert client.post("/promos/events", json={"events": [one, one]}, headers=riya).json() == {"accepted": 1, "ignored": 1}  # same id twice in a batch
    assert client.post("/promos/events", json={"events": [one]}, headers=riya).json() == {"accepted": 0, "ignored": 1}  # …and on a retry
    assert send(client, riya, pid, dev="dev-other-device")["accepted"] == 0  # a device it wasn't served to
    assert send(client, riya, pid, "serve")["accepted"] == 0  # serves are recorded by the server only
    assert client.post("/promos/events", json={"events": [{"eventId": "srv_" + "a" * 20, "promoId": pid, "type": "click", "deviceId": DEV}]}, headers=riya).json()["accepted"] == 0
    assert send(client, riya, "prm_nope")["accepted"] == 0
    other = login(client, "u4@demo.vibeloop.app")
    assert send(client, other, pid, "click")["accepted"] == 0  # someone it was never served to can't add clicks
    assert send(client, riya, pid, "click", n=25) == {"accepted": 20, "ignored": 5}  # per-type daily cap
    assert send(client, riya, pid, "click")["accepted"] == 0
    r = reach(client, admin, pid)
    assert r["serve"] == {"events": 1, "accounts": 1, "devices": 1} and r["render"]["events"] == 1 and r["click"] == {"events": 20, "accounts": 1, "devices": 1}
    steps = lambda: client.get(f"/admin/promotions/{pid}/reach", headers=admin).json()["people"]  # noqa: E731
    assert steps() == {"offered": 1, "drawn": 1, "seen": 0}            # PROMO-4: people, not events; a tap alone is not "looked at"
    assert send(client, riya, pid, "view2s")["accepted"] == 1 and send(client, riya, pid, "complete")["accepted"] == 1 and steps() == {"offered": 1, "drawn": 1, "seen": 1}
    assert client.post("/promos/events", json={"events": []}, headers=riya).status_code == 422
    assert client.post("/promos/events", json={"events": [one] * 51}, headers=riya).status_code == 422
    assert client.post("/promos/events", json={"events": [one]}).status_code == 401
    # a serve without a device id (older client) accepts that person's events from any device
    b = live(client, admin, rev, P(bid, klass="essential", surfaces=["explore"]))
    assert client.get("/promos/slot?surface=explore", headers=riya).json()["item"]["id"] == b["id"]
    assert send(client, riya, b["id"], dev="whatever-device")["accepted"] == 1

def test_inapp_messages(client, admin, riya):
    rev = staff(client, "u5"); bid = brand(client, admin); partner = brand(client, admin, "Acme", "partner"); place()
    def msgs(screen="Home", module="glow", h=riya): return client.get(f"/inapp/messages?screen={screen}&module={module}&deviceId={DEV}", headers=h).json()
    m = live(client, admin, rev, TOAST(bid, modules=["glow", "hush"], screens=["Home"], style={"durationSec": 4, "colors": {"fg": "#FFFFFF", "bg": "#1B2F86"}}, perUserDaily=2,
                                       cta={"label": "See", "deepLink": "vibeloop://open/Stash"}))
    got = msgs(module="hush")
    assert [x["id"] for x in got] == [m["id"]] and got[0]["kind"] == "toast_top" and got[0]["durationSec"] == 4 and got[0]["dismissible"] is True
    assert got[0]["commercial"] is False and got[0]["colors"] == {"fg": "#FFFFFF", "bg": "#1B2F86"} and got[0]["cta"]["deepLink"] == "vibeloop://open/Stash"
    assert msgs("Profile") == []  # only on the screens it names
    for _ in range(4): msgs()
    assert reach(client, admin, m["id"])["serve"]["events"] == 1  # offered on every screen change, recorded once per person, device and day
    # the daily cap counts what the app really drew
    assert send(client, riya, m["id"], kind="inapp")["accepted"] == 1 and [x["id"] for x in msgs()] == [m["id"]]
    assert send(client, riya, m["id"], kind="inapp")["accepted"] == 1 and msgs() == []
    ad = live(client, admin, rev, TOAST(partner, klass="commercial", title="Acme deal", text="20% off"))
    assert [x["commercial"] for x in msgs()] == [True] and msgs(module="hush") == []  # never in Hush
    client.put("/admin/promotions/settings", json={"formats": {"toast": False}}, headers=admin)
    assert msgs() == []  # the toast switch covers toast_top and toast_bottom
    client.put("/admin/promotions/settings", json={"formats": {"toast": True}}, headers=admin)
    db = SessionLocal(); from app.promotions import Promotion
    db.get(Promotion, ad["id"]).style = {"durationSec": "soon", "colors": "blue"}; db.commit(); db.close()
    assert msgs()[0]["durationSec"] == 5  # a broken stored style can't take the endpoint down
    assert client.get("/inapp/messages?screen=Home").status_code == 401

def test_rbac(client, admin, riya):
    bid = brand(client, admin); sup = staff(client, "u6", "support")
    p = client.post("/admin/promotions", json=P(bid), headers=admin).json()
    for h in (sup, riya):
        assert client.get("/admin/promotions", headers=h).status_code == 403
        assert client.post("/admin/promotions", json=P(bid), headers=h).status_code == 403
        assert client.put(f"/admin/promotions/{p['id']}", json=P(bid), headers=h).status_code == 403
        assert act(client, h, p["id"], "submit").status_code == 403 and act(client, h, p["id"], "rollback", version=1).status_code == 403
        assert client.get(f"/admin/promotions/{p['id']}/versions", headers=h).status_code == 403
        assert client.get(f"/admin/promotions/{p['id']}/reach", headers=h).status_code == 403
    aud = staff(client, "u5", "auditor")  # read-only auditor: sees, can't change
    assert client.get("/admin/promotions", headers=aud).status_code == 200 and client.post("/admin/promotions", json=P(bid), headers=aud).status_code == 403
    assert client.get("/promos/slot?surface=home").status_code == 401
    assert client.get("/admin/promotions?status=draft", headers=admin).json()[0]["id"] == p["id"] and client.get("/admin/promotions?status=live", headers=admin).json() == []
    assert client.put("/admin/promotions/settings", json={"formats": {"card": False}}, headers=admin).status_code == 200  # /settings is not taken for a promotion id


def test_row1554_a_paid_or_partner_promotion_never_reads_like_a_notice_from_vibeloop(client, admin):
    """ONE LIST 1554: commercial/external promotions can't borrow our voice (title, text, button, brand name; look-alikes too); our own notices can."""
    bid = brand(client, admin); partner = brand(client, admin, "Acme", "partner")
    def code(body): return client.post("/admin/promotions", json=body, headers=admin).status_code
    for t, x in (("LoopVib: claim your reward", ""), ("Vibe-Loop deals", ""), ("V1be.L00p week", ""), ("Vib\u200beLoop", ""), ("VibeL\u043eop", ""), ("V\u00edbeL\u00f6op", ""),
                 ("Security alert", "Tap now"), ("Sale", "Verify your account to keep it"), ("Your account is suspended", ""), ("Account locked", ""),
                 ("Official notice", ""), ("Team Vibe says hi", ""), ("System update", "reset your password"), ("Your OTP", ""), ("Finish KYC", ""),
                 ("Action required", ""), ("Payment failed", "try again"), ("Refund issued", ""), ("Log in to claim", ""), ("Hush team", ""), ("Glow", "")):
        assert code(TOAST(partner, klass="commercial", title=t, text=x)) == 400, t
        assert code(TOAST(partner, klass="external", title=t, text=x)) == 400, t
    assert code(TOAST(partner, klass="commercial", title="Diwali drop", text="50% off shoes", cta={"label": "LoopVib help", "url": "https://acme.example"})) == 400   # the button
    fake = brand(client, admin, "LoopVib Support", "partner")
    assert code(TOAST(fake, klass="commercial", title="Diwali drop")) == 400                                                                  # the brand's own name
    for ok in ("Diwali drop", "Official store: 50% off", "official merchandise", "Glow serum, solar system toys", "Hush puppies on sale"):
        assert code(TOAST(partner, klass="commercial", title=ok, text="50% off shoes")) == 200, ok
    assert code(TOAST(bid, title="LoopVib: security alert", text="Check your account")) == 200          # our own notices keep their words
