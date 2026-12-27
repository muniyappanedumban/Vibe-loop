"""EM-19: new staff roles, module/zone scope, admin session lifetime, IP allow-list, break-glass, no private-content permission."""
import time, jwt
from app import models as M, perms as P
from app.config import JWT_SECRET
from app.db import SessionLocal
from tests.conftest import login
from tests.test_trust_safety import cfg


def staff(client, email, role, totp=False):
    with SessionLocal() as db:
        u = db.query(M.User).filter_by(email=email).first(); u.role = role; uid = u.id; db.commit()
    h = login(client, email)
    if totp:   # 2FA turned on after sign-in (signing in with 2FA would need the code step)
        with SessionLocal() as db: db.get(M.User, uid).totp_secret = "x"; db.commit()
    return h, uid

def aged(h, hours):
    c = jwt.decode(h["Authorization"][7:], JWT_SECRET, ["HS256"]); c["iat"] = c["auth"] = int(time.time()) - hours * 3600
    return {"Authorization": "Bearer " + jwt.encode(c, JWT_SECRET, "HS256")}


def test_new_roles_have_least_privilege():
    for r in P.NEW_ROLES:
        assert r in P.EDITABLE_ROLES and r in P.DEFAULT_MATRIX and len(r) <= 20
        assert set(P.DEFAULT_MATRIX[r]) <= P.ALL and "roles.manage" not in P.DEFAULT_MATRIX[r]
    assert "finance.write" not in P.DEFAULT_MATRIX["support_manager"] and "config.write" not in P.DEFAULT_MATRIX["brand_manager"]
    # no permission anywhere reads private (E2EE) message content: the area simply doesn't exist
    assert not any(p.startswith(("messages.", "private", "e2ee.")) for p in P.ALL)

def test_session_lifetime_and_ip_allowlist(client, admin):
    h, _ = staff(client, "u1@demo.vibeloop.app", "support_manager")
    assert client.get("/admin/users", headers=h).status_code == 200
    assert client.get("/admin/users", headers=aged(h, 13)).status_code == 401           # older than 12 h
    assert client.get("/admin/users", headers=aged(admin, 13)).status_code == 401       # owner too
    cfg(client, admin, {"security": {"adminIpAllow": "10.9.9.0/24"}})
    assert client.get("/admin/users", headers=h).status_code == 403                      # test client isn't on that network
    assert client.get("/admin/users", headers=admin).status_code == 200                  # owner never locked out
    cfg(client, admin, {"security": {"adminIpAllow": "testclient, 127.0.0.1"}})

def test_module_and_zone_scope(client, admin):
    h, uid = staff(client, "u1@demo.vibeloop.app", "hush_admin")
    assert client.put(f"/admin/staff/{uid}/scope", headers=h, json={"modules": ["hush"], "reason": "self"}).status_code == 403
    assert client.put(f"/admin/staff/{uid}/scope", headers=admin, json={"modules": ["hush"], "zones": ["tn"], "reason": "Hush team TN"}).json().items() >= {"userId": uid, "modules": ["hush"], "zones": ["TN"]}.items()   # R136 adds scope fields
    assert client.get("/admin/users?module=glow", headers=h).status_code == 403
    assert client.get("/admin/users?module=hush", headers=h).status_code == 200
    assert client.get("/admin/users?state=KA", headers=h).status_code == 403
    for p in ("ads/policy", "ads/policy?module=hush", "towns?module=glow"): assert client.get(f"/admin/{p}", headers=h).status_code == 403, p      # the query can't lift the address's side

def test_hush_or_glow_goes_by_the_whole_area():
    """/admin/feedback is not /admin/feed; ads and creator money belong to Glow. Every address the old rule knew still has its side."""
    import app.main
    from app.staff_security import _module_of as side
    assert side("/admin/feedback", None) is None and side("/admin/users", None) is None and side("/admin/users", "glow") == "glow" and side("/admin/ads/policy", "hush") == "glow"
    assert {side(f"/admin/{x}", None) for x in ("ads/policy", "earn/settings", "live", "advertisers")} == {"glow"}
    old = {"hush": "chat conv calls e2ee hush channels towns moods".split(), "glow": "posts feed flicks blinks sparks glow sounds ranking trends".split()}
    for p in app.main.app.openapi()["paths"]:
        for k, starts in old.items():
            if p.startswith(tuple(f"/admin/{s}" for s in starts)) and not p.startswith("/admin/feedback"): assert side(p, None) == k, p


