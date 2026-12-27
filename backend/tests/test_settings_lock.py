"""users.settings is one JSON and is written whole: it holds the deletion date, the restriction, the suspension and every privacy choice. A save that began before another one
was committed must put nothing of it back. Every writer asks private_account.fresh_settings first; the last test finds one that doesn't."""
import ast
import pathlib
import pytest
from app import ai_stop as A_stop
from app import main, models as M, private_account as PA, push, focus_modes as FM, notif_rules as NR, privacy_rules as PR, routes_duet as D, routes_hush_settings as HS, routes_onboarding as N, routes_ranking as RR, routes_signals as SG, routes_trust as T, safe_search as SS, storage_tools as ST
from tests.turns import blocked

U, STAFF = "sl_u", "usr_admin"
OTHERS = {"deleteAt": 8_888_888_888_888, "deleteRequestedAt": 1, "restrictedUntil": 8_888_888_888_888, "suspendedAt": 5, "nominee": {"name": "n"}, "allowDuets": False, "safeSearch": True, "notifRules": {"priority": ["x"]}, "privacyRules": {"hideOnlineFrom": ["x"]},
          "hush": {"photoVisibility": "nobody", "whoCanCall": "nobody"}, "push": {"messages": False}, "personalization": {"activity": False, "crossModule": False}, "focus": {"active": "work", "until": None, "stats": {}, "modes": {}}, "storageTools": {"warnBytes": None, "overrides": {"chat:c": {"photos": False}}}, "recallClearedAt": 7, "other": 1}
R = {   # route → (call, the keys it may change)
    "settings": (lambda u, db: main.put_settings({"currency": "INR"}, u, db), {"currency"}),
    "an old app's echo": (lambda u, db: main.put_settings({"currency": "INR", "deleteAt": None, "restrictedUntil": 0, "suspendedAt": None, "nominee": {}}, u, db), {"currency"}),
    "hush": (lambda u, db: HS.patch_hush(HS.HushPatch(typingVisible=False), u, db), {"hush"}), "quiet hours": (lambda u, db: HS.patch_hush(HS.HushPatch.model_validate({"quietHours": {"on": True}}), u, db), {"hush", "quietHours"}),
    "push": (lambda u, db: push.put_push_prefs(push.PushPrefs(social=False), u, db), {"push"}), "duets": (lambda u, db: D.account_setting(D.AllowIn(allow=True), u, db), {"allowDuets"}), "preset": (lambda u, db: N.privacy_preset(N.PresetIn(preset="open"), u, db), {"hush"}),
    "personalization": (lambda u, db: RR.put_personalization(RR.PersonalizationIn(crossModule=True), u, db), {"personalization"}), "reset": (lambda u, db: RR.reset_recommendations(u, db), {"personalization"}), "recent": (lambda u, db: SG.clear_recently_viewed(u, db), {"recallClearedAt"}),
    "safe search": (lambda u, db: SS.put_mine(SS.MineIn(on=False), u, db), {"safeSearch"}), "rules": (lambda u, db: NR.put_rules({"priority": []}, u, db), {"notifRules"}), "exceptions": (lambda u, db: PR.put_exceptions({"hideLastSeenFrom": []}, u, db), {"privacyRules"}),
    "ai": (lambda u, db: A_stop.put_own(A_stop.OwnIn(on=False), u, db), {"aiEnabled"}),
    "storage": (lambda u, db: ST.put_prefs({"warnBytes": None}, u, db), {"storageTools"}), "nominee": (lambda u, db: T.set_nominee(T.NomineeIn(name="Amma", relationship="mother", contact="a@b.co"), u, db), {"nominee"}), "no nominee": (lambda u, db: T.clear_nominee(u, db), {"nominee"}),
    "focus on": (lambda u, db: FM.activate({"mode": "work", "minutes": 5}, u, db), {"focus"}), "focus mode": (lambda u, db: FM.put_mode("work", {"mute": {"glow": True}}, u, db), {"focus"}), "focus reset": (lambda u, db: FM.reset_mode("work", u, db), {"focus"}),
    "flag": (lambda u, db: (T.flag(db, u, "bulk_same_text", "x"), db.commit()), {"restrictedUntil"}),
    "delete": (lambda u, db: T.request_delete(T.DeleteIn(confirm=u.handle), None, u, db), {"deleteAt", "deleteRequestedAt"}), "cancel": (lambda u, db: T.cancel_delete(None, u, db), {"deleteAt", "deleteRequestedAt"}),
    "suspend": (lambda u, db: main.admin_user(U, {"suspended": True}, db.get(M.User, STAFF), db, None), {"suspendedAt"}), "unsuspend": (lambda u, db: main.admin_user(U, {"suspended": False}, db.get(M.User, STAFF), db, None), {"suspendedAt"}),
    **{f"spam {a}": ((lambda u, db, a=a: T.admin_spam_act(db.query(M.SpamFlag).filter_by(user_id=U).first().id, T.SpamActIn(action=a), db.get(M.User, STAFF), db)), {"suspendedAt"} if a == "suspend" else {"restrictedUntil"}) for a in ("clear", "restrict", "unrestrict", "suspend")},
    "appeal": (lambda u, db: T.decide_appeal("sl_ap", T.DecideIn(decision="reverse"), db.get(M.User, STAFF), db), {"restrictedUntil"}),
}
class open_doors:
    """Switches, limits and messages: not what is proved here."""
    def __enter__(self):
        a = lambda *a, **k: None
        self.keep = [(m, n, getattr(m, n)) for m, n in ((N, "_need"), (NR, "need"), (PR, "need"), (ST, "need"), (FM, "guard"), (SS, "_on"), (T, "ua"), (T, "sec_event"), (T, "notify"))]
        for m, n, _ in self.keep: setattr(m, n, a)
        SS._on = lambda *x: True; T.ua = lambda db, k, *x: 30 if k == "privacy.deletionGraceDays" else True
    def __exit__(self, *x):
        for m, n, f in self.keep: setattr(m, n, f)
def person(S, st):
    with S() as db:
        u = db.get(M.User, U)
        if not u: u = M.User(id=U, email="sl_u@example.com", handle="@sl_u", name="n", role="creator", hue=1, password_hash="x", verified=True); db.add(u); db.flush(); db.add(M.SpamFlag(user_id=U, kind="k", detail="d")); db.add(M.Appeal(id="sl_ap", user_id=U, kind="restrict", target=U, reason="t")); db.flush()
        u.suspended = False; u.settings = dict(st); ap = db.get(M.Appeal, "sl_ap"); ap.status = "open"; db.commit()
def stale(S, name, before, meanwhile):
    """The request has read the person; then somebody else's save is committed; then the request goes on."""
    person(S, before)
    with S() as db:
        u = db.get(M.User, U); _ = u.settings; db.commit()
        with S() as o: o.get(M.User, U).settings = dict(meanwhile); o.commit()
        with open_doors(): R[name][0](u, db)
        db.commit()
    with S() as db: return dict(db.get(M.User, U).settings or {})
