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


def test_first_page_counts_every_queue_and_what_is_critical(client, admin):
    q = client.get("/admin/overview", headers=admin).json()["queues"]
    assert {"appeals", "spam", "scan", "incidents", "incidentsSerious", "tickets", "ticketsUrgent"} <= set(q) and all(isinstance(v, int) for v in q.values())
    h = as_role(client, "support"); mine = expand_actions(set(DEFAULT_MATRIX["support"]))
    if "analytics.read" in mine or "users.read" in mine:      # whoever may open the first page sees only the queues they may open
        r = client.get("/admin/overview", headers=h)
        if r.status_code == 200: assert ("appeals" in r.json()["queues"]) == ("moderation.read" in mine)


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