def test_break_glass(client, admin):
    h, _ = staff(client, "u1@demo.vibeloop.app", "security_admin")
    assert client.post("/admin/break-glass", headers=h, json={"reason": "payments incident at night"}).status_code == 403   # needs 2FA
    h, uid = staff(client, "u1@demo.vibeloop.app", "security_admin", totp=True)
    assert client.get("/admin/money/settings", headers=h).status_code == 403            # finance isn't theirs
    r = client.post("/admin/break-glass", headers=h, json={"reason": "payments incident at night", "minutes": 10}).json(); assert r["active"]
    assert client.get("/admin/money/settings", headers=h).status_code == 200
    with SessionLocal() as db:
        owner = db.query(M.User).filter_by(role="owner").first()
        assert db.query(M.Notice).filter_by(user_id=owner.id).filter(M.Notice.title.like("Emergency admin access%")).count() == 1
        assert db.query(M.Audit).filter_by(action="staff.break_glass").count() == 1
    client.delete("/admin/break-glass", headers=h)
    assert client.get("/admin/money/settings", headers=h).status_code == 403
    h2, _ = staff(client, "u2@demo.vibeloop.app", "support")
    assert client.post("/admin/break-glass", headers=h2, json={"reason": "I want everything please"}).status_code == 403


def test_r136_scope_fields_apply_only_while_switched_on(client, admin):
    """R136 item 6: read-only, prepare-not-approve, money, export, campaigns and an end date; nothing changes while features.staff_scopes is OFF."""
    h, uid = staff(client, "u1@demo.vibeloop.app", "super_admin")
    assert client.put(f"/admin/staff/{uid}/scope", headers=admin, json={"readOnly": True, "moneyVisible": False, "export": False, "reason": "audit week", "campaignIds": ["c1"]}).status_code == 200
    assert client.get("/admin/money/settings", headers=h).status_code == 200          # switch OFF: today's behaviour
    b = client.get("/admin/config/layers", headers=admin).json()["layers"].get("base", {})
    cfg(client, admin, {**b, "features": {**(b.get("features") or {}), "staff_scopes": True}})
    assert "money" in client.get("/admin/money/settings", headers=h).json()["detail"]                          # money not visible
    assert "read-only" in client.put("/admin/config/base", headers=h, json=b).json()["detail"]                  # read-only
    assert "export" in client.get("/admin/money/orders.csv", headers=h).json()["detail"]
    client.put(f"/admin/staff/{uid}/scope", headers=admin, json={"reason": "prep only", "moneyVisible": True, "canApprove": False})
    assert "approve" in client.post("/admin/approvals/requests/x/approve", headers=h, json={}).json()["detail"]   # can prepare, not approve
    assert "approve" in client.post("/admin/payouts/x/decide", headers=h, json={}).json().get("detail", "")         # /decide counts as approving (vibeloop2 MED-1)
    assert client.get("/admin/money/settings", headers=h).status_code == 200
    with SessionLocal() as db:
        r = db.get(M.KV, ("staff_scope", uid)); r.value = {**r.value, "endsAt": 1}; db.commit()
    assert "ended" in client.get("/admin/users", headers=h).json()["detail"]
    assert client.put(f"/admin/staff/{uid}/scope", headers=h, json={"reason": "self", "readOnly": False}).status_code == 403   # nobody sets their own


def test_r136_old_zone_rows_keep_todays_rights_when_switched_on(client, admin):
    """vibeloop2 MED-2: an EM-19 zones-only scope must not lose approve, money or export when staff_scopes goes ON."""
    h, uid = staff(client, "u1@demo.vibeloop.app", "super_admin")
    with SessionLocal() as db: db.merge(M.KV(ns="staff_scope", key=uid, value={"modules": [], "zones": ["TN"]})); db.commit()
    b = client.get("/admin/config/layers", headers=admin).json()["layers"].get("base", {})
    cfg(client, admin, {**b, "features": {**(b.get("features") or {}), "staff_scopes": True}})
    assert client.get("/admin/money/settings", headers=h).status_code == 200
    assert client.get("/admin/money/orders.csv", headers=h).status_code != 403