def nothing_is_put_back(S):
    person(S, OTHERS); want = _q(S, lambda db: dict(db.get(M.User, U).settings))      # as it is read: user_json fills in what a key lacks
    for name, (_, own) in R.items():
        now = stale(S, name, {"currency": "INR", "old": 1}, OTHERS); lost = {k for k in OTHERS if k not in own and now.get(k) != want[k]}
        assert not lost and "old" not in now, (name, lost, "old" in now)
def nothing_that_was_lifted_comes_back(S):
    """The other way round: what was taken away meanwhile (the deletion cancelled, the restriction lifted) stays away."""
    for name, (_, own) in R.items():
        now = stale(S, name, OTHERS, {"other": 2}); back = {k for k in OTHERS if k in now and k not in own and k != "other"}; assert not back and now["other"] == 2, (name, back)
def its_own_part_is_merged_too(S):
    """Inside its own key: the part another screen has just set stays."""
    h = lambda name: stale(S, name, {"hush": {"photoVisibility": "everyone"}}, {"hush": {"photoVisibility": "nobody"}})["hush"]
    assert h("hush")["photoVisibility"] == "nobody" and h("hush")["typingVisible"] is False and h("quiet hours")["photoVisibility"] == "nobody"
    assert stale(S, "push", {"push": {"messages": True}}, {"push": {"messages": False}})["push"] == {"messages": False, "social": False}
    f = lambda name: stale(S, name, {}, {"focus": {"stats": {"work": 3, "sleep": 4}}})["focus"]["stats"]; assert f("focus on")["sleep"] == 4 and f("focus mode")["sleep"] == 4 and f("focus reset")["sleep"] == 4
    assert stale(S, "rules", {}, {"notifRules": {"digest": {"on": True, "everyMin": 60}}})["notifRules"]["digest"]["on"] is True and stale(S, "storage", {}, {"storageTools": {"overrides": {"chat:c": {"photos": False}}}})["storageTools"]["overrides"]
    assert stale(S, "exceptions", {}, {"privacyRules": {"hideOnlineFrom": ["x"]}})["privacyRules"]["hideOnlineFrom"] == ["x"]
def what_the_route_writes_is_there(S):
    go = lambda name: stale(S, name, {}, dict(OTHERS))
    assert go("hush")["hush"]["typingVisible"] is False and go("push")["push"]["social"] is False and go("duets")["allowDuets"] is True and go("preset")["hush"]["photoVisibility"] != "nobody" and go("personalization")["personalization"]["crossModule"] is True
    assert go("reset")["personalization"]["resetAt"] and go("recent")["recallClearedAt"] != 7 and go("safe search")["safeSearch"] is False and go("rules")["notifRules"]["priority"] == [] and go("nominee")["nominee"]["name"] == "Amma" and "nominee" not in go("no nominee")
    assert go("focus mode")["focus"]["modes"]["work"]["mute"]["glow"] is True and go("delete")["deleteAt"] == OTHERS["deleteAt"] and stale(S, "delete", {}, {"other": 1})["deleteAt"] > M.now_ms() and "deleteAt" not in go("cancel") and go("suspend")["suspendedAt"] != 5 and "suspendedAt" not in go("unsuspend")
    assert "restrictedUntil" not in go("spam clear") and "restrictedUntil" not in go("spam unrestrict") and go("spam restrict")["restrictedUntil"] != 8_888_888_888_888 and go("spam suspend")["suspendedAt"] != 5 and "restrictedUntil" not in go("appeal")
    assert stale(S, "flag", {}, {"other": 1})["restrictedUntil"] > M.now_ms()
def what_was_set_before_is_kept(S):
    person(S, {"a": 1})
    with S() as db: u = db.get(M.User, U); u.name = "New"; u.suspended = True; PA.fresh_settings(db, u); assert (u.name, u.suspended) == ("New", True); db.commit()
    with S() as db: u = db.get(M.User, U); assert (u.name, u.suspended, u.settings) == ("New", True, {"a": 1})
def a_push_held_back_by_focus(S):
    person(S, {}); sleep = {"focus": {"active": "sleep", "until": None, "stats": {"sleep": 1}, "modes": {"sleep": {"mute": {"hush": True, "glow": True}}}}}
    with S() as db:
        u = db.get(M.User, U); u.settings = dict(sleep); db.commit(); _ = u.settings
        with S() as o: x = o.get(M.User, U); x.settings = {**x.settings, "deleteAt": 5}; o.commit()
        keep, FM.CAT.enabled = FM.CAT.enabled, lambda *a: True
        try: ok = FM.gate(db, u, "chat", {}); db.commit()
        finally: FM.CAT.enabled = keep
    with S() as db: st = db.get(M.User, U).settings; assert ok is False and st["deleteAt"] == 5 and st["focus"]["stats"]["sleep"] == 2
ERASED = {"deletedAt": 5, "deletedBy": "self"}
def an_erased_row_stays_as_it_is(S):
    """The save was let in before and waited for the erasure: it is refused, and what is left of the account gets nothing of it."""
    from fastapi import HTTPException
    staff = {n for n in R if n.startswith("spam") or n in ("suspend", "unsuspend", "appeal")}
    for name in R:
        person(S, {"currency": "INR", "deleteAt": 1})
        with S() as db:
            u = db.get(M.User, U); _ = u.settings; db.commit()
            with S() as o: o.get(M.User, U).settings = dict(ERASED); o.commit()
            with open_doors():
                try: R[name][0](u, db); code = 200
                except HTTPException as e: code = e.status_code
        with S() as db: x = db.get(M.User, U); assert code == (409 if name in staff else 401) and x.settings == ERASED and x.suspended is False and db.get(M.Appeal, "sl_ap").status == "open", (name, code, x.settings)
    person(S, {"focus": {"active": "sleep", "until": None, "stats": {"sleep": 1}, "modes": {"sleep": {"mute": {"hush": True, "glow": True}}}}})
    with S() as db:
        u = db.get(M.User, U); _ = u.settings; db.commit()
        with S() as o: o.get(M.User, U).settings = dict(ERASED); o.commit()
        keep, FM.CAT.enabled = FM.CAT.enabled, lambda *a: True
        try: assert FM.gate(db, u, "chat", {}) is False
        finally: FM.CAT.enabled = keep
        db.commit()
    with S() as db: assert db.get(M.User, U).settings == ERASED
def who_is_the_same_person(S):
    """The same account, or the same e-mail however it is written. Two accounts without an e-mail can't be told apart: they don't confirm each other (closed)."""
    from types import SimpleNamespace as N
    from app.privacy_act import _same
    a = lambda i, e: N(id=i, email=e)
    assert _same(a("1", "x@y.in"), a("1", "z@y.in")) and _same(a("1", "x@y.in"), a("2", "X@Y.IN")) and not _same(a("1", "x@y.in"), a("2", "xx@y.in")) and not _same(a("1", "x@y.in"), a("2", "")) and not _same(a("1", "x@y.in"), a("2", None))
    assert all(_same(a("1", x), a("2", y)) for x in ("", None) for y in ("", None))
