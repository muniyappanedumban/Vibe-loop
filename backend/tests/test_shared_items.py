"""Planner and notes: what one person puts into another's lists. Nobody is put into anything without a yes, nobody who may not be written to is asked, nothing of somebody blocked or gone is shown or
can be changed, and no write takes another one back."""
import threading
import pytest
from fastapi import HTTPException
from app import models as M, notes as N, notif_rules as NR, planner as P, privacy_rules as PR, shared_items as SI, v2common
from tests.turns import blocked

O, G, X = "si_owner", "si_guest", "si_other"
def world(S, who="everyone", friends=False, block=None, gone=None, **more):
    with S() as db:
        for i in (O, G, X):
            if not db.get(M.User, i): db.add(M.User(id=i, handle="@" + i, name=i, email=i + "@t.test", password_hash="x"))
        db.flush()
        for i in (O, G, X): u = db.get(M.User, i); u.suspended, u.settings, u.profile = False, {}, {"who_can_message": who if i == G else "everyone"}
        for m, k in [(M.Friend, (O, G)), (M.Friend, (G, O))] + [(M.Edge, (a, "block", b)) for a in (O, G) for b in (O, G) if a != b]:
            if x := db.get(m, k): db.delete(x)
        for ns in ("planner", "planner_in", "notes", "notes_in"):
            for i in (O, G, X):
                if x := db.get(M.KV, (ns, i)): db.delete(x)
        for n in db.query(M.Notice).filter(M.Notice.kind == "reminder"): db.delete(n)
        db.flush()
        if friends: db.add_all([M.Friend(user_id=O, friend_id=G), M.Friend(user_id=G, friend_id=O)])
        db.commit()
    cut(S, block, gone)
def cut(S, block=None, gone=None):
    with S() as db:
        if block: db.merge(M.Edge(user_id=block[0], kind="block", target=block[1]))
        if gone: setattr(db.get(M.User, gone[0]), *(("suspended", True) if gone[1] == "suspended" else ("settings", {"deleteAt": T0} if gone[1] == "leaving" else {"deletedAt": 1})))
        db.commit()
class doors:
    def __enter__(self):
        self.keep = [(m, n, getattr(m, n)) for m, n in ((P, "need"), (P, "on"), (N, "need"), (N, "on"), (NR, "need"), (PR, "need"), (SI, "limit"))]
        for m, n, _ in self.keep: setattr(m, n, lambda *a, **k: True)
    def __exit__(self, *a):
        for m, n, f in self.keep: setattr(m, n, f)
def run(S, who, f):
    with doors(), S() as db:
        try: return f(db.get(M.User, who), db)
        except HTTPException as e: db.rollback(); return e.status_code
T0 = 4_000_000_000_000
KINDS = {      # kind -> (make it with these people, what the guest's list shows, what waits, answer, change it as a guest, delete or empty it)
    "event": (lambda S, g, who=O: run(S, who, lambda u, db: P.add_event({"title": "Secret party", "at": T0, "guests": g, "location": "14 Lake Road"}, None, u, db)), lambda S, w=G: run(S, w, lambda u, db: P.events(None, None, u, db)["items"]),
              lambda S, w=G: run(S, w, lambda u, db: P.invites(u, db)["items"]), lambda S, i, y, w=G: run(S, w, lambda u, db: P.answer_invite(O, i, {"accept": y}, u, db)), lambda S, i, w=G: run(S, w, lambda u, db: P.rsvp(O, i, {"answer": "yes"}, u, db)), lambda S, i: run(S, O, lambda u, db: P.del_event(i, u, db))),
    "task": (lambda S, g, who=O: run(S, who, lambda u, db: P.add_task({"title": "Secret task", "shared": g}, None, u, db)), lambda S, w=G: run(S, w, lambda u, db: P.tasks(None, False, u, db)["items"]),
             lambda S, w=G: run(S, w, lambda u, db: P.invites(u, db)["items"]), lambda S, i, y, w=G: run(S, w, lambda u, db: P.answer_invite(O, i, {"accept": y}, u, db)), lambda S, i, w=G: run(S, w, lambda u, db: P.patch_task(O, i, {"note": "n"}, None, u, db)), lambda S, i: run(S, O, lambda u, db: P.patch_task(O, i, {"shared": []}, None, u, db))),
    "note": (lambda S, g, who=O: run(S, who, lambda u, db: N.create({"title": "Secret note", "body": "the body", "shared": g}, None, u, db)), lambda S, w=G: run(S, w, lambda u, db: N.list_notes(None, None, None, u, db)["items"]),
             lambda S, w=G: run(S, w, lambda u, db: N.invites(u, db)["items"]), lambda S, i, y, w=G: run(S, w, lambda u, db: N.answer_invite(O, i, {"accept": y}, u, db)), lambda S, i, w=G: run(S, w, lambda u, db: N.patch(O, i, {"body": "new"}, None, u, db)), lambda S, i: run(S, O, lambda u, db: N.delete(i, u, db))),
}
def each(f):
    def case(S):
        for k, x in KINDS.items(): f(S, k, *x)
    case.__name__ = f.__name__; return case