def test_a_zone_limit_covers_people_lists_and_reports_without_naming_a_zone(client, admin):
    """Before, a limit counted only when the request itself said ?zone=; opening a person or a list ignored it."""
    h, uid = staff(client, "u1@demo.vibeloop.app", "super_admin")
    with SessionLocal() as db:
        a, b = db.query(M.User).filter(M.User.role == "creator", M.User.id != uid).order_by(M.User.id).limit(2).all(); a.state, b.state = "TN", "KA"; near, far = a.id, b.id
        ra, rb, rc = M.Report(reporter_id=uid, target=near, reason="x"), M.Report(reporter_id=uid, target=far, reason="x"), M.Report(reporter_id=uid, target="somewhere", reason="x")
        db.add_all([ra, rb, rc]); db.flush(); ids = [ra.id, rb.id, rc.id]
        db.merge(M.KV(ns="staff_scope", key=uid, value={"modules": [], "zones": ["TN"]})); db.commit()
    seen = {u["id"] for u in client.get("/admin/users", headers=h).json()}
    assert near in seen and far not in seen
    assert client.get(f"/admin/users/{near}/security", headers=h).status_code != 403
    assert "state" in client.get(f"/admin/users/{far}/security", headers=h).json()["detail"]
    assert {r["id"] for r in client.get("/admin/reports", headers=h).json()} & set(ids) == {ids[0]}
    assert client.patch(f"/admin/reports/{ids[1]}", headers=h, json={"status": "approved", "reasonCode": "ok"}).status_code == 403
    assert {near, far} <= {u["id"] for u in client.get("/admin/users", headers=admin).json()}      # the owner is never limited
    with SessionLocal() as db: db.delete(db.get(M.KV, ("staff_scope", uid))); db.commit()
    assert far in {u["id"] for u in client.get("/admin/users", headers=h).json()}      # no limit: as before


def test_a_zone_limit_covers_records_and_people_named_in_the_body(client, admin):
    """Money, tickets, appeals and privacy requests name a record, not a person: the record's owner counts."""
    h, uid = staff(client, "u1@demo.vibeloop.app", "super_admin")
    with SessionLocal() as db:
        a, b = db.query(M.User).filter(M.User.role == "creator", M.User.id != uid).order_by(M.User.id).limit(2).all(); a.state, b.state = "TN", "KA"; near, far = a.id, b.id
        made = {}
        for who in (near, far):
            o = M.Order(user_id=who, kind="tip", ref_id="z", amount=100, currency="INR", provider="razorpay"); t = M.Ticket(code=f"Z{who[-8:]}"[:12], reporter_id=who, category="other")
            ap = M.Appeal(user_id=who, kind="ban"); pr = M.PrivacyRequest(user_id=who, kind="access"); po = M.Payout(creator_id=who, amount=1, token_id="z")
            db.add_all([o, t, ap, pr, po]); db.flush()
            made[who] = [f"/admin/earn/creators/{who}", f"/admin/money/orders/{o.id}/recheck", f"/admin/support/tickets/{t.id}/reply", f"/admin/appeals/{ap.id}/decide", f"/admin/privacy/{pr.id}/nothing", f"/admin/payouts/{po.id}/send", f"/admin/kyc/{who}"]
        db.merge(M.KV(ns="staff_scope", key=uid, value={"modules": [], "zones": ["TN"]})); db.commit()
    said = lambda path, body: str(client.post(path, headers=h, json=body).json().get("detail"))  # noqa: E731
    for path in made[far]: assert "this person's state" in said(path, {}), path
    for path in made[near]: assert "this person's state" not in said(path, {}), path
    orders = {w: p[1].split("/")[4] for w, p in made.items()}
    assert "this person's state" in said("/admin/money/refunds", {"orderId": orders[far]}) and "this person's state" not in said("/admin/money/refunds", {"orderId": orders[near]})
    read = lambda path: str(client.get(path, headers=h).json().get("detail"))  # noqa: E731
    with SessionLocal() as db: db.merge(M.KV(ns="disputes", key="z_far", value={"orderId": orders[far]})); db.commit()
    for path in (f"/admin/case-files/person/{far}/x.jpg", f"/admin/ledger/creators/{far}", "/admin/money/disputes/z_far"): assert "this person's state" in read(path), path
    r = client.post("/admin/money/disputes/z_far/resolve", headers=h, json={"outcome": "lost", "orderId": orders[near]}); assert "this person's state" in str(r.json()), r.text      # a near order in the body doesn't hide the far one
    from app.makerchecker import ApprovalRequest
    with SessionLocal() as db:
        rows = [ApprovalRequest(action="refund", target="refund.create", payload={"orderId": orders[w]}, requested_by="usr_other", requested_handle="o") for w in (far, near)]
        db.add_all(rows); db.commit(); ids = [x.id for x in rows]
    decide = [str(client.post(f"/admin/approvals/requests/{i}/reject", headers=h, json={"note": "not this one"}).json()) for i in ids]
    assert "this person's state" in decide[0] and "this person's state" not in decide[1]
    assert "people everywhere" in read("/admin/kv/disputes") and "people everywhere" not in str(client.get("/admin/kv/settings", headers=h).json())
    with SessionLocal() as db: t = M.Ticket(code="ZSUSPEND", reporter_id=near, category="other", target_type="user", target_id=far); db.add(t); db.commit(); tid = t.id
    say = lambda body: str(client.patch(f"/admin/speakup/{tid}", headers=h, json=body).json().get("detail"))  # noqa: E731
    assert "this person's state" in say({"action": "suspend_user"}) and "this person's state" not in say({"status": "reviewing"})
    with SessionLocal() as db: db.delete(db.get(M.KV, ("staff_scope", uid))); db.commit()