def a_row_that_is_gone(S):
    from fastapi import HTTPException
    for staff, code in ((False, 401), (True, 409)):
        with S() as db:
            for who in (None, M.User(id="sl_gone")):
                if who is not None: db.add(M.User(id="sl_gone", email="g@x.in", handle="@sl_gone", name="g", role="creator", hue=1, password_hash="x")); db.commit(); who = db.get(M.User, "sl_gone"); db.execute(M.User.__table__.delete().where(M.User.id == "sl_gone")); db.commit()
                try: PA.fresh_settings(db, who, staff=staff); raise AssertionError("not refused")
                except HTTPException as e: assert e.status_code == code
def two_deletion_requests_one_date(S):
    person(S, {})
    with S() as db, S() as o, open_doors():
        u = db.get(M.User, U); _ = u.settings; db.commit(); R["delete"][0](o.get(M.User, U), o); first = o.get(M.User, U).settings["deleteAt"]
        o.get(M.User, U).settings = {**o.get(M.User, U).settings, "deleteAt": first + 5}; o.commit(); R["delete"][0](u, db)
    with S() as db: assert db.get(M.User, U).settings["deleteAt"] == first + 5 and len(db.query(M.PrivacyRequest).filter_by(user_id=U, kind="deletion").all()) == 1
STAFF2 = "sl_staff2"
def staff_carry_out_only_what_still_stands(S):
    """Each refusal leaves everything as it was and is written down; the allowed one stands beside it."""
    from fastapi import HTTPException
    from app import privacy_act as PA2
    done, keep = [], T.purge_user
    def purge(db, u, by): done.append((u.id, by))
    T.purge_user = purge; now = M.now_ms()
    def setup(st=None, kind="deletion", status="scheduled", at=now - 100, more=()):
        person(S, {"deleteAt": now - 10, "deleteRequestedAt": now - 100} if st is None else st); done.clear()
        with S() as db:
            for x in db.query(M.PrivacyRequest).filter_by(user_id=U): db.delete(x)
            for x in db.query(M.KV).filter(M.KV.ns.in_((PA2.NS, PA2.NS_START, PA2.NS_REJECT))): db.delete(x)
            for i, e in ((STAFF2, "sl2@example.com"), ("sl_same", "sl2@example.com")):
                if not db.get(M.User, i): db.add(M.User(id=i, email=e, handle="@" + i, name=i, role="owner", hue=1, password_hash="x", verified=True))
            db.flush(); db.add(M.PrivacyRequest(id="sl_pr", user_id=U, kind=kind, status=status, at=at))
            for n, (a, st2) in enumerate(more): db.add(M.PrivacyRequest(id=f"sl_pr{n}", user_id=U, kind="deletion", status=st2, at=a))
            db.commit()
    def go(who=STAFF, action="fulfil", rid="sl_pr", why="The documents are missing."):
        with S() as db:
            try: r = main.admin_privacy_act(rid, action, {"reason": why}, db.get(M.User, who), db); return getattr(r, "status_code", 200)
            except HTTPException as e: return e.status_code
    def state():
        with S() as db: return dict(db.get(M.User, U).settings), {x.id: x.status for x in db.query(M.PrivacyRequest).filter_by(user_id=U)}
    both = lambda: (go(), go(STAFF2))
    try:
        setup(); assert go() == 202 and done == [] and state()[1]["sl_pr"] == "scheduled" and go() == 202 and done == [] and go(STAFF2) == 200 and done == [(U, "@sl_staff2")] and state()[1]["sl_pr"] == "fulfilled" and go(STAFF2) == 409
        setup(status="pending"); assert both() == (409, 409) and done == []      # the form's own request has no date; dates that stand there are the app's
        setup(); assert go(STAFF2) == 202 and go("sl_same") == 202 and done == [] and go() == 200      # the same e-mail is the same person
        for words, kw in (("cancelled", {"status": "cancelled"}), ("rejected", {"status": "rejected"}), ("fulfilled", {"status": "fulfilled"}), ("no date", {"st": {}}), ("only one date", {"st": {"deleteAt": now - 10}}), ("odd dates", {"st": {"deleteAt": "x", "deleteRequestedAt": "y"}}), ("too early", {"st": {"deleteAt": now + 600_000, "deleteRequestedAt": now - 100}}),
                          ("an old request", {"at": now - 9_000_000}), ("a newer one runs", {"more": ((now - 50, "scheduled"),)}), ("erased", {"st": {"deletedAt": 5, "deletedBy": "self", "deleteAt": now - 10, "deleteRequestedAt": now - 100}})):
            setup(**kw); was = state(); assert both() == (409, 409) and done == [] and state() == was, words
            with S() as db: assert db.query(M.Audit).filter(M.Audit.action == "privacy.fulfil_refused").count() >= 2 and db.get(M.KV, (PA2.NS, "sl_pr")) is None, words
        setup(more=((now - 9_000_000, "cancelled"),)); assert both() == (202, 200)      # an old one that is over is in nobody's way
        setup(); assert go(U) == 409 and done == []
        setup(); assert go() == 202
        with S() as db: k = db.get(M.KV, (PA2.NS, "sl_pr")); k.value = {**k.value, "at": now - PA2.WAIT_MS - 1}; db.commit()
        assert go(STAFF2) == 202 and done == [] and go() == 200      # the first word was too old: it begins again
        setup(); go()      # between the two the person cancels
        with S() as db, open_doors(): T.cancel_delete(None, db.get(M.User, U), db)
        assert go(STAFF2) == 409 and done == []
        setup(kind="access", status="pending", st={}); assert go() == 200 and done == [] and state()[1]["sl_pr"] == "fulfilled" and go() == 409
        notes = lambda: [(n.title, n.body) for n in _q(S, lambda db: db.query(M.Notice).filter_by(user_id=U).all())]
        no = lambda who=STAFF, **k: go(who, "reject", **k)
        setup(); was = state(); assert [no(why=w) for w in ("", "no", "   short   ")] == [409] * 3 and state() == was and notes() == []      # without a reason: nothing
        assert no() == 202 and no() == 202 and state() == was and notes() == [] and no(STAFF2) == 200 and state() == ({}, {"sl_pr": "rejected"}) and len(notes()) == 1 and "The documents are missing." in notes()[0][1] and "won't be deleted on the date" in notes()[0][1] and no() == 409 and done == []
        setup(); assert no(STAFF2) == 202 and no("sl_same") == 202 and state()[1]["sl_pr"] == "scheduled" and no() == 200      # one person with two accounts isn't two, here either
        setup(status="cancelled"); assert no() == 409 and state()[1]["sl_pr"] == "cancelled"
        with S() as db: [db.delete(n) for n in db.query(M.Notice).filter_by(user_id=U)]; db.commit()
        setup(at=now - 9_000_000, status="pending", more=((now - 100, "scheduled"),)); was = state()[0]; assert (no(), no(STAFF2)) == (202, 200) and state() == (was, {"sl_pr": "rejected", "sl_pr0": "scheduled"}) and "won't be deleted on the date" not in notes()[-1][1]      # the deletion that runs is another request's: it runs on
        setup(kind="access", status="pending", st={"deleteAt": 5, "deleteRequestedAt": 4}); assert no() == 200 and state()[0] == {"deleteAt": 5, "deleteRequestedAt": 4}
        # the first one's right is asked again when the second one speaks
        for how in ({"suspended": True}, {"role": "creator"}, {"role": "moderator"}, {"settings": {"deletedAt": 1}}):
            for action in ("fulfil", "reject"):
                setup(); assert go(STAFF2, action) == 202
                with S() as db: b = db.get(M.User, STAFF2); [setattr(b, k, v) for k, v in how.items()]; db.commit()
                assert go(action=action) == 202 and done == [] and state()[1]["sl_pr"] == "scheduled", (how, action)
                with S() as db: b = db.get(M.User, STAFF2); b.suspended, b.role, b.settings = False, "owner", {}; db.commit()
                assert go(STAFF2, action) == 200
        setup(); was = state()      # suspended: they couldn't cancel, so nobody carries it out; unsuspended it goes on
        with S() as db: db.get(M.User, U).suspended = True; db.commit()
        row = next(x for x in _q(S, lambda db: main.admin_privacy(50, 0, db.get(M.User, STAFF), db)) if x["id"] == "sl_pr"); assert row["held"] is True and row["heldSince"] == now - 10
        assert both() == (409, 409) and done == [] and state() == was
        with S() as db: db.get(M.User, U).suspended = False; db.commit()
        assert both() == (202, 200)
        setup(); no(); assert next(x for x in _q(S, lambda db: main.admin_privacy(50, 0, db.get(M.User, STAFF), db)) if x["id"] == "sl_pr")["first"]["reason"] == "The documents are missing."
        from sqlalchemy import event as ev; setup()
        with S() as db:      # the list's questions don't grow with it
            a = db.get(M.User, STAFF); [db.add(M.PrivacyRequest(id=f"sl_many{n}", user_id=U, kind="access", at=n)) for n in range(30)]; db.commit(); n = []
            hook = lambda *x: n.append(1); ev.listen(db.get_bind(), "before_cursor_execute", hook)
            try: main.admin_privacy(50, 0, a, db)
            finally: ev.remove(db.get_bind(), "before_cursor_execute", hook)
            assert len(n) <= 8, len(n); [db.delete(db.get(M.PrivacyRequest, f"sl_many{i}")) for i in range(30)]; db.commit()
        setup(); go(); info = next(x for x in _q(S, lambda db: main.admin_privacy(50, 0, db.get(M.User, STAFF), db)) if x["id"] == "sl_pr"); assert info["first"]["action"] == "fulfil" and info["first"]["by"] and info["first"]["until"] > now and "held" not in info
        for odd in ([], "x", 5):      # a note nobody can read counts for nothing
            setup()
            with S() as db: db.add(M.KV(ns=PA2.NS, key="sl_pr", value=odd)); db.commit()
            assert both() == (202, 200), odd
            setup(at=5)
            with S() as db: db.add(M.KV(ns=PA2.NS_START, key="sl_pr", value=odd)); db.commit()
            assert both() == (409, 409) and done == [], odd
        assert go(action="other") == 400 and go(rid="nope") == 400
    finally: T.purge_user = keep
