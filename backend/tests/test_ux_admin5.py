"""UX lane 5 (admin): what a staff member can do, work queue details, background files, the first page's queues, who has a switch."""
from app import models as M
from app.db import SessionLocal
from app.perms import DEFAULT_MATRIX, expand_actions
from tests.conftest import login


def as_role(client, role, uid="u5"):
    db = SessionLocal(); u = db.get(M.User, uid); u.role = role; db.commit(); email = u.email; db.close()
    return login(client, email)


def test_can_do_and_role_preview(client, admin):
    h = as_role(client, "moderator")
    r = client.get("/admin/staff/u5/can-do", headers=admin).json()
    assert r["role"] == "moderator" and set(r["perms"]) == expand_actions(set(DEFAULT_MATRIX["moderator"])) and "users" in r["areas"]
    p = client.get("/admin/staff/u5/can-do?role=support", headers=admin).json()["ifRole"]
    assert set(p["gain"]) == set(p["perms"]) - set(r["perms"]) and set(p["lose"]) == set(r["perms"]) - set(p["perms"])
    assert client.get("/admin/staff/u5/can-do?role=wizard", headers=admin).status_code == 400
    assert client.get("/admin/staff/nobody/can-do", headers=admin).status_code == 404
    assert client.get("/admin/staff/u5/can-do", headers=h).status_code == (200 if "roles.read" in DEFAULT_MATRIX["moderator"] else 403)


def test_work_meta_priority_owner_due_and_feedback_state(client, admin):
    assert client.put("/admin/work-meta/orgs/o1", headers=admin, json={"priority": "urgent", "owner": "me", "dueAt": 2_000_000_000_000}).status_code == 200
    m = client.get("/admin/work-meta/orgs", headers=admin).json()["o1"]
    assert m["priority"] == "urgent" and m["owner"] and m["dueAt"] == 2_000_000_000_000
    r = client.put("/admin/work-meta/orgs/o1", headers=admin, json={"owner": "", "clearDue": True}).json()
    assert "owner" not in r and "dueAt" not in r and r["priority"] == "urgent"
    assert client.put("/admin/work-meta/orgs/o1", headers=admin, json={"owner": "nobody-like-this"}).status_code == 400
    assert client.put("/admin/work-meta/feedback/00001:ab", headers=admin, json={"state": "looking"}).json()["state"] == "looking"
    assert client.put("/admin/work-meta/feedback/x", headers=admin, json={"state": "lost"}).status_code == 422
    assert client.get("/admin/work-meta/secret", headers=admin).status_code == 404
    db = SessionLocal(); assert db.query(M.Audit).filter(M.Audit.action == "work_meta.set").count() == 3; db.close()
    h = as_role(client, "support")      # support may not look at organisations (finance)
    assert client.get("/admin/work-meta/orgs", headers=h).status_code == 403
    assert client.get("/admin/work-meta/ideas", headers=h).status_code == 200


def test_export_made_in_background_only_its_maker_downloads(client, admin):
    from app import admin_exports as X
    r = client.post("/admin/exports", headers=admin, json={"path": "/admin/roles.csv", "name": "roles list.csv"}).json()
    assert r["status"] == "working" and r["name"] == "roles-list.csv"
    for t in list(X._threads): t.join(60)
    j = next(x for x in client.get("/admin/exports", headers=admin).json() if x["id"] == r["id"])
    assert j["status"] == "ready" and j["size"] > 10, j
    f = client.get(f"/admin/exports/{r['id']}/file", headers=admin)
    assert f.status_code == 200 and f.headers["cache-control"] == "no-store" and b"," in f.content
    h = as_role(client, "super_admin")
    assert client.get(f"/admin/exports/{r['id']}/file", headers=h).status_code == 404      # someone else's file is never named
    assert all(x["id"] != r["id"] for x in client.get("/admin/exports", headers=h).json())
    assert client.post("/admin/exports", headers=admin, json={"path": "/users/me/data", "name": "x"}).status_code == 400
    assert client.post("/admin/exports", headers=admin, json={"path": "/admin/exports", "name": "x"}).status_code == 400
    # the address's own rights apply: a role without them gets "failed" with the reason, never the file
    h = as_role(client, "support"); need = "audit.read" in expand_actions(set(DEFAULT_MATRIX["support"]))
    s = client.post("/admin/exports", headers=h, json={"path": "/admin/audit.csv", "name": "audit.csv"}).json()
    for t in list(X._threads): t.join(60)
    j = next(x for x in client.get("/admin/exports", headers=h).json() if x["id"] == s["id"])
    assert j["status"] == ("ready" if need else "failed"), j
    # kept an hour
    db = SessionLocal(); row = db.get(M.KV, (X.NS, r["id"])); row.value = {**row.value, "at": row.value["at"] - X.KEEP_MS - 1}; db.commit()
    assert X.sweep(db) >= 1 and db.get(M.KV, (X.FILES, r["id"])) is None; db.close()