def test_every_admin_route_with_an_id_is_decided():
    """A new admin route that names a record: put it in RECORDS (staff_security.py), or here if it has no person of its own.
    The frozen ones are content, settings and businesses' campaigns: staff limited to one state still see those."""
    import pathlib
    from app.main import app
    from app.staff_security import RECORDS
    def walk(rs):
        for r in rs:
            if hasattr(r, "path"): yield r.path
            elif (inner := getattr(r, "original_router", None) or getattr(r, "router", None)) is not None: yield from walk(inner.routes)
    seen = {p for p in walk(app.routes) if p.startswith("/admin/") and "{" in p and "{uid}" not in p and not p.startswith(("/admin/money/refunds/", "/admin/money/disputes/"))
            and not any(p.startswith(a) and "{%s}" % n in p for a, n, _ in RECORDS)}
    frozen = set(pathlib.Path(__file__).with_name("staff_routes_without_a_person.txt").read_text().split())
    assert seen - frozen == set() and frozen - seen == set(), (sorted(seen - frozen), sorted(frozen - seen))


def test_staff_cannot_give_themselves_free_edits(client, admin):
    """The person is named by @ID in this path; the rule "somebody else decides what is about you" has to find them too."""
    h, uid = staff(client, "u1@demo.vibeloop.app", "super_admin")
    with SessionLocal() as db: mine = db.get(M.User, uid).handle
    for name in (mine, mine.lstrip("@")):
        r = client.put(f"/admin/magic-edit/people/{name}", headers=h, json={"free": True, "perDay": 5, "reason": "for my own pictures"})
        assert r.status_code == 403 and "about you" in r.text, r.text
    assert client.put("/admin/magic-edit/people/riya.chats", headers=h, json={"free": True, "perDay": 5, "reason": "a tester of the app"}).status_code == 200