def a_request_without_a_date_is_no_dead_end(S):
    """Two of the staff start the app's own waiting time; the person is told, can cancel, and afterwards it goes the normal way."""
    from fastapi import HTTPException
    from app import privacy_act as PA2
    done, keep, told = [], T.purge_user, []
    T.purge_user = lambda db, u, by: done.append(u.id)
    def setup(st=None, kind="deletion", status="pending", role="creator", more=(), at=5):
        person(S, st or {"other": 1}); done.clear(); told.clear()
        with S() as db:
            for x in db.query(M.PrivacyRequest).filter_by(user_id=U): db.delete(x)
            for x in db.query(M.KV).filter(M.KV.ns.in_((PA2.NS, PA2.NS_START, PA2.NS_REJECT))): db.delete(x)
            for x in db.query(M.Notice).filter_by(user_id=U): db.delete(x)
            for i, e in ((STAFF2, "sl2@example.com"), ("sl_same", "sl2@example.com")):
                if not db.get(M.User, i): db.add(M.User(id=i, email=e, handle="@" + i, name=i, role="owner", hue=1, password_hash="x", verified=True))
            db.get(M.User, U).role = role; db.flush(); db.add(M.PrivacyRequest(id="sl_pr", user_id=U, kind=kind, status=status, at=at))
            for n, st2 in enumerate(more): db.add(M.PrivacyRequest(id=f"sl_pr{n}", user_id=U, kind="deletion", status=st2, at=1))
            db.commit()
    def go(who=STAFF, action="start"):
        with S() as db, open_doors():
            T.notify = lambda *a: told.append(a[0])
            try: r = main.admin_privacy_act("sl_pr", action, {"reason": "The documents are missing."}, db.get(M.User, who), db); return getattr(r, "status_code", 200)
            except HTTPException as e: return e.status_code
    state = lambda: _q(S, lambda db: (dict(db.get(M.User, U).settings), {x.id: x.status for x in db.query(M.PrivacyRequest).filter_by(user_id=U)}, [n.title for n in db.query(M.Notice).filter_by(user_id=U)]))
    try:
        setup(more=("pending", "rejected")); assert go(action="fulfil") == 409 and go() == 202 and go() == 202 and state()[0] == {"other": 1} and state()[2] == [] and go(STAFF2) == 200
        s, r, n = state(); now = M.now_ms(); assert abs(s["deleteAt"] - now - 30 * 86_400_000) < 60_000 and abs(s["deleteRequestedAt"] - now) < 60_000 and s["other"] == 1 and r == {"sl_pr": "scheduled", "sl_pr0": "merged", "sl_pr1": "rejected"} and n == [PA2.STARTED] and told == [U] and done == []
        assert go() == 409 and go(action="fulfil") == 409      # running; and the time isn't over
        with S() as db: u = db.get(M.User, U); u.settings = {**u.settings, "deleteAt": now - 1}; db.commit()
        assert go(action="fulfil") == 202 and go(STAFF2, "fulfil") == 200 and done == [U]
        setup(); go(); go(STAFF2)      # the person cancels: nothing may be carried out or started on this request again
        with S() as db, open_doors(): T.cancel_delete(None, db.get(M.User, U), db)
        assert state()[1] == {"sl_pr": "cancelled"} and "deleteAt" not in state()[0] and go() == 409 and go(action="fulfil") == 409
        setup(); go(); go(STAFF2)      # cancelled, and asked again in the app: the old one opens nothing
        with S() as db, open_doors(): T.cancel_delete(None, db.get(M.User, U), db); R["delete"][0](db.get(M.User, U), db)
        assert go(action="fulfil") == 409 and done == []
        for words, kw in (("cancelled", {"status": "cancelled"}), ("rejected", {"status": "rejected"}), ("fulfilled", {"status": "fulfilled"}), ("merged", {"status": "merged"}), ("an access request", {"kind": "access"}), ("runs already", {"st": {"deleteAt": 9, "deleteRequestedAt": 8}}), ("erased", {"st": {"deletedAt": 5, "deletedBy": "self"}}), ("staff", {"role": "support"}), ("owner", {"role": "owner"})):
            setup(**kw); was = state(); assert (go(), go(STAFF2)) == (409, 409) and state() == was and told == [], words
        setup(); assert go(STAFF2) == 202 and go("sl_same") == 202 and "deleteAt" not in state()[0] and go() == 200      # one person with two accounts isn't two
        setup(); assert go(U) == 409; go()
        with S() as db: k = db.get(M.KV, (PA2.NS_START, "sl_pr")); k.value = {**k.value, "at": 1}; db.commit()
        assert go(STAFF2) == 202 and go() == 200
        setup(); go(); go(STAFF2); assert go(action="reject") == 202 and go(STAFF2, "reject") == 200 and state()[0] == {"other": 1} and len(state()[2]) == 2 and _q(S, lambda db: db.get(M.KV, (PA2.NS_START, "sl_pr"))) is None
        info = lambda: next(x for x in _q(S, lambda db: main.admin_privacy(50, 0, db.get(M.User, STAFF), db)) if x["id"] == "sl_pr")
        setup(at=5); assert info()["overdue"] is True and info()["undated"] is True; setup(at=M.now_ms()); assert info()["overdue"] is False; go(); go(STAFF2); assert info()["undated"] is False and info()["deleteAt"]
        setup(status="rejected"); assert info()["overdue"] is False and info()["undated"] is False; setup(kind="access"); assert info()["overdue"] is True and "undated" not in info()
        # fulfil and start keep their words apart
        setup(); go(); k = _q(S, lambda db: db.get(M.KV, (PA2.NS, "sl_pr"))); assert k is None
    finally: T.purge_user = keep