@each
def nothing_stands_in_a_list_before_a_yes(S, k, make, shown, waits, answer, touch, end):
    world(S); i = make(S, [G])["id"]
    assert shown(S) == [] and [w["id"] for w in waits(S)] == [i] and "body" not in str(waits(S)) and "Lake" not in str(waits(S)), k
    if k != "event": assert touch(S, i) == (404), k      # an event's answer is its yes
    assert answer(S, i, True) == {"ok": True} and [x["id"] for x in shown(S)] == [i] and waits(S) == [], k
    assert isinstance(touch(S, i), dict), k
@each
def a_no_takes_it_out_on_both_sides(S, k, make, shown, waits, answer, touch, end):
    for first in (False, True):
        world(S); i = make(S, [G, X])["id"]
        if first: answer(S, i, True)
        assert answer(S, i, False) == {"ok": True} and shown(S) == [] and waits(S) == [] and answer(S, i, True) == 404, (k, first)
        with S() as db: d = db.get(M.KV, ("notes" if k == "note" else "planner", O)).value; it = [x for v in d.values() if isinstance(v, list) for x in v if x.get("id") == i][0]; assert (it.get("guests") or it.get("shared")) == [X], k
@each
def who_may_not_be_written_to_is_not_asked(S, k, make, shown, waits, answer, touch, end):
    for who, friends, want in (("everyone", False, True), ("friends", False, False), ("friends", True, True), ("nobody", False, False), ("nobody", True, False)):
        world(S, who, friends); assert isinstance(make(S, [G]), dict) is want, (k, who, friends)
        assert len(waits(S)) == (1 if want else 0)
    for kw in ({"block": (O, G)}, {"block": (G, O)}, {"gone": (G, "suspended")}, {"gone": (G, "deleted")}): world(S, friends=True, **kw); assert make(S, [G]) == 400, (k, kw)
    world(S); assert make(S, ["nobody_here"]) == 400 and make(S, [1]) == 400 and make(S, ["x"] * 51) == 400      # and the answer is the same for all of them
@each
def one_who_may_not_stops_the_whole_and_nothing_is_written(S, k, make, shown, waits, answer, touch, end):
    world(S, "nobody"); assert make(S, [X, G]) == 400 and waits(S, X) == [], k
    with S() as db: r = db.get(M.KV, ("notes" if k == "note" else "planner", O)); assert not r or not any(r.value.get(x) for x in ("events", "tasks", "items")), k
@each
def what_was_put_there_before_is_not_shown_once_blocked_or_gone(S, k, make, shown, waits, answer, touch, end):
    for kw in ({"block": (O, G)}, {"block": (G, O)}, {"gone": (O, "suspended")}, {"gone": (O, "deleted")}):
        for yes in (True, False):
            world(S); i = make(S, [G])["id"]
            if yes: answer(S, i, True)
            cut(S, **kw); assert shown(S) == [] and waits(S) == [] and touch(S, i) == 404 and answer(S, i, True) == 404, (k, kw, yes)
            assert answer(S, i, False) == {"ok": True}, (k, kw)      # getting rid of it always works
@each
def entries_from_before_count_as_accepted_and_ask_the_same(S, k, make, shown, waits, answer, touch, end):
    world(S); i = make(S, [G])["id"]; ns = "notes_in" if k == "note" else "planner_in"
    with S() as db: r = db.get(M.KV, (ns, G)); r.value = {"items": [{x: v for x, v in e.items() if x != "ok"} for e in r.value["items"]]}; db.commit()
    assert [x["id"] for x in shown(S)] == [i]; cut(S, block=(G, O)); assert shown(S) == []
@each
def a_guest_does_not_see_the_others(S, k, make, shown, waits, answer, touch, end):
    world(S); i = make(S, [G, X])["id"]; answer(S, i, True); answer(S, i, True, X)
    if k == "event": touch(S, i, X)
    t = touch(S, i); assert X not in str(shown(S)) and X not in str(t) and X not in str(waits(S)), (k, t)
@each
def taking_out_and_deleting(S, k, make, shown, waits, answer, touch, end):
    for yes in (True, False):
        world(S); i = make(S, [G])["id"]
        if yes: answer(S, i, True)
        end(S, i); assert shown(S) == [] and waits(S) == [] and answer(S, i, True) == 404, (k, yes)