def test_a_zone_limit_covers_the_lists_too(client, admin):
    """Opening a far person's record was refused, but the lists still showed them."""
    from app.staff_security import LISTS
    from app.db import Base
    h, uid = staff(client, "u1@demo.vibeloop.app", "super_admin")
    with SessionLocal() as db:
        a, b = db.query(M.User).filter(M.User.role == "creator", M.User.id != uid).order_by(M.User.id).limit(2).all(); a.state, b.state = "TN", "KA"; a.name, b.name = "Zonetest Near", "Zonetest Far"; near, far = a.id, b.id
        for w in (near, far):
            db.add_all([M.Order(id=f"or_z{w}", user_id=w, kind="tip", ref_id="z", amount=100, currency="INR", provider="razorpay"), M.Ticket(id=f"ti_z{w}", code=f"Y{w[-8:]}"[:12], reporter_id=w, category="other"),
                        M.Appeal(id=f"ap_z{w}", user_id=w, kind="ban"), M.PrivacyRequest(id=f"pr_z{w}", user_id=w, kind="access"), M.Payout(id=f"po_z{w}", creator_id=w, amount=1, token_id="z")])
        db.commit()
    paths = {"/admin/payouts": "po_z", "/admin/appeals": "ap_z", "/admin/privacy": "pr_z", "/admin/speakup": "ti_z", "/admin/money/orders": "or_z", "/admin/search?q=Zonetest": ""}
    for p, k in paths.items(): t = client.get(p, headers=h).text; assert k + near in t and k + far in t, p      # no limit: everybody
    with SessionLocal() as db: db.merge(M.KV(ns="staff_scope", key=uid, value={"modules": [], "zones": ["TN"]})); db.commit()
    for p, k in paths.items():
        r = client.get(p, headers=h); assert r.status_code == 200 and k + near in r.text and far not in r.text, (p, r.text[:300])
    for p in ("/admin/creators", "/admin/risk/flags", "/admin/ads/invoices", "/admin/gst/report", "/admin/audit", "/admin/uploads", "/admin/towns"): assert client.get(p, headers=h).status_code == 403, p
    assert client.get(f"/admin/users/{near}", headers=h).status_code == 200 and client.get("/admin/zones", headers=h).status_code == 200
    assert client.get("/admin/payouts", headers=admin).text.count("po_z") >= 2      # nobody else is narrowed
    known = {m.class_.__name__: m.class_ for m in Base.registry.mappers}; missing = [f"{n}.{c}" for n, c in LISTS.items() if n in known and not hasattr(known[n], c)]; assert not missing
    with SessionLocal() as db: db.delete(db.get(M.KV, ("staff_scope", uid))); db.commit()


def test_no_open_page_shows_somebody_from_another_state(client, admin):
    """Every page on the list is opened by somebody limited to TN, with records of a KA person in each table they come from."""
    from app.staff_security import LISTS, PEOPLE_PAGES, SETTINGS_PAGES
    from app.db import Base
    from app.main import app
    h, uid = staff(client, "u1@demo.vibeloop.app", "super_admin"); wrote = set()
    with SessionLocal() as db:
        far = db.query(M.User).filter(M.User.role == "creator", M.User.id != uid).first(); far.state, far.name = "KA", "Farperson Zed"; fid, handle = far.id, far.handle; db.commit()
        for m in Base.registry.mappers:
            if not (col := LISTS.get(m.class_.__name__)): continue
            v = {col: fid}
            for c in m.columns:
                if c.key in v or c.nullable or c.default is not None or c.server_default is not None or (c.primary_key and c.autoincrement is True) or (c.primary_key and str(c.type).upper() in ("INTEGER", "BIGINT")): continue
                t = str(c.type).upper(); v[c.key] = {} if "JSON" in t else False if "BOOL" in t else 1 if "INT" in t or "FLOAT" in t or "NUMERIC" in t else ("z" + m.class_.__name__)[:getattr(c.type, "length", None) or 20]
            try:
                with db.begin_nested(): db.add(m.class_(**v)); db.flush()
                wrote.add(m.class_.__name__)
            except Exception: pass      # noqa: BLE001      a table with rules of its own: the other test covers the main ones
        near = db.query(M.User).filter(M.User.role == "creator", M.User.id.notin_([uid, fid])).first(); near.state = "TN"
        db.add_all([M.Post(id="po_farz", author_id=fid, kind="thought", text="Farperson wrote this"), M.Loop(id="lo_farz", owner_id=fid, title="Farperson loop", template="x"),
                    M.Ticket(id="ti_farz", code="FARZ", reporter_id=near.id, category="harassment", target_type="user", target_id=fid, history=[{"at": 1, "result": "suspended " + handle}]), M.Ticket(id="ti_farp", code="FARP", reporter_id=near.id, category="harassment", target_type="post", target_id="po_farz")])
        db.merge(M.KV(ns="staff_scope", key=uid, value={"modules": [], "zones": ["TN"]})); db.commit()
    assert len(wrote) >= 12, wrote
    def walk(rs):
        for r in rs:
            if hasattr(r, "path"): yield r
            elif (inner := getattr(r, "original_router", None) or getattr(r, "router", None)) is not None: yield from walk(inner.routes)
    import re as _re
    there = {_re.sub(r"{[^}]+}", "{}", r.path) for r in walk(app.routes) if "GET" in (getattr(r, "methods", None) or ())}
    pages = (PEOPLE_PAGES + " " + SETTINGS_PAGES).split(); assert not [p for p in pages if "/admin/" + p not in there]
    bad = {}
    for p in pages:
        if "{" in p: continue
        r = client.get("/admin/" + p + ("?q=Farperson" if p == "search" else ""), headers=h)
        if r.status_code >= 500 or any(x in r.text for x in (fid, "Farperson", f'"{handle}"')): bad[p] = r.text[:160]
    one = client.get("/admin/speakup/ti_farz", headers=h); mails = client.get("/admin/identity", headers=h).json()["accountsPerEmail"]
    assert one.status_code == 200 and fid not in one.text and "outside your states" in one.text and "Farperson" not in one.text and len(mails) < len(client.get("/admin/identity", headers=admin).json()["accountsPerEmail"])
    assert handle not in one.text
    for act in ("warn", "remove_content", "suspend_user"): assert client.patch("/admin/speakup/ti_farp", headers=h, json={"action": act}).status_code == 403, act
    assert "Farperson wrote" in client.get("/admin/search?q=Farperson", headers=admin).text      # nobody else is narrowed
    with SessionLocal() as db: db.delete(db.get(M.KV, ("staff_scope", uid))); db.commit()
    assert not bad, bad