def an_old_echo_puts_no_privacy_choice_back(S):
    """PUT /settings drops what has a route of its own; no app has ever written these there (the store sends one key, and never one of these)."""
    body = {k: OTHERS[k] for k in ("hush", "push", "privacyRules", "notifRules", "focus", "storageTools", "safeSearch", "allowDuets", "recallClearedAt", "nominee", "personalization")}
    now = {"hush": {"photoVisibility": "nobody"}, "allowDuets": False, "keep": 1}; person(S, now)
    with S() as db: main.put_settings({**{k: ({} if isinstance(v, dict) else v) for k, v in body.items()}, "allowDuets": True, "hush": {"photoVisibility": "everyone"}, "currency": "INR"}, db.get(M.User, U), db)
    assert _q(S, lambda db: db.get(M.User, U).settings) == {**now, "currency": "INR"}
def a_suspended_persons_deletion_is_held(S):
    """They can't sign in to cancel: the hourly purge leaves it, staff see it; unsuspended, it goes on."""
    done, keep = [], T.purge_user
    T.purge_user = lambda db, u, by: done.append(u.id)
    try:
        person(S, {"deleteAt": 5, "deleteRequestedAt": 4})
        with S() as db: db.get(M.User, U).suspended = True; db.commit(); T.purge_due(db)
        assert U not in done
        for how in ("staff", "appeal"):      # it ends: seven days to sign in and cancel, then the normal way
            for left, longer in ((-5, True), (3 * 86_400_000, True), (8 * 86_400_000, False)):
                now = M.now_ms(); person(S, {"deleteAt": now + left, "deleteRequestedAt": 4, "suspendedAt": 3, "k": 1}); done.clear()
                with S() as db:
                    [db.delete(n) for n in db.query(M.Notice).filter_by(user_id=U)]; u = db.get(M.User, U); u.suspended = True; db.get(M.Appeal, "sl_ap").kind = "ban"; db.commit(); a = db.get(M.User, STAFF)
                    with open_doors(): main.admin_user(U, {"suspended": False}, a, db, None) if how == "staff" else T.decide_appeal("sl_ap", T.DecideIn(decision="reverse"), a, db)
                with S() as db:
                    u = db.get(M.User, U); st, n = dict(u.settings), db.query(M.Notice).filter_by(user_id=U).count()
                    assert not u.suspended and "suspendedAt" not in st and st["deleteRequestedAt"] == 4 and st["k"] == 1 and (abs(st["deleteAt"] - now - 7 * 86_400_000) < 60_000 if longer else st["deleteAt"] == now + left) and n == int(longer), (how, left, st, n)
                    assert bool(T.my_deletion(u, db)["movedAt"]) is longer; T.purge_due(db); assert U not in done; u = db.get(M.User, U); u.settings = {**u.settings, "deleteAt": 5}; db.commit(); T.purge_due(db); assert U in done
                    db.get(M.Appeal, "sl_ap").kind = "restrict"; db.commit()
        person(S, {"deleteAt": 5, "deleteRequestedAt": 4})      # it wasn't suspended: nothing ends, nothing moves
        with S() as db: main.admin_user(U, {"suspended": False}, db.get(M.User, STAFF), db, None); assert db.get(M.User, U).settings["deleteAt"] == 5
        for odd in ({}, {"deleteAt": "x"}, {"deletedAt": 5, "deleteAt": 1}):
            with S() as db: u = db.get(M.User, U); u.settings = dict(odd); from app import privacy_act as PA2; assert PA2.after_suspension(db, u) is False and u.settings == odd; db.rollback()
    finally: T.purge_user = keep
def keeping_the_account_closes_every_request(S):
    from app import privacy_act as PA2
    def setup(st, *rows):
        person(S, st)
        with S() as db:
            for x in db.query(M.PrivacyRequest).filter_by(user_id=U): db.delete(x)
            for x in db.query(M.KV).filter(M.KV.ns.in_((PA2.NS, PA2.NS_START, PA2.NS_REJECT))): db.delete(x)
            for n, (k, st2) in enumerate(rows): db.add(M.PrivacyRequest(id=f"sl_pr{n}", user_id=U, kind=k, status=st2, at=n))
            db.commit()
    rows = lambda: _q(S, lambda db: [x.status for x in db.query(M.PrivacyRequest).filter_by(user_id=U).order_by(M.PrivacyRequest.id)])
    def cancel():
        with S() as db, open_doors(): return T.cancel_delete(None, db.get(M.User, U), db)
    for st in ({"deleteAt": 9, "deleteRequestedAt": 8, "k": 1}, {"k": 1}):
        setup(st, ("deletion", "pending"), ("deletion", "scheduled"), ("deletion", "rejected"), ("deletion", "fulfilled"), ("access", "pending"))
        assert cancel()["scheduled"] is False and rows() == ["cancelled", "cancelled", "rejected", "fulfilled", "pending"] and _q(S, lambda db: db.get(M.User, U).settings) == {"k": 1}
        assert cancel()["scheduled"] is False and rows()[:2] == ["cancelled", "cancelled"]
    def get(role="creator", selfdel=True):
        with S() as db, open_doors(): T.ua = lambda db, k, *x: selfdel if k == "privacy.selfDelete" else 30; u = db.get(M.User, U); u.role = role; db.commit(); return T.my_deletion(u, db)
    setup({}); g = get(); assert g == {"scheduled": False, "deleteAt": None, "requestedAt": None, "graceDays": 30, "allowed": True, "asked": None, "movedAt": None, "waits": "", "erasureHeld": False}
    setup({}, ("deletion", "rejected"), ("deletion", "pending"), ("deletion", "cancelled"), ("access", "pending")); assert get()["asked"] == {"status": "pending", "at": 1}
    setup({}, ("deletion", "rejected"), ("deletion", "scheduled")); assert get()["asked"] == {"status": "rejected", "at": 0}
    assert get(role="support")["allowed"] is False and get(role="owner")["allowed"] is False and get(selfdel=False)["allowed"] is False and get()["allowed"] is True
    def form(kind="deletion"):
        with S() as db: return main.privacy_request(kind, db.get(M.User, U), db)
    setup({}); a = form(); b = form(); assert a["id"] == b["id"] and rows() == ["pending"] and "Delete account" in a["message"] and b["message"] == a["message"]
    cancel(); c = form(); assert c["id"] != a["id"] and sorted(rows()) == ["cancelled", "pending"]
    setup({}); x, y = form("access"), form("access"); assert x["id"] != y["id"] and "message" not in x
    setup({"deleteAt": 9, "deleteRequestedAt": 8}, ("deletion", "scheduled")); assert form()["status"] == "scheduled" and rows() == ["scheduled"]