def test_a_long_export_is_not_called_lost_by_another_server_process(client):
    """Two server processes run: the one that looks can't see the other's memory, only what the maker last said."""
    from app import admin_exports as X
    now = M.now_ms(); job = lambda **v: M.KV(ns=X.NS, value={"by": "usr_admin", "path": "/admin/roles.csv", "name": "a.csv", "status": "working", "at": now - 300_000, **v})
    long, lost, gone = job(beat=now - 5_000), job(beat=now - X.LOST_MS - 1), job(beat=now)
    long.key, lost.key, gone.key = "x_long", "x_lost", "x_gone"
    with SessionLocal() as db:
        db.add_all([long, lost, gone]); db.commit(); X.sweep(db)
        st = lambda k: db.get(M.KV, (X.NS, k), populate_existing=True).value["status"]
        assert (st("x_long"), st("x_lost")) == ("working", "failed")
        db.delete(db.get(M.KV, (X.NS, "x_gone"))); db.commit()
    X._beat("x_long"); X._finish("x_long", {"b64": "YQ==", "type": "text/csv"}, status="ready", size=1); X._finish("x_gone", {"b64": "YQ==", "type": "text/csv"}, status="ready", size=1)
    with SessionLocal() as db:
        v = db.get(M.KV, (X.NS, "x_long")).value; assert v["status"] == "ready" and v["error"] is None and v["beat"] >= now
        assert db.get(M.KV, (X.FILES, "x_long")) and db.get(M.KV, (X.FILES, "x_gone")) is None      # removed while it was being made: no file stays behind


def test_someone_else_changed_it_promos_catalogue_people(client, admin):
    p = client.post("/admin/promos", headers=admin, json={"title": "T", "placement": ["explore"], "target": {"global": True}, "active": False}).json()
    tag = next(x for x in client.get("/admin/promos", headers=admin).json() if x["id"] == p["id"])["tag"]
    r = client.patch(f"/admin/promos/{p['id']}?was={tag}", headers=admin, json={"title": "First"}); assert r.status_code == 200 and r.json()["tag"] != tag
    r = client.patch(f"/admin/promos/{p['id']}?was={tag}", headers=admin, json={"title": "Second, from the old copy"})
    assert r.status_code == 409 and r.json()["detail"]["code"] == "changed"
    assert client.patch(f"/admin/promos/{p['id']}", headers=admin, json={"title": "No tag: as before"}).status_code == 200
    c = client.get("/admin/catalog10k", headers=admin).json()["tag"]
    assert client.put("/admin/catalog10k/switch", headers=admin, json={"changes": [{"key": "M001", "app": "hush", "on": False}], "was": c}).status_code == 200
    assert client.put("/admin/catalog10k/switch", headers=admin, json={"changes": [{"key": "M001", "app": "hush", "on": None}], "was": c}).status_code == 409
    users = client.get("/admin/users", headers=admin).json(); v = next(x for x in users if x["role"] in ("creator", "fan", "viewer", "editor"))
    assert client.patch(f"/admin/users/{v['id']}?was={v['tag']}", headers=admin, json={"suspended": True}).status_code == 200
    assert client.patch(f"/admin/users/{v['id']}?was={v['tag']}", headers=admin, json={"suspended": False}).status_code == 409


def _all_yes(client, admin):
    """The first page as the owner sees it: {queue: how many wait}."""
    r = client.get("/admin/overview", headers=admin).json(); return {w["key"]: w["n"] for w in r["work"]}, r