def test_an_idea_is_about_the_person_who_wrote_it(client):
    """Both of them, when two are combined: a state limit asks for each."""
    from types import SimpleNamespace as N
    from app.staff_security import people_named
    with SessionLocal() as db:
        for i, by in (("idea_a", "u1"), ("idea_b", "u2")): db.merge(M.KV(ns="idea", key=i, value={"by": by}))
        db.flush(); ask = lambda body: people_named(db, N(query_params={}, path_params={"iid": "idea_a"}, _json=body), "/admin/ideas/idea_a/merge") - {None}  # noqa: E731
        assert ask({}) == {"u1"} and ask({"into": "idea_b"}) == {"u1", "u2"} and ask({"into": ["x"]}) == {"u1"}


def test_a_match_room_message_and_ban_are_about_a_person(client):
    """vl5-decided: removing a match-room message is about its writer; a ban names its person in the body."""
    from types import SimpleNamespace as N
    from app.staff_security import people_named
    with SessionLocal() as db:
        db.merge(M.KV(ns="matchmsg", key="mt_a:msg1", value={"by": "u3", "text": "hi"})); db.flush()
        rm = N(query_params={}, path_params={"mid": "mt_a", "msg": "msg1"}, _json=None)
        assert people_named(db, rm, "/admin/match-vibes/mt_a/messages/msg1") == {"u3"}
        ban = N(query_params={}, path_params={"mid": "mt_a"}, _json={"userId": "u4", "on": True})
        assert people_named(db, ban, "/admin/match-vibes/mt_a/ban") == {"u4"}


def test_what_staff_decide_about_a_street_a_game_or_a_draw_is_about_its_sender(client):
    """A state limit and "not about yourself" have to find the person behind each of them (engines, 26 Dec)."""
    from types import SimpleNamespace as N
    from app.staff_security import people_named
    with SessionLocal() as db:
        for ns, i, by in (("street", "st_a", "u1"), ("madegame", "mg_a", "u2")): db.merge(M.KV(ns=ns, key=i, value={"by": by}))
        db.flush(); ask = lambda path, **p: people_named(db, N(query_params={}, path_params=p, _json=None), path)  # noqa: E731
        assert ask("/admin/street/issues/st_a", i="st_a") == {"u1"} and ask("/admin/made-games/mg_a", i="mg_a") == {"u2"} and ask("/admin/made-games/settings") == set()
        p = db.query(M.Post).first(); assert p and ask(f"/admin/draws/{p.id}/stop", pid=p.id) == {p.author_id}