def _q(S, f):
    with S() as db: return f(db)
def an_old_row_in_the_callers_session_erases_nobody(S):
    """The caller's session still holds the person as they were (a member of the staff who once asked to be deleted starts the purge): what another one committed since decides."""
    for act in ("purge", "fulfil", "request"):
        now = M.now_ms(); person(S, {"deleteAt": now - 9, "deleteRequestedAt": now - 99})
        from app import privacy_act as PA2
        with S() as db:
            [db.delete(x) for x in db.query(M.PrivacyRequest).filter_by(user_id=U)]; [db.delete(k) for k in db.query(M.KV).filter(M.KV.ns.in_((PA2.NS, PA2.NS_START, PA2.NS_REJECT)))]; db.flush()
            db.add(M.PrivacyRequest(id="sl_old", user_id=U, kind="deletion", status="scheduled", at=now - 99)); db.add(M.KV(ns=PA2.NS, key="sl_old", value={"by": "nobody", "at": now})); db.commit()
        keep, T.purge_user, erased = T.purge_user, lambda db, u, by: erased.append(u.id), []
        try:
            with S() as db:
                old, req = db.get(M.User, U), db.get(M.PrivacyRequest, "sl_old"); _ = (old.settings, req.status); db.commit()
                with S() as o:      # cancelled meanwhile; "request": only the request, the dates still stand
                    if act == "request": o.get(M.PrivacyRequest, "sl_old").status = "cancelled"
                    else: o.get(M.User, U).settings = {"k": 1}
                    o.commit()
                if act == "purge": T.purge_due(db)
                else:
                    try: PA2.act(db, "sl_old", "fulfil", db.get(M.User, STAFF))
                    except Exception as e: assert getattr(e, "status_code", 0) == 409, repr(e)
                if act == "purge": db.refresh(old)      # purge_due finds who is due in the database (leaving._dated) and loads only them: U isn't, so it isn't loaded again
                assert (req.status == "cancelled") if act == "request" else old.settings == {"k": 1}, act      # read anew, the same object
        finally: T.purge_user = keep
        assert U not in erased, act
def decided_by_somebody_else_meanwhile(S):
    """An access request that the session still holds as waiting was rejected by another member of the staff: it is refused and stays rejected."""
    from fastapi import HTTPException
    from app import privacy_act as PA2
    for action in ("fulfil", "reject"):
        person(S, {})
        with S() as db: [db.delete(x) for x in db.query(M.PrivacyRequest).filter_by(user_id=U)]; db.flush(); db.add(M.PrivacyRequest(id="sl_acc", user_id=U, kind="access", status="pending", at=1)); db.commit()
        with S() as db:
            req = db.get(M.PrivacyRequest, "sl_acc"); _ = req.status; db.commit()
            with S() as o: o.get(M.PrivacyRequest, "sl_acc").status = "rejected" if action == "fulfil" else "fulfilled"; o.commit()
            with pytest.raises(HTTPException) as e: PA2.act(db, "sl_acc", action, db.get(M.User, STAFF), "A reason that is long enough.")
            assert e.value.status_code == 409
        with S() as db: assert db.get(M.PrivacyRequest, "sl_acc").status == ("rejected" if action == "fulfil" else "fulfilled")
CASES = [decided_by_somebody_else_meanwhile, an_old_row_in_the_callers_session_erases_nobody, who_is_the_same_person, keeping_the_account_closes_every_request, an_old_echo_puts_no_privacy_choice_back, a_suspended_persons_deletion_is_held, a_row_that_is_gone, a_request_without_a_date_is_no_dead_end, an_erased_row_stays_as_it_is, two_deletion_requests_one_date, staff_carry_out_only_what_still_stands, nothing_is_put_back, nothing_that_was_lifted_comes_back, its_own_part_is_merged_too, what_the_route_writes_is_there, what_was_set_before_is_kept, a_push_held_back_by_focus]
@pytest.mark.parametrize("case", CASES, ids=lambda f: f.__name__)
def test_rule(client, case):
    from app.db import SessionLocal
    case(SessionLocal)

@pytest.mark.parametrize("name", ["settings", "hush", "push", "flag", "spam clear", "focus on", "suspend", "appeal", "delete"])
def test_two_connections_at_once(client, name):
    """The deletion is in the middle of its transaction: the other save waits for it, and then keeps it."""
    import threading
    from app.db import SessionLocal as S
    person(S, {"restrictedUntil": 1}); done, err = threading.Event(), []
    def other():
        try:
            with S() as db: R[name][0](db.get(M.User, U), db); db.commit()
        except Exception as e: err.append(repr(e))
        done.set()
    with open_doors():
        with S() as db:
            u = db.get(M.User, U); PA.fresh_settings(db, u); u.settings = {**u.settings, "deleteAt": 9}; db.flush()
            t = threading.Thread(target=other); t.start(); assert blocked(t) and not done.is_set(), "it didn't wait"
            db.commit()
        t.join(20)
    with S() as db: assert done.is_set() and err == [] and db.get(M.User, U).settings["deleteAt"] == 9