def test_first_page_counts_every_queue_this_person_may_open(client, admin):
    from app import work_meta as W
    n, r = _all_yes(client, admin)
    assert set(n) >= set(W.QUEUES) and all(isinstance(x, int) for x in n.values()) and all(w["name"] and w["page"] for w in r["work"]), r["work"]
    for role in ("support", "moderator", "finance_admin"):
        h = as_role(client, role); mine = expand_actions(set(DEFAULT_MATRIX[role])); o = client.get("/admin/overview", headers=h)
        if o.status_code == 200: assert {w["key"] for w in o.json()["work"] if not w["key"].startswith("shop-")} == {k for k, q in W.QUEUES.items() if q.look in mine}, role


# KV queues: what a waiting row looks like, and the same row after somebody decided
WAITS = {"alerts": ("safety_alert", "a1", {"status": "open", "urgent": True, "at": 1}, {"status": "dismissed"}), "lawful": ("lawful", "l1", {"status": "logged", "at": 1}, {"status": "released"}),
         "signups": ("signupReview", "u3", {"state": "open", "score": 0.9, "at": 1}, {"state": "closed"}), "gifs": ("gifs", "g1", {"shared": "pending", "url": "/media/x.gif", "at": 1}, {"shared": "yes"}),
         "badges": ("badgeReq", "u3:artist", {"status": "pending", "at": 1}, {"status": "approved"}), "special": ("special", "u3:s1", {"state": "asked", "at": 1}, {"state": "yes"}),
         "followers": ("audienceReview", "u3", {"status": "requested", "at": 1}, {"status": "done"}), "pros": ("pro_verify", "u3", {"status": "pending", "at": 1}, {"status": "approved"}),
         "orgs": ("org", "adv_x", {"verification": {"status": "pending"}}, {"verification": {"status": "approved"}}), "companysignin": ("entSso", "c1", {"status": "waiting", "at": 1}, {"status": "on"}),
         "bizpages": ("biz_web", "adv_x", {"state": "waiting", "sentAt": 1}, {"state": "live"}), "colleges": ("institution", "i1", {"state": "asked", "at": 1}, {"state": "yes"}),
         "learnplaces": ("learnRoute", "l:1", {"status": "pending", "at": 1}, {"status": "verified"}), "learncerts": ("learncert", "u3:c1", {"status": "waiting", "at": 1}, {"status": "yes"}),
         "sponsors": ("hoodsponsor", "t1:adv_x", {"state": "accepted", "at": 1}, {"state": "live"}), "offers": ("winback", "shop:u3", {"items": [{"id": "o1", "state": "review"}, {"id": "o2", "state": "on"}]}, {"items": [{"id": "o1", "state": "on"}]}),
         "upi": ("utr_check", "ord1", {"state": "waiting", "at": 1}, {"state": "paid"}), "payproblems": ("pay_problem", "ord1", {"state": "open", "at": 1}, {"state": "done"}),
         "disputes": ("disputes", "d1", {"id": "d1", "status": "unmatched", "at": 1}, {"status": "won"}), "ideas": ("idea", "idea_1", {"status": "open", "by": "u3", "title": "x", "at": 1}, {"status": "planned"}),
         "faults": ("fault", "f1", {"solved": False, "last": 4_000_000_000_000}, {"solved": True, "last": 4_000_000_000_000})}


def test_a_waiting_item_is_counted_until_somebody_decides(client, admin):
    before, _ = _all_yes(client, admin); db = SessionLocal()
    for ns, key, waits, _d in WAITS.values(): db.merge(M.KV(ns=ns, key=key, value=waits))
    db.commit(); mid, _ = _all_yes(client, admin)
    assert {k: mid[k] - before[k] for k in WAITS} == dict.fromkeys(WAITS, 1)
    for ns, key, _w, done in WAITS.values(): db.merge(M.KV(ns=ns, key=key, value=done))
    db.commit(); db.close(); after, _ = _all_yes(client, admin); assert {k: after[k] for k in WAITS} == {k: before[k] for k in WAITS}


def test_feedback_waits_until_staff_put_a_state_on_it(client, admin):
    from app.routes_app_feedback import week
    key = f"{week():05d}:abcd"; db = SessionLocal(); was = _all_yes(client, admin)[0]["feedback"]
    db.merge(M.KV(ns="app_feedback", key=key, value={"app": "glow", "score": 2, "note": "The map is slow"})); db.merge(M.KV(ns="app_feedback", key=key + "2", value={"app": "glow", "score": 5, "note": ""})); db.commit(); db.close()
    assert _all_yes(client, admin)[0]["feedback"] == was + 1      # a score without words isn't work
    client.put(f"/admin/work-meta/feedback/{key}", headers=admin, json={"state": "looking"}); assert _all_yes(client, admin)[0]["feedback"] == was