@each
def not_more_than_ten_wait_from_one_person(S, k, make, shown, waits, answer, touch, end):
    world(S); got = [make(S, [G]) for _ in range(SI.OPEN_FROM_ONE + 1)]
    assert got[-1] == 409 and all(isinstance(x, dict) for x in got[:-1]) and len(waits(S)) == SI.OPEN_FROM_ONE, k
    assert isinstance(make(S, [G], X), dict), k      # somebody else's is another count
    answer(S, got[0]["id"], False); assert isinstance(make(S, [G]), dict), k
@each
def damaged_inboxes_show_nothing_and_break_nothing(S, k, make, shown, waits, answer, touch, end):
    world(S); ns = "notes_in" if k == "note" else "planner_in"
    for bad in ({}, {"items": None}, {"items": "x"}, {"items": [1, None, {}, {"owner": 1, "id": 2}, {"owner": "gone", "id": "x", "kind": k}]}):
        with S() as db: db.merge(M.KV(ns=ns, key=G, value=bad)); db.commit()
        assert shown(S) == [] and waits(S) == [], (k, bad)
def reminded(S):
    with S() as db: return sorted(n.user_id for n in db.query(M.Notice).filter(M.Notice.kind == "reminder"))
def a_reminder_goes_to_those_who_said_yes(S):
    for prep, want in ((lambda i: None, [O]), (lambda i: KINDS["task"][3](S, i, True), [G, O]), (lambda i: (KINDS["task"][3](S, i, True), cut(S, block=(G, O))), [O]), (lambda i: (KINDS["task"][3](S, i, True), cut(S, gone=(G, "suspended"))), [O]), (lambda i: (KINDS["task"][3](S, i, True), cut(S, gone=(O, "suspended"))), [])):
        world(S); i = run(S, O, lambda u, db: P.add_task({"title": "t", "shared": [G], "remindAt": 1}, None, u, db))["id"]; prep(i)
        with doors(), S() as db: P.remind_due(db)
        assert reminded(S) == want
        with doors(), S() as db: P.remind_due(db)
        assert reminded(S) == want      # once
def an_alert_asks_the_same(S):
    for yes in (True, False):
        world(S); e = run(S, O, lambda u, db: P.add_event({"title": "Meet", "at": P.now_ms() + 60_000, "alertMin": 10, "guests": [G]}, None, u, db))
        if yes: KINDS["event"][3](S, e["id"], True)
        with doors(), S() as db: P.remind_due(db)
        assert reminded(S) == ([G, O] if yes else [O])
def one_that_cannot_be_read_stops_nobody_else(S):
    for m, ns, mk in ((P, "planner", lambda: run(S, O, lambda u, db: P.add_task({"title": "t", "remindAt": 1}, None, u, db))), (N, "notes", lambda: run(S, O, lambda u, db: N.create({"title": "t", "remindAt": 1}, None, u, db)))):
        world(S); mk()
        with S() as db: db.merge(M.KV(ns=ns, key=G, value={"tasks": "x", "items": 7, "events": [{"alertMin": 1}]})); db.commit()
        with doors(), S() as db: m.remind_due(db)
        assert reminded(S) == [O], ns
def the_twenty_ninth_of_february(S):
    import datetime as dt
    world(S); at = int(dt.datetime(2024, 2, 29, 12, tzinfo=dt.timezone.utc).timestamp() * 1000)
    with doors(), S() as db: P._due(db, {"events": [{"id": "e", "title": "t", "at": at, "alertMin": 5, "yearly": True}]}, int(dt.datetime(2027, 1, 1, tzinfo=dt.timezone.utc).timestamp() * 1000))
def a_note_made_private_is_no_ones(S):
    world(S); i = KINDS["note"][0](S, [G])["id"]; KINDS["note"][3](S, i, True)
    with S() as db: r = db.get(M.KV, ("notes", O)); r.value = {**r.value, "items": [{**n, "private": True} for n in r.value["items"]]}; db.commit()
    assert KINDS["note"][1](S) == [] and KINDS["note"][4](S, i) == 404
def the_next_of_a_recurring_task_is_theirs_who_accepted(S):
    world(S); t = run(S, O, lambda u, db: P.add_task({"title": "t", "due": 1, "repeat": "daily", "shared": [G, X]}, None, u, db)); KINDS["task"][3](S, t["id"], True)
    assert run(S, G, lambda u, db: P.patch_task(O, t["id"], {"done": True}, None, u, db))["done"]
    assert len(KINDS["task"][1](S)) == 1 and not KINDS["task"][1](S)[0]["done"] and KINDS["task"][1](S, X) == [] and len(KINDS["task"][2](S, X)) == 1