def test_a_cancelled_deletion_is_not_carried_out(client):
    """The person's cancelling is in the middle of its transaction: staff's "fulfil" waits, asks again, and erases nobody."""
    import threading
    from fastapi import HTTPException
    from app.db import SessionLocal as S
    now = M.now_ms(); person(S, {"deleteAt": now - 9, "deleteRequestedAt": now}); out, done = [], threading.Event()
    from app import privacy_act as PA2
    with S() as db: db.add(M.User(id=STAFF2, email="sl2@example.com", handle="@sl2", name="s", role="owner", hue=1, password_hash="x", verified=True)); db.add(M.PrivacyRequest(id="sl_pr", user_id=U, kind="deletion", status="scheduled", at=now)); db.add(M.KV(ns=PA2.NS, key="sl_pr", value={"by": STAFF2, "at": now})); db.commit()
    def staff():
        try:
            with S() as db: main.admin_privacy_act("sl_pr", "fulfil", None, db.get(M.User, STAFF), db); out.append(200)
        except HTTPException as e: out.append(e.status_code)
        except Exception as e: out.append(repr(e))
        done.set()
    with S() as db:
        u = db.get(M.User, U); commit, db.commit = db.commit, db.flush
        with open_doors(): T.cancel_delete(None, u, db)
        t = threading.Thread(target=staff); t.start(); assert blocked(t) and not done.is_set(), "it didn't wait"
        db.commit = commit; db.commit()
    t.join(20)
    with S() as db: u = db.get(M.User, U); assert out == [409] and u.handle == "@sl_u" and not (u.settings or {}).get("deletedAt")
def test_a_save_waits_for_the_erasure_and_writes_nothing(client):
    import threading
    from fastapi import HTTPException
    from app.db import SessionLocal as S
    person(S, {}); out, done = [], threading.Event()
    def save():
        try:
            with S() as db: u = db.get(M.User, U); ready.set(); go.wait(10); R["nominee"][0](u, db); out.append(200)
        except HTTPException as e: out.append(e.status_code)
        except Exception as e: out.append(repr(e))
        done.set()
    ready, go = threading.Event(), threading.Event()
    with open_doors():
        t = threading.Thread(target=save); t.start(); assert ready.wait(10)
        with S() as db: T.purge_user(db, db.get(M.User, U), "self"); db.flush(); go.set(); assert blocked(t) and not done.is_set(); db.commit()
        t.join(20)
    with S() as db: st = db.get(M.User, U).settings; assert out == [401] and set(st) == {"deletedAt", "deletedBy"}

WITHOUT = {**{k: "a store's own settings (shop_stores), not a person's: that row is held FOR UPDATE here" for k in (("shop_hygiene.py", "desk_act"), ("shop_checks.py", "put_contact"), ("shop_place.py", "put_gallery"), ("shop_place.py", "act"), ("shop_finding.py", "choose"), ("shop_store_tools.py", "limits"), ("shop_trial.py", "act"), ("shop_trial.py", "stop"), ("shop_trial.py", "left"), ("shop_loyalty.py", "opt_in"), ("shop_alerts.py", "set_alerts"), ("home_desks.py", "helper_act"), ("home_services.py", "put_page"), ("shop_book.py", "put_offer"), ("shop_needs.py", "sweep"), ("shop_print.py", "put_prices"), ("shop_send.py", "put_days"), ("shop_store_tools.py", "busy"))},
           ("shop_erase.py", "erase"): "empties the settings of the stores of a person who is being erased, nothing is read first",
           ("shop_arrive.py", "put_arrive"): "a store's own settings (shop_stores), not a person's: store_of(lock=True) holds that row", ("shop_hubs.py", "set_hub"): "a store's own settings (shop_stores), not a person's: store_of(lock=True) holds that row", ("shop_pantry.py", "put_settings"): "a store's own settings (shop_stores), not a person's: store_of(lock=True) holds that row", ("shop_pickup.py", "put_hours"): "a store's own settings (shop_stores), not a person's: store_of(lock=True) holds that row", ("more_parts.py", "maker_put"): "a store's own settings (shop_stores), not a person's: store_of(lock=True) holds that row", ("routes_shop_store.py", "_set"): "a store's own settings (shop_stores), not a person's: store_of(lock=True) holds that row, or it was just made", ("new_accounts.py", "apply_defaults"): "a new account, not committed yet", ("glow_discovery.py", "discovery_reset"): "asks private_account.fresh first: the whole row (settings and social) read anew under the lock", ("privacy_act.py", "_start"): "called by act() under that lock", ("privacy_act.py", "_reject"): "called by act() under that lock", ("privacy_act.py", "after_suspension"): "called right after fresh_settings() by both", ("focus_modes.py", "save"): "called after fresh_settings()", ("focus_modes.py", "gate"): "a counter on a push worker: SKIP LOCKED, never waits", ("routes_trust.py", "purge_user"): "takes the row FOR UPDATE itself and replaces everything", ("routes_security.py", "mfa_setup"): "refreshes settings under FOR UPDATE itself", ("routes_security.py", "mfa_enable"): "the same", ("routes_deactivate.py", "_any_other_change_ends_it"): "an attribute listener: runs inside whoever sets suspended, after that caller asked (it only drops the deactivation marker)"}
READS = {"st", "data", "rules", "prefs", "personalization"}
def faults(name, src):
    """Functions that write .settings without asking first, or that read what they write BEFORE they ask."""
    seen, bad = set(), []
    for f in ast.walk(ast.parse(src)):
        if not isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)): continue
        own = [n.lineno for n in ast.walk(f) if isinstance(n, (ast.Assign, ast.AugAssign, ast.AnnAssign)) for t in (n.targets if isinstance(n, ast.Assign) else [n.target]) for e in (t.elts if isinstance(t, ast.Tuple) else [t]) if isinstance(e, ast.Attribute) and e.attr == "settings" and isinstance(e.value, ast.Name) and e.value.id != "self"]
        own += [n.lineno for n in ast.walk(f) if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "save" and name == "focus_modes.py"]
        own += [n.lineno for n in ast.walk(f) if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "setattr" and len(n.args) > 1 and getattr(n.args[1], "value", "") == "settings"]
        own += [n.lineno for n in ast.walk(f) if isinstance(n, ast.Call) and getattr(n.func, "attr", "") == "values" and any(k.arg == "settings" for k in n.keywords)]
        if not own: continue
        seen.add((name, f.name))
        if (name, f.name) in WITHOUT: continue
        asks = [(n.lineno, n.col_offset) for n in ast.walk(f) if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "fresh_settings"]
        if not asks or asks[0][0] > min(own): bad.append((name, f.name, "doesn't ask")); continue
        for n in ast.walk(f):      # a row that points at the person, or a flush, before the question: KEY SHARE first and more after, two such requests wait for each other
            if isinstance(n, ast.Call) and (n.lineno, n.col_offset) < min(asks) and getattr(n.func, "attr", getattr(n.func, "id", "")) in ("flush", "sec_event", "event", "merge") + (("add",) if any(k.arg == "user_id" for x in ast.walk(n) if isinstance(x, ast.Call) for k in x.keywords) else ()): bad.append((name, f.name, "writes before it asks"))
        for n in ast.walk(f):      # a value kept from a read that stands before the question
            if isinstance(n, ast.Assign) and (n.lineno, n.col_offset) < min(asks) and any((isinstance(x, ast.Attribute) and x.attr == "settings") or (isinstance(x, ast.Call) and getattr(x.func, "attr", getattr(x.func, "id", "")) in READS) for x in ast.walk(n.value)): bad.append((name, f.name, "reads before it asks"))
    return seen, bad
def test_every_writer_asks_first():
    seen, bad = set(), []
    for p in sorted(pathlib.Path(main.__file__).parent.rglob("*.py")): a, b = faults(p.name, p.read_text()); seen |= a; bad += b
    assert bad == [] and len(seen) >= 25 and set(WITHOUT) <= seen, (bad, len(seen), set(WITHOUT) - seen)