def test_what_cannot_wait_is_said_only_to_who_may_open_it(client, admin):
    assert client.get("/admin/overview", headers=admin).json()["critical"].get("alertsUrgent") is None
    db = SessionLocal(); db.merge(M.KV(ns="safety_alert", key="a1", value={"id": "a1", "status": "open", "urgent": True, "at": 1}))
    db.add(M.PrivacyRequest(id="pr_old", user_id="u3", kind="export", status="pending", at=1)); db.commit(); db.close()
    c = client.get("/admin/overview", headers=admin).json()["critical"]; assert c["alertsUrgent"] == 1 and c["privacyLate"] >= 1
    h = as_role(client, "finance_admin"); mine = expand_actions(set(DEFAULT_MATRIX["finance_admin"])); o = client.get("/admin/overview", headers=h)
    if o.status_code == 200: assert ("alertsUrgent" in o.json()["critical"]) == ("moderation.read" in mine)


def test_every_queue_keeps_its_own_desks_right(client, admin):
    from app import shop_admin as SA, work_meta as W
    from app.perms import ACTION_PERMS, PERMISSIONS
    assert all({q.look, q.change} <= {*PERMISSIONS, *ACTION_PERMS} for q in W.QUEUES.values())
    assert set(SA.WORK) <= set(SA.DESKS)
    h = as_role(client, "support"); mine = expand_actions(set(DEFAULT_MATRIX["support"]))
    for k, q in W.QUEUES.items(): assert client.get(f"/admin/work-meta/{k}", headers=h).status_code == (404 if q.own else 200 if q.look in mine else 403), k
    for k in SA.WORK: assert client.get(f"/admin/work-meta/shop-{k}", headers=h).status_code == (200 if f"{SA.DESKS[k].area}.read" in mine else 403), k
    assert client.get("/admin/work-meta/shop-history", headers=admin).status_code == 404 and client.put("/admin/work-meta/tickets/t1", headers=admin, json={"priority": "high"}).status_code == 404
    assert client.put("/admin/work-meta/shop-sellers/st1", headers=admin, json={"owner": "me"}).json()["owner"]


def test_notes_on_a_persons_request_go_with_the_person():
    from app.erase_extra import BY_PERSON
    assert "work_meta" in BY_PERSON


def test_who_has_a_switch_by_place_person_and_rollout(client, admin):
    from app.config_resolver import USER_NS
    db = SessionLocal()
    db.merge(M.KV(ns="config", key="state:tn", value={"features": {"chatAlbums": True}}))
    db.merge(M.KV(ns=USER_NS, key="u5", value={"features": {"chatAlbums": False}})); db.commit(); db.close()
    w = client.get("/admin/features/center/chatAlbums/who", headers=admin).json()
    assert w["everyone"] is False and {"layer": "state:tn", "kind": "state", "on": True} in w["layers"]
    assert w["people"]["off"] >= 1 and "u5" not in w["names"]["off"] and any(w["names"]["off"])      # handles, never ids
    assert client.get("/admin/features/center/nothing-like-this/who", headers=admin).status_code == 404
    db = SessionLocal(); assert db.query(M.Audit).filter(M.Audit.action == "feature.who").count() == 1; db.close()
    h = as_role(client, "support")
    assert client.get("/admin/features/center/chatAlbums/who", headers=h).status_code == (200 if "config.read" in expand_actions(set(DEFAULT_MATRIX["support"])) else 403)