def what_was_read_before_puts_nothing_back(S):
    """The request has the document in its session; somebody else's change is committed; then it goes on. Rows are kept."""
    for ns, go in (("planner", lambda u, db: P.add_task({"title": "mine"}, None, u, db)), ("planner", lambda u, db: P.add_event({"title": "mine", "at": 1}, None, u, db)), ("planner", lambda u, db: P.log_timer({"kind": "focus", "minutes": 5}, u, db)), ("planner", lambda u, db: P.set_goal({"dailyMin": 5}, u, db)),
                   ("planner", lambda u, db: P.add_template({"name": "t", "items": ["a"]}, u, db)), ("notes", lambda u, db: N.create({"title": "mine"}, None, u, db)), ("notes", lambda u, db: N.add_folder({"name": "f"}, u, db)), ("planner", lambda u, db: P.remind_due(db)), ("notes", lambda u, db: N.remind_due(db))):
        world(S); k = "tasks" if ns == "planner" else "items"; first = {"id": "old", "title": "old", "at": 1, "remindAt": 1, "tags": [], "shared": []}
        with S() as db: db.merge(M.KV(ns=ns, key=O, value={k: [first]})); db.commit()
        with doors(), S() as db:
            u, had = db.get(M.User, O), db.get(M.KV, (ns, O)); assert len(had.value[k]) == 1; db.commit()
            with S() as o: r = o.get(M.KV, (ns, O)); r.value = {k: [first, {**first, "id": "meanwhile", "remindAt": None}]}; o.commit()
            go(u, db)
        with S() as db: assert {"old", "meanwhile"} <= {x["id"] for x in db.get(M.KV, (ns, O)).value[k]}, ns
def an_erased_person_writes_nothing(S):
    for k, x in KINDS.items(): world(S, gone=(O, "deleted")); assert x[0](S, []) == 401 or x[0](S, [G]) in (400, 401), k
@each
def switched_off_shows_nothing_and_still_takes_a_no(S, k, make, shown, waits, answer, touch, end):
    world(S); i = make(S, [G])["id"]; keep = doors.__enter__
    def off(self):
        keep(self); m = N if k == "note" else P; m.on = lambda *a, **kw: False
        def need(db, *ks): raise HTTPException(403, "off")
        m.need = need
    doors.__enter__ = off
    try: assert waits(S) in ([], 403) and answer(S, i, True) == 403 and answer(S, i, False) == {"ok": True}, k
    finally: doors.__enter__ = keep
@each
def taking_out_makes_no_row_of_anybody(S, k, make, shown, waits, answer, touch, end):
    """A guest was erased in between: their inbox is gone and stays gone."""
    ns = "notes_in" if k == "note" else "planner_in"; there = lambda: ask(S, lambda db: db.get(M.KV, (ns, G)) is not None)
    world(S); i = make(S, [G])["id"]
    with S() as db: db.delete(db.get(M.KV, (ns, G))); db.commit()
    end(S, i); assert not there(), k
    world(S); answer(S, "nothing", False); answer(S, "nothing", True); assert not there(), k
def the_next_one_makes_no_row_either(S):
    world(S); t = run(S, O, lambda u, db: P.add_task({"title": "t", "due": 1, "repeat": "daily", "shared": [G]}, None, u, db))
    with S() as db: db.delete(db.get(M.KV, ("planner_in", G))); db.commit()
    assert run(S, O, lambda u, db: P.patch_task(O, t["id"], {"done": True}, None, u, db))["done"] and ask(S, lambda db: db.get(M.KV, ("planner_in", G))) is None
    assert [x["shared"] for x in run(S, O, lambda u, db: P.tasks(None, False, u, db))["items"] if not x["done"]] == [[]]
def ask(S, f):
    with S() as db: return f(db)
@each
def an_answer_to_nothing_makes_no_row(S, k, make, shown, waits, answer, touch, end):
    for y in (True, False):
        world(S); assert answer(S, "made_up", y) == 404 and touch(S, "made_up") == 404, k
        with S() as db: assert not [1 for ns in ("planner", "planner_in", "notes", "notes_in") for i in (O, G) if db.get(M.KV, (ns, i))], (k, y)
OWNERS = [f"si_o{n}" for n in range(10)]
def crowd(S, k):
    """Ten accounts with ten invitations each, all real: the inbox is at the cap."""
    ns, doc, key = ("notes_in", "notes", "items") if k == "note" else ("planner_in", "planner", k + "s"); f = "guests" if k == "event" else "shared"
    with S() as db:
        for o in OWNERS:
            if not db.get(M.User, o): db.add(M.User(id=o, handle="@" + o, name=o, email=o + "@t.test", password_hash="x"))
        db.flush()
        for o in OWNERS:
            db.get(M.User, o).suspended = False
            if e := db.get(M.Edge, (G, "block", o)): db.delete(e)
            db.merge(M.KV(ns=doc, key=o, value={key: [{"id": f"{o}_{n}", "title": "t", "at": 1, f: [G], "tags": [], "rsvp": {}} for n in range(10)]}))
        db.merge(M.KV(ns=ns, key=G, value={"items": [{"kind": k, "owner": o, "id": f"{o}_{n}", "ok": False} for o in OWNERS for n in range(10)]})); db.commit()
    return ns, doc