def test_the_rule_finds_the_faults():
    ok = "def f(db, u):\n    fresh_settings(db, u)\n    s = st(u); u.settings = s"; assert faults("x.py", ok)[1] == []
    for src in ("def f(db, u):\n    u.settings = {}", "def f(db, u):\n    s = st(u); fresh_settings(db, u)\n    u.settings = s", "def f(db, u):\n    s = dict(u.settings or {})\n    fresh_settings(db, u)\n    u.settings = s", "async def f(db, u):\n    u.settings = {}",
                "def f(db, u):\n    u.settings: dict = {}", "def f(db, u):\n    setattr(u, 'settings', {})", "def f(db):\n    db.execute(update(M.User).values(settings={}))", "def f(db, u):\n    u.settings = {}\n    fresh_settings(db, u)", "def f(db, u):\n    db.add(M.SpamFlag(user_id=u.id))\n    fresh_settings(db, u)\n    u.settings = {}", "def f(db, u):\n    db.flush()\n    fresh_settings(db, u)\n    u.settings = {}"): assert faults("x.py", src)[1], src
def test_two_staff_at_once_erase_once(client):
    """Both stand at the first step together: one is first, the other second; erased once, by two people."""
    import threading
    from app import privacy_act as PA2
    from app.db import SessionLocal as S
    now = M.now_ms(); person(S, {"deleteAt": now - 9, "deleteRequestedAt": now}); out, gate = [], threading.Barrier(2)
    with S() as db: db.add(M.User(id=STAFF2, email="sl2@example.com", handle="@sl2", name="s", role="owner", hue=1, password_hash="x", verified=True)); db.add(M.PrivacyRequest(id="sl_pr", user_id=U, kind="deletion", status="scheduled", at=now)); db.commit()
    def go(who):
        try:
            with S() as db: a = db.get(M.User, who); gate.wait(10); r = main.admin_privacy_act("sl_pr", "fulfil", None, a, db); out.append(getattr(r, "status_code", 200))
        except Exception as e: out.append(repr(e))
    ts = [threading.Thread(target=go, args=(w,)) for w in (STAFF, STAFF2)]; [t.start() for t in ts]; [t.join(60) for t in ts]
    with S() as db: assert sorted(out) == [200, 202] and db.get(M.User, U).settings["deletedBy"] and db.get(M.KV, (PA2.NS, "sl_pr")) is None
def test_a_push_worker_waits_for_nobody(client):
    """A person is held (an erasure, files) and has a focus mode on: the push is held back at once and not counted; afterwards it counts again."""
    import time
    from app.db import SessionLocal as S
    person(S, {"focus": {"active": "sleep", "until": None, "stats": {"sleep": 1}, "modes": {"sleep": {"mute": {"hush": True, "glow": True}}}}})
    keep, FM.CAT.enabled = FM.CAT.enabled, lambda *a: True
    def gate():
        with S() as db: t0 = time.monotonic(); ok = FM.gate(db, db.get(M.User, U), "chat", {}); db.commit(); assert time.monotonic() - t0 < 2; return ok
    stats = lambda: _q(S, lambda db: db.get(M.User, U).settings["focus"]["stats"]["sleep"])
    try:
        with S() as hold: hold.get(M.User, U, with_for_update=True); assert gate() is False; hold.rollback()
        assert stats() == 1 and gate() is False and stats() == 2
    finally: FM.CAT.enabled = keep
def test_the_form_sent_twice_at_once(client):
    import threading
    from app.db import SessionLocal as S
    person(S, {}); out, gate = [], threading.Barrier(2)
    def go():
        try:
            with S() as db: u = db.get(M.User, U); gate.wait(10); out.append(main.privacy_request("deletion", u, db)["id"])
        except Exception as e: out.append(repr(e))
    ts = [threading.Thread(target=go) for _ in range(2)]; [t.start() for t in ts]; [t.join(30) for t in ts]
    assert len(out) == 2 and out[0] == out[1] and _q(S, lambda db: db.query(M.PrivacyRequest).filter_by(user_id=U, kind="deletion").count()) == 1
def test_whoever_ends_a_suspension_gives_time():
    """Every function that can set a person's suspended to something that isn't True calls after_suspension."""
    bad, seen = [], set()
    for p in sorted(pathlib.Path(main.__file__).parent.rglob("*.py")):
        for f in ast.walk(ast.parse(p.read_text())):
            if not isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)): continue
            w = [n for n in ast.walk(f) if isinstance(n, ast.Assign) and not (isinstance(n.value, ast.Constant) and n.value.value is True) for t in n.targets for e in (t.elts if isinstance(t, ast.Tuple) else [t]) if isinstance(e, ast.Attribute) and e.attr == "suspended" and isinstance(e.value, ast.Name)]
            w += [n for n in ast.walk(f) if isinstance(n, ast.Call) and (getattr(n.func, "attr", "") == "values" and any(k.arg == "suspended" for k in n.keywords) or getattr(n.func, "id", "") == "setattr" and len(n.args) > 1 and getattr(n.args[1], "value", "") == "suspended")]
            if not w or (p.name, f.name) in OTHER_THINGS: continue
            seen.add((p.name, f.name))
            if not any(isinstance(n, ast.Call) and getattr(n.func, "id", "") == "after_suspension" for n in ast.walk(f)): bad.append((p.name, f.name))
    assert bad == [] and seen == {("main.py", "admin_user"), ("routes_trust.py", "decide_appeal"), ("routes_deactivate.py", "reactivate"),
                                  ("suspend_days.py", "_lift"), ("account_life.py", "apply")}, (bad, seen)      # _lift: a timed suspension's end (suspend_days)      # suspensions with an end (5bc8aa57a): _lift calls after_suspension too
OTHER_THINGS = {("routes_channels.py", "admin_suspend"), ("routes_identity.py", "admin_town")}      # channels and Hoods, not people
def test_the_hourly_purge_in_the_same_second(client):
    """The suspension's end is in the middle of its transaction: the purge waits, reads the new date, and erases nobody."""
    import threading
    from app.db import SessionLocal as S
    now = M.now_ms(); person(S, {"deleteAt": now - 9, "deleteRequestedAt": 4, "suspendedAt": 3}); done = threading.Event()
    with S() as db: db.get(M.User, U).suspended = True; db.commit()
    def purge():
        with S() as db: T.purge_due(db)
        done.set()
    keep, T.notify = T.notify, lambda *a: None
    try:
        with S() as db:
            commit, db.commit = db.commit, db.flush; main.admin_user(U, {"suspended": False}, db.get(M.User, STAFF), db, None)
            t = threading.Thread(target=purge); t.start(); assert blocked(t) and not done.is_set(), "it didn't wait"
            db.commit = commit; db.commit()
        t.join(30)
    finally: T.notify = keep
    st = _q(S, lambda db: db.get(M.User, U).settings); assert done.is_set() and "deletedAt" not in st and st["deleteAt"] > now