def test_who_acknowledged_an_announcement(client, admin):
    from app.announce_rules import AnnouncementAck as A, AnnouncementRule as R
    db = SessionLocal()
    db.add(M.Announcement(id="an_ux5", title="Our rules", body="Read them", audience="rules", by="admin"))
    db.add(R(announcement_id="an_ux5", version=2, priority="security", require_ack=True, triggers=["launch"], segment={}))
    db.add_all([A(announcement_id="an_ux5", version=2, user_id="u5", device_id="dev-00001", action="ack"),
                A(announcement_id="an_ux5", version=2, user_id="u5", device_id="dev-00002", action="ack"),
                A(announcement_id="an_ux5", version=2, user_id="u4", device_id="dev-00003", action="dismiss"),
                A(announcement_id="an_ux5", version=1, user_id="u3", device_id="dev-00004", action="ack")]); db.commit(); db.close()
    r = client.get("/admin/announcements/an_ux5/acks/people", headers=admin).json()
    assert r["version"] == 2 and len(r["people"]) == 2 and {p["action"] for p in r["people"]} == {"ack", "dismiss"}
    assert next(p for p in r["people"] if p["action"] == "ack")["devices"] == 2
    assert len(client.get("/admin/announcements/an_ux5/acks/people?action=ack", headers=admin).json()["people"]) == 1
    assert len(client.get("/admin/announcements/an_ux5/acks/people?version=1", headers=admin).json()["people"]) == 1
    assert client.get("/admin/announcements/nope/acks/people", headers=admin).status_code == 404
    db = SessionLocal(); assert db.query(M.Audit).filter(M.Audit.action == "announcement.ack_people").count() == 3; db.close()
    h = as_role(client, "moderator"); mine = expand_actions(set(DEFAULT_MATRIX["moderator"]))
    ok = bool({"content.read", "security.read"} & mine) and "users.read" in mine
    assert client.get("/admin/announcements/an_ux5/acks/people", headers=h).status_code == (200 if ok else 403)


def test_the_reason_typed_for_a_change_stands_beside_it(client, admin):
    """UX 45: the admin asks why once, for a change about money, keys or staff rights, and sends it as X-Reason (percent-encoded: a header holds no Tamil)."""
    from urllib.parse import quote
    def last(action):
        with SessionLocal() as db: return [x.detail for x in db.query(M.Audit).filter(M.Audit.action == action).order_by(M.Audit.id.desc()).limit(1)]
    say = {**admin, "X-Reason": quote("Festival offer\nபொங்கல்")}
    was = client.get("/admin/money/settings", headers=admin).json()["feePercent"]
    assert client.put("/admin/money/settings", headers=say, json={"feePercent": was + 1}).status_code == 200
    assert last("money.settings")[0].endswith("· Why: Festival offer பொங்கல்") and f"feePercent: {was} → {was + 1}" in last("money.settings")[0]
    assert client.put("/admin/money/settings", headers={**admin, "X-Reason": quote("Back again")}, json={"feePercent": was, "reason": "Back again"}).status_code == 200
    assert last("money.settings")[0].count("Back again") == 1      # the page sent it in the body too: said once
    lay = "/admin/config/role:moderator"
    assert client.put(lay, headers=say, json={"features": {"games": False}}).status_code == 200 and "reason: Festival offer" in last("config.layer_put")[0]
    assert client.delete(lay, headers={**admin, "X-Reason": quote("Not needed")}).status_code == 200
    n = last("admin.reason"); client.get("/admin/money/settings", headers=say); assert last("admin.reason") == n      # looking at a page is no change
    assert "· Why" not in str(last("work_meta.set")) and client.put("/admin/work-meta/orgs/o1", headers=admin, json={"priority": "high"}).status_code == 200 and "Why" not in last("work_meta.set")[0]


def test_a_line_that_is_only_an_id_stays_exact_and_the_second_person_reads_why(client, admin):
    from app.makerchecker import ApprovalRequest, gate
    from app.security import WHY, audit
    tok = WHY.set("The sum was wrong")
    try:
        with SessionLocal() as db:
            audit(db, "@x", "campaign.hold", "cmp_1"); db.flush(); rows = [(x.action, x.detail) for x in db.query(M.Audit).order_by(M.Audit.id.desc()).limit(2)][::-1]
            assert rows == [("campaign.hold", "cmp_1"), ("admin.reason", "campaign.hold cmp_1: The sum was wrong")]
            gate(db, db.get(M.User, "u1"), "fee", "ux45.test", {}, 0, "Fee 5 to 7", always=True)
            r = db.query(ApprovalRequest).filter(ApprovalRequest.target == "ux45.test").one(); assert r.summary == "Fee 5 to 7 · Why: The sum was wrong"; db.delete(r); db.commit()
    finally: WHY.reset(tok)