def raw(S, ns): return ask(S, lambda db: db.get(M.KV, (ns, G)).value["items"])
@each
def the_full_inbox_of_strangers(S, k, make, shown, waits, answer, touch, end):
    world(S); ns, doc = crowd(S, k); assert len(waits(S)) == SI.WAIT_MAX == 100 and make(S, [G]) == 400 and len(raw(S, ns)) == 100, k      # the answer says nothing of somebody else's inbox
    with S() as db:
        for o in OWNERS: db.add(M.Edge(user_id=G, kind="block", target=o))
        db.commit()
    assert waits(S) == [] and isinstance(make(S, [G]), dict) and len(waits(S)) == 1, k      # blocked: they take no place any more
    assert len(raw(S, ns)) == 101, k      # and nothing of them is thrown away
    with S() as db: db.delete(db.get(M.Edge, (G, "block", OWNERS[0]))); db.commit()
    assert len(waits(S)) == 11, k      # unblocked: the old ones are there again
    with S() as db:
        for o in OWNERS: db.get(M.User, o).suspended = True
        db.commit()
    assert isinstance(make(S, [G]), dict), k
@each
def a_friend_is_not_refused_by_it_but_by_ten_of_their_own(S, k, make, shown, waits, answer, touch, end):
    world(S, friends=True); ns, _ = crowd(S, k); got = [make(S, [G]) for _ in range(SI.OPEN_FROM_ONE + 1)]
    assert all(isinstance(x, dict) for x in got[:-1]) and got[-1] == 409 and len(waits(S)) == 110, k
@each
def what_is_gone_takes_no_place_and_goes(S, k, make, shown, waits, answer, touch, end):
    world(S); ns, doc = crowd(S, k)
    with S() as db: db.delete(db.get(M.KV, (doc, OWNERS[0]))); r = db.get(M.KV, (doc, OWNERS[1])); r.value = {a: [{**e, "guests": [], "shared": []} for e in b] for a, b in r.value.items()}; db.commit()
    assert isinstance(make(S, [G]), dict) and len(raw(S, ns)) == 81 and len(waits(S)) == 81, k
    world(S); ns, doc = crowd(S, k)      # a document that can't be read hides, it makes nothing gone
    with S() as db: db.get(M.KV, (doc, OWNERS[0])).value = {"tasks": "x", "events": "x", "items": "x"}; db.commit()
    with S() as db: assert {SI.state(db, ns, G, x) for x in raw(S, ns) if x["owner"] == OWNERS[0]} == {"hidden"}
@each
def below_the_cap_no_other_document_is_read(S, k, make, shown, waits, answer, touch, end):
    world(S); keep, SI.state = SI.state, lambda *a: 1 / 0
    try: assert all(isinstance(make(S, [G]), dict) for _ in range(5)), k
    finally: SI.state = keep
@each
def two_thousand_accepted(S, k, make, shown, waits, answer, touch, end):
    """Refused to the person themselves; a no always works; the owner notices nothing."""
    ns = "notes_in" if k == "note" else "planner_in"; world(S); keep, SI.ACCEPT_MAX = SI.ACCEPT_MAX, 3
    try:
        assert keep == 2000; ids = [make(S, [G])["id"] for _ in range(5)]
        assert [answer(S, i, True) for i in ids] == [{"ok": True}] * 3 + [409, 409] and len(waits(S)) == 2, k
        assert answer(S, ids[0], True) == {"ok": True}, k      # it is there already
        if k == "event": assert touch(S, ids[3]) == 409      # "yes" is an acceptance too
        assert answer(S, ids[3], False) == {"ok": True} and answer(S, ids[4], True) == 409 and answer(S, ids[0], False) == {"ok": True} and answer(S, ids[4], True) == {"ok": True}, k
        assert isinstance(make(S, [G]), dict), k      # inviting is as before
    finally: SI.ACCEPT_MAX = keep
def the_next_one_is_never_lost_to_the_cap(S):
    world(S); keep, SI.ACCEPT_MAX = SI.ACCEPT_MAX, 1
    try:
        t = run(S, O, lambda u, db: P.add_task({"title": "t", "due": 1, "repeat": "daily", "shared": [G]}, None, u, db)); assert KINDS["task"][3](S, t["id"], True) == {"ok": True}
        assert run(S, G, lambda u, db: P.patch_task(O, t["id"], {"done": True}, None, u, db))["done"]
        l = KINDS["task"][1](S); assert len(l) == 1 and not l[0]["done"] and l[0]["id"] != t["id"]
    finally: SI.ACCEPT_MAX = keep
def everybody_is_held_whose_inbox_is_touched(S):
    """Those taken out too, before the document; and the inboxes in one pass by id."""
    for k, x in KINDS.items():
        world(S); i = x[0](S, [G, X])["id"]; order = []; kp, kh = SI.people, SI.Held.__init__
        SI.people = lambda db, *ids: (order.append(("people", set(ids))), kp(db, *ids))[1]
        def init(self, db, ns, uid, new=True): order.append((ns, uid)); kh(self, db, ns, uid, new)
        SI.Held.__init__ = init
        try: x[5](S, i)
        finally: SI.people, SI.Held.__init__ = kp, kh
        assert order[0] == ("people", {O, G, X}) and order[1][1] == O and [u for ns, u in order[2:]] == sorted([G, X]) * (len(order[2:]) // 2) and len(order) >= 4, (k, order)
def shared_and_done_takes_the_inboxes_once_by_id_first(S):
    world(S); t = run(S, O, lambda u, db: P.add_task({"title": "t", "due": 1, "repeat": "daily", "shared": [X]}, None, u, db)); KINDS["task"][3](S, t["id"], True, X); order = []; kh = SI.Held.__init__
    def init(self, db, ns, uid, new=True):
        if ns == "planner_in": order.append(uid)
        kh(self, db, ns, uid, new)
    SI.Held.__init__ = init
    try: assert run(S, O, lambda u, db: P.patch_task(O, t["id"], {"shared": [G], "done": True}, None, u, db))["done"]
    finally: SI.Held.__init__ = kh
    assert order[:2] == sorted([G, X])      # both, before either is written; after that only rows that are held already
def somebody_put_in_meanwhile_is_held_too(S):
    """Between the look and the lock the document changes: it begins again with the new one."""
    world(S); i = KINDS["event"][0](S, [G])["id"]; kp = SI.people; seen = []
    def people(db, *ids):
        if not seen:
            with S() as o: r = o.get(M.KV, ("planner", O)); r.value = {**r.value, "events": [{**e, "guests": [G, X]} for e in r.value["events"]]}; o.commit()
        seen.append(set(ids)); kp(db, *ids)
    SI.people = people
    try: assert KINDS["event"][5](S, i) == {"ok": True}
    finally: SI.people = kp
    assert seen == [{O, G}, {O, G, X}]
def shared_and_done_loses_no_invitation(S):
    """The same inbox twice in one request: what the first wrote isn't thrown away by the second reading it again (sessions here flush by themselves as little as the app's)."""
    assert S.kw["autoflush"] is False
    for kept in ([], [X]):
        world(S); t = run(S, O, lambda u, db: P.add_task({"title": "t", "due": 1, "repeat": "daily", "shared": kept}, None, u, db))
        if kept: KINDS["task"][3](S, t["id"], True, X)
        assert run(S, O, lambda u, db: P.patch_task(O, t["id"], {"shared": [*kept, G], "done": True}, None, u, db))["shared"] == [*kept, G]
        w = KINDS["task"][2](S); assert [x["id"] for x in w] == [t["id"]] and len(raw(S, "planner_in")) == 1, kept
        if kept: l = KINDS["task"][1](S, X); assert len(l) == 1 and not l[0]["done"]
def nothing_set_before_is_thrown_away(S):
    world(S)
    with S() as db:
        a = SI.Held(db, "planner_in", G); a.d["items"] = [1]; a.save(); b = SI.Held(db, "planner_in", G); assert b.d == {"items": [1]} and a.row is b.row
        b.d["items"] = [1, 2]; b.save(); SI.state(db, "planner_in", G, {"owner": G, "id": "x", "kind": "task"}); assert db.get(M.KV, ("planner_in", G)).value == {"items": [1, 2]}; db.rollback()
def damaged_names_in_an_item_stop_nothing(S):
    for bad in ([G, 5], [None], [["x"]], [{"a": 1}, G]):
        for k, key, f in (("event", "events", "guests"), ("note", "items", "shared")):
            world(S); i = KINDS[k][0](S, [G])["id"]; doc = "notes" if k == "note" else "planner"
            with S() as db: r = db.get(M.KV, (doc, O)); r.value = {**r.value, key: [{**e, f: bad} for e in r.value[key]]}; db.commit()
            assert KINDS[k][5](S, i) == {"ok": True}, (k, bad)
def deleted_people_do_not_stop_a_list(S):
    world(S)
    with S() as db: db.get(M.User, O).settings = {"notifRules": {"priority": ["gone1", G], "mentionOnly": ["goneconv"]}, "privacyRules": {"hideOnlineFrom": ["gone2"], "typingOffChats": ["goneconv"]}}; db.commit()
    assert run(S, O, lambda u, db: NR.put_rules({"priority": ["gone1", G, X], "mentionOnly": ["goneconv"]}, u, db))["priority"] == [G, X]
    assert run(S, O, lambda u, db: NR.put_rules({"priority": ["new_unknown"]}, u, db)) == 400
    r = run(S, O, lambda u, db: PR.put_exceptions({"hideOnlineFrom": ["gone2", G], "typingOffChats": ["goneconv"]}, u, db)); assert r["hideOnlineFrom"] == [G] and r["typingOffChats"] == []
    assert run(S, O, lambda u, db: PR.put_exceptions({"hideOnlineFrom": ["unknown"]}, u, db)) == 400
def one_in_or_out_on_what_stands_there_now(S):
    world(S); r = lambda i, on: run(S, O, lambda u, db: NR.put_item({"key": "priority", "id": i, "on": on}, u, db)); e = lambda i, on: run(S, O, lambda u, db: PR.put_item({"key": "hideOnlineFrom", "id": i, "on": on}, u, db))
    r(G, True); assert r(X, True)["priority"] == [G, X] and r(X, True)["priority"] == [G, X] and r(G, False)["priority"] == [X]
    e(G, True); assert e(X, True)["hideOnlineFrom"] == [G, X] and e(G, False)["hideOnlineFrom"] == [X]
    for f, b in ((NR.put_item, {}), (NR.put_item, {"key": "digest", "id": "x", "on": True}), (NR.put_item, {"key": "priority", "id": 1, "on": True}), (PR.put_item, {"key": "hideOnlineFrom", "id": "*", "on": True}), (PR.put_item, {"key": "hideOnlineFrom", "id": "x", "on": "yes"})): assert run(S, O, lambda u, db: f(b, u, db)) == 400, b
def a_list_that_cannot_be_read_is_never_opened_by_a_write(S):
    world(S); set_ = lambda: run(S, O, lambda u, db: (setattr(u, "settings", {"privacyRules": {"hideOnlineFrom": "broken", "hideLastSeenFrom": []}}), db.commit()))
    from app.user_json import HideAll
    still = lambda: run(S, O, lambda u, db: isinstance(PR.rules(u)["hideOnlineFrom"], HideAll))
    set_(); assert run(S, O, lambda u, db: PR.get_exceptions(u))["hideOnlineFrom"] == ["*"]
    for go in (lambda u, db: PR.put_exceptions({"hideOnlineFrom": ["*", G]}, u, db), lambda u, db: PR.put_item({"key": "hideOnlineFrom", "id": G, "on": False}, u, db), lambda u, db: PR.put_item({"key": "hideOnlineFrom", "id": G, "on": True}, u, db), lambda u, db: PR.put_item({"key": "hideLastSeenFrom", "id": G, "on": True}, u, db)):
        set_(); run(S, O, go); assert still()
    set_(); run(S, O, lambda u, db: PR.put_exceptions({"hideOnlineFrom": []}, u, db)); assert not still()      # the person emptied it on purpose

@each
def somebody_leaving_is_hidden_and_not_asked(S, k, make, shown, waits, answer, touch, end):
    """They cancel: it is there again."""
    world(S); make(S, [G]); cut(S, gone=(O, "leaving")); assert waits(S) == []
    with S() as db: db.get(M.User, O).settings = {}; db.commit()
    assert len(waits(S)) == 1
    world(S, gone=(G, "leaving")); assert make(S, [G]) == 400

CASES = [somebody_leaving_is_hidden_and_not_asked, nothing_stands_in_a_list_before_a_yes, a_no_takes_it_out_on_both_sides, who_may_not_be_written_to_is_not_asked, one_who_may_not_stops_the_whole_and_nothing_is_written, what_was_put_there_before_is_not_shown_once_blocked_or_gone,
         entries_from_before_count_as_accepted_and_ask_the_same, a_guest_does_not_see_the_others, taking_out_and_deleting, not_more_than_ten_wait_from_one_person, damaged_inboxes_show_nothing_and_break_nothing, a_reminder_goes_to_those_who_said_yes,
         an_alert_asks_the_same, one_that_cannot_be_read_stops_nobody_else, the_twenty_ninth_of_february, a_note_made_private_is_no_ones, the_next_of_a_recurring_task_is_theirs_who_accepted, what_was_read_before_puts_nothing_back, an_erased_person_writes_nothing, an_answer_to_nothing_makes_no_row, the_full_inbox_of_strangers, a_friend_is_not_refused_by_it_but_by_ten_of_their_own, what_is_gone_takes_no_place_and_goes, below_the_cap_no_other_document_is_read, two_thousand_accepted, the_next_one_is_never_lost_to_the_cap, damaged_names_in_an_item_stop_nothing, shared_and_done_loses_no_invitation, nothing_set_before_is_thrown_away,
         everybody_is_held_whose_inbox_is_touched, shared_and_done_takes_the_inboxes_once_by_id_first,
         somebody_put_in_meanwhile_is_held_too, taking_out_makes_no_row_of_anybody, the_next_one_makes_no_row_either, switched_off_shows_nothing_and_still_takes_a_no,
         deleted_people_do_not_stop_a_list, one_in_or_out_on_what_stands_there_now, a_list_that_cannot_be_read_is_never_opened_by_a_write]
@pytest.mark.parametrize("case", CASES, ids=lambda f: f.__name__)
def test_rule(client, case):
    from app.db import SessionLocal
    case(SessionLocal)

def test_ten_at_once_are_all_there(client):
    """Ten connections add to the same document and to the same inbox: nothing is lost, nobody waits for each other in a circle."""
    from app.db import SessionLocal as S
    world(S); out = []
    with doors():
        def one(n):
            with S() as db:
                try: out.append(P.add_task({"title": f"t{n}", "shared": [G if n % 2 else X]}, None, db.get(M.User, O), db)["id"])
                except Exception as e: db.rollback(); out.append(repr(e))
        ts = [threading.Thread(target=one, args=(n,)) for n in range(10)]; [t.start() for t in ts]; [t.join(30) for t in ts]
    with S() as db: assert sorted(t["id"] for t in db.get(M.KV, ("planner", O)).value["tasks"]) == sorted(out); assert all(len(db.get(M.KV, ("planner_in", w)).value["items"]) == 5 for w in (G, X))

@pytest.mark.parametrize("k", list(KINDS))
def test_an_erasure_of_a_guest_beside_it(client, k):
    """Two connections, both orders: the guest is held FOR UPDATE while the owner takes the item away, and the other way round. Nobody stands in a circle, and nothing of the guest comes back."""
    from app.db import SessionLocal as S
    ns = "notes_in" if k == "note" else "planner_in"
    for erasure_first in (True, False):
        world(S); i = KINDS[k][0](S, [G])["id"]; out = []
        with S() as o:
            if erasure_first: o.get(M.User, G, with_for_update=True)
            t = threading.Thread(target=lambda: out.append(KINDS[k][5](S, i))); t.start()
            if erasure_first: assert blocked(t) and not out
            else: t.join(20); o.get(M.User, G, with_for_update=True)
            if r := o.get(M.KV, (ns, G), with_for_update=True): o.delete(r)
            o.get(M.KV, ("notes" if k == "note" else "planner", O), with_for_update=True); o.commit()
        t.join(20); assert out and isinstance(out[0], dict), out
        with S() as db: assert db.get(M.KV, (ns, G)) is None

def test_crossing_guests(client):
    """Two owners whose tasks have the same two guests, shared and done at once, many times: no circle."""
    from app.db import SessionLocal as S
    world(S); bad = []
    with doors():
        ids = {}
        for who in (O, X):
            with S() as db: ids[who] = P.add_task({"title": "t", "due": 1, "shared": [G]}, None, db.get(M.User, who), db)["id"]
        def go(who, sides):
            for n in range(10):
                with S() as db:
                    try: P.patch_task(who, ids[who], {"shared": sides[n % 2], "done": True}, None, db.get(M.User, who), db)
                    except HTTPException as e: db.rollback()
                    except Exception as e: db.rollback(); bad.append(repr(e))
        ts = [threading.Thread(target=go, args=(O, ([G], [G, X]))), threading.Thread(target=go, args=(X, ([G, O], [G])))]; [t.start() for t in ts]; [t.join(60) for t in ts]
    assert bad == [] and not any(t.is_alive() for t in ts)

def test_reminders_read_documents_in_batches(client):
    """Who has nothing due isn't given, a document that can't be read is, and the last batch isn't lost."""
    from app.db import SessionLocal
    with SessionLocal() as db:
        for i in range(7): db.add(M.KV(ns="notes", key=f"rb_{i}", value={"items": [{"remindAt": 1}] if i in (0, 6) else []}))
        db.add(M.KV(ns="notes", key="rb_9", value=[5])); db.commit()
        got = [u for u in SI.with_due(db, "notes", lambda v: N._due(v, 5), batch=2) if u.startswith("rb_")]
        assert got == ["rb_0", "rb_6", "rb_9"]
