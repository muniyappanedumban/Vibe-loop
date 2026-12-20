"""The behaviour sweep behind test_leaving_sweep: one person with a unique id, handle and name in every table the app has, then every GET of the app called as a stranger and as a follower with the ids
filled in. First the person is an ordinary one: a route that shows them then is COVERED (it answers with data). Then they are leaving, erased, suspended: where they still come out is a hole, unless the
route stands in SHOWN with a reason. A route that never shows them proves nothing and is counted as not covered."""
import sys
import time
from contextlib import contextmanager
from sqlalchemy import inspect as insp
from app import models as M
from app.db import Base

WHO, ST, FO, FL, FR = "swpzorkid", "swp_st", "swp_fo", "swp_fl", "swp_fr"      # the person · a stranger · a follower who is a friend and in their group · a follower only · a friend only
VIEWERS = (ST, FL, FR, FO)
MARKS = ("swpzorkid", "swpzorkhandle", "Swp Zorkname")
PEOPLE = ("user_id", "author_id", "owner_id", "creator_id", "from_id", "host_id", "by", "sender", "created_by", "asker_id", "mentor_id", "viewer_id", "member_id", "fan_id", "uploader_id", "subject_id", "added_by", "reporter_id", "buyer_id", "seller_id", "target_id")
OTHER = ("to_id", "friend_id", "mentee_id", "buddy_id", "booked_by", "subscriber_id", "other_id")
STATUS = ("active", "open", "approved", "live", "released", "testing", "visible", "published", "pending", "accepted", "verified")
DAY = 86_400_000

LISTS = ("members", "coauthors", "authors", "people", "helpers", "subscribers", "followers", "votes", "upvotes", "cheers", "likes", "liked_by", "going", "metoo", "viewer_ids", "participants", "done_by", "watchers", "keepers", "guesses")
def parent(name, ids):
    """conv_id, post_id, town_id ... without a foreign key: the row of the table with that name."""
    if not name.endswith("_id"): return None
    b = name[:-3]
    if b == "conv": return "swp_conv"
    for t in ids:
        if ids[t] and (t in (b + "s", b + "es", b) or t.endswith("_" + b + "s")): return ids[t][0]
    return None

def value(c, table, n, now, ids, flip=False):
    if table == "loops" and c.name == "members": return [{"id": WHO, "name": "Swp Zorkname", "hue": 1, "joinedAt": now}]
    if c.name == "spark_ids": return ids.get("sparks") or []
    if c.name in ("speaks", "learning") : return ["hi"] if (c.name == "speaks") != flip else ["en"]
    if c.name == "precision" and table == "orbit_shares": return "approx"
    if flip:      # the follower owns it; the person takes part in it
        people = [x.name for x in c.table.columns if x.name in PEOPLE or x.name in OTHER or any(f.column.table.name == "users" for f in x.foreign_keys)]
        if c.name in people: return FO if c.name == people[0] else WHO
    name, t = c.name, c.type.python_type if not c.type.__class__.__name__.startswith("JSON") else dict
    fk = next(iter(c.foreign_keys), None)
    if name in OTHER: return FO
    if fk is not None and fk.column.table.name == "users" or name in PEOPLE and t is str: return WHO
    if fk is not None: return (ids.get(fk.column.table.name) or [None])[-1]
    if t is str and not c.primary_key and (x := parent(name, ids)): return x
    if c.primary_key and t is str: return f"swr{n}{'f' if flip else ''}_{table}"[: getattr(c.type, "length", 40) or 40]
    if c.primary_key and t is int and c.autoincrement: return None
    if name in ("audience", "visibility"): return "public"
    if t is str and name in ("status", "state"): return STATUS[n % len(STATUS)]
    if t is bool: return name not in ("hidden", "held", "suspended", "deleted", "private", "close", "reminded", "anonymous", "revoked")
    if t in (int, float):
        if any(w in name for w in ("ends", "expires", "end_at", "renews", "until", "reveal", "due", "event_at", "starts_at", "start")): return now + DAY // 2 if "start" not in name else (now + DAY // 4 if n % 2 else now - 60_000)
        if name.endswith("_at") or name == "at": return None if any(w in name for w in ("publish", "delet", "revok", "hidden", "done", "reveal", "left", "ended", "closed", "cancel", "used")) else now
        return 5
    if name in LISTS and t in (dict, list): return {WHO: 0, FO: 0} if c.default is not None and "dict" in str(getattr(c.default, "arg", "")) else [WHO, FO]
    if c.default is not None and t in (dict, list): return None
    if t in (dict, list): return [] if "list" in str(c.type).lower() else {}
    if t is str:
        if name in ("day", "date"):   # the app's India day (activity.today), not UTC: from 00:00 to 05:30 IST the UTC date is yesterday's
            from app.activity import today as india_day; return india_day(now)
        if name == "month":
            from app.activity import today as india_day; return india_day(now)[:7]   # India month, as the day above
        if "handle" in name or name == "owner": return None
        if c.nullable and name not in ("text", "title", "place", "category"): return None
        return f"swpword{n}"[: getattr(c.type, "length", 20) or 20]
    return None

def kv(db, ids, now):
    """What lives in KV and names a person: shared collections, collab requests, open Loops and their requests, live moderators and questions, enquiries, removal requests, profile notes."""
    one = lambda t, k=0: (ids.get(t) or ["x"])[k]
    for ns, key, v in (("col_shared", FO, {"cols": ids.get("collections") or []}), *((("col_members", i, {"members": [WHO, FO]})) for i in ids.get("collections") or ()),
                       ("collab", one("posts"), {"partner": FO, "by": WHO, "status": "pending", "at": now}), *(("loopx", f"join:{i}", {"open": True, "theme": "t", "requests": [{"uid": WHO, "status": "pending", "at": now}]}) for i in ids.get("loops") or ()),
                       *(("live_mod", i, {"removed": [WHO], "guests": [WHO], "mods": [WHO], "words": []}) for i in ids.get("live_events") or ()),
                       ("enq", "swp_enq", {"id": "swp_enq", "to": FO, "from": WHO, "status": "new", "at": now, "text": "t"}), ("ctool", f"rr:{FO}", {"items": [{"id": "r", "from": WHO, "status": "open", "at": now}]})):
        db.merge(M.KV(ns=ns, key=str(key), value=v))
    for o in (WHO, FO):
        db.merge(M.KV(ns="ctool", key=f"series:{o}", value={"items": [{"id": "ser_" + o, "title": "swp", "posts": ids.get("posts") or [], "plan": []}]})); db.merge(M.KV(ns="ctool", key=f"seriesowner:ser_{o}", value={"owner": o}))
        db.merge(M.KV(ns="lifereel", key="lr_" + o, value={"owner": o, "audience": "public", "sections": ["you"], "createdAt": now, "expiresAt": now + DAY, "data": {"period": "year", "you": {"handle": "@swpzorkhandle" if o == WHO else "@swp_follower", "name": "Swp Zorkname" if o == WHO else "x"}}}))

REFUSES = set()
def seed(S) -> dict:
    """{table: [ids]}: the person in every table, once per status word."""
    now, ids = M.now_ms(), {}
    with S() as db:
        for x, h, nm in ((WHO, "@swpzorkhandle", "Swp Zorkname"), (ST, "@swp_stranger", "Stranger"), (FO, "@swp_follower", "Follower"), (FL, "@swp_onlyfollows", "Only follows"), (FR, "@swp_onlyfriend", "Only friend")):
            if not db.get(M.User, x): db.add(M.User(id=x, email=f"{x}@example.com", handle=h, name=nm, role="creator", hue=1, password_hash="x", verified=True, profile={"birthDate": "1990-01-01"}, social={"privacy": {"searchEngines": True}}))
        for c, g in (("swp_conv", True), ("swp_dm", False)):
            if not db.get(M.Conv, c): db.add(M.Conv(id=c, title="swp" if g else "", group=g, members=[WHO, FO], created_by=FO, state={FO: {}, WHO: {}}))
        db.commit()
        models = {m.local_table.name: m.class_ for m in Base.registry.mappers if m.local_table is not None}
        for table in Base.metadata.sorted_tables:
            cls = models.get(table.name)
            if cls is None or table.name in ("users", "kv", "audit", "audits", "audit_log", "push_tokens", "push_sends"): continue
            ids.setdefault(table.name, [])
            jobs = [(f, i) for i in range(len(STATUS) if "status" in table.c else 2) for f in (False, True)]
            def add(flip, n):
                kw = {}
                for p in insp(cls).column_attrs:
                    v = value(p.columns[0], table.name, n, now, ids, flip)
                    if v is not None: kw[p.key] = v
                o = cls(**kw); db.add(o); db.flush(); ids[table.name].append(getattr(o, insp(cls).primary_key[0].name, None))
            if table.name not in REFUSES:      # all of a table's rows behind one savepoint; a table that refuses one gets them one by one
                try:
                    with db.begin_nested():
                        for j in jobs: add(*j)
                    continue
                except Exception: ids[table.name] = []; REFUSES.add(table.name)
            for j in jobs:
                try:
                    with db.begin_nested(): add(*j)
                except Exception: pass
        db.commit()
        kv(db, ids, now)
        db.merge(M.Edge(user_id=ST, kind="follow", target=FO)); db.merge(M.Edge(user_id=FL, kind="follow", target=WHO)); db.merge(M.Edge(user_id=FL, kind="follow", target=FO))
        for a, b in ((FR, WHO), (WHO, FR)):
            if not db.get(M.Friend, (a, b)): db.add(M.Friend(user_id=a, friend_id=b))
        for i in (ids.get("posts") or [])[:3]: db.get(M.Post, i).at = now - 1000
        from sqlalchemy import select as _sel
        from app.addons.routes_addons_b8 import JarItem
        from app.routes_chat import live_filter
        for c in {j.conv_id for j in db.scalars(_sel(JarItem))}:      # the Memory Jar keeps only words of a message still in the chat: point one at a live one
            m = db.scalar(_sel(M.ChatMsg.id).where(M.ChatMsg.conv_id == c, M.ChatMsg.deleted.is_(False), live_filter(now)).limit(1))
            if not m and db.get(M.Conv, c):      # no chat row of the seed made it into this chat (a column the filler can't fill): write one plain message by the person
                m = M.nid('msg'); db.add(M.ChatMsg(id=m, conv_id=c, sender=WHO, kind='text', text='swpword', at=now)); db.flush()
            j = db.scalar(_sel(JarItem).where(JarItem.conv_id == c).limit(1))
            if m and j and not db.scalar(_sel(JarItem.id).where(JarItem.conv_id == c, JarItem.msg_id == m)): j.msg_id = m
        for i in (ids.get("towns") or [])[:1]:
            if not db.get(M.TownMember, (i, FO)): db.add(M.TownMember(town_id=i, user_id=FO, role="owner"))
        for a in (FO,):
            db.merge(M.Edge(user_id=a, kind="follow", target=WHO)); db.merge(M.Edge(user_id=WHO, kind="follow", target=a))
        db.commit()
    return ids

@contextmanager
def opened(S, viewer):
    """The app's own routes without its middlewares, every switch on, signed in as the viewer, on S."""
    from fastapi import Depends, FastAPI
    from fastapi.testclient import TestClient
    from app import db as D, main, realtime, security
    over, keep = main.app.dependency_overrides, dict(main.app.dependency_overrides)
    def get_db():
        with S() as s:
            try: yield s
            finally: s.rollback()
    def me(db=Depends(D.get_db)): return db.get(M.User, viewer["id"])
    over.update({D.get_db: get_db, D.get_read_db: get_db, security.current_user: me, security.current_user_any: me})
    from app import routes_money
    real, yes, put = realtime.feature, lambda *a, **k: True, []
    for m in [m for k, m in list(sys.modules.items()) if k.startswith("app.")]:      # the money switch, in every file that has its own name for it
        for k, v in list(vars(m).items()):
            if v is routes_money.gate: setattr(m, k, yes); put.append((m, k, v))
    for m in [m for k, m in list(sys.modules.items()) if k.startswith("app.")]:
        for k, v in list(vars(m).items()):
            if v is real: setattr(m, k, yes); put.append((m, k, real))
            elif k in ("SessionLocal", "ReadSessionLocal"): setattr(m, k, S); put.append((m, k, v))
    import socket
    def no_net(*a, **k): raise OSError("the sweep talks to nobody outside")
    for n in ("create_connection",): put.append((socket, n, getattr(socket, n))); setattr(socket, n, no_net)
    real_connect = socket.socket.connect; socket.socket.connect = lambda self, addr, *a: real_connect(self, addr, *a) if isinstance(addr, tuple) and addr[0] in ("127.0.0.1", "::1", "localhost") or isinstance(addr, (str, bytes)) else no_net()
    put.append((socket.socket, "connect", real_connect))
    from concurrent.futures import Future, ThreadPoolExecutor
    for m in [m for k, m in list(sys.modules.items()) if k.startswith("app.")]:      # nothing beside the request: a thread of the app on the same connection is no longer the same run twice
        for k, v in list(vars(m).items()):
            if isinstance(v, ThreadPoolExecutor): setattr(m, k, type("Idle", (), {"submit": lambda self, *a, **kw: Future()})()); put.append((m, k, v))
    bare = FastAPI(); bare.router = main.app.router
    from tests.conftest import one_loop
    try:
        with one_loop(TestClient(bare, raise_server_exceptions=False)) as c: yield c
    finally:
        over.clear(); over.update(keep)
        for m, k, v in put: setattr(m, k, v)

def gets(router, out=None):
    out = [] if out is None else out
    for r in router.routes:
        if hasattr(r, "endpoint") and hasattr(r, "methods"):
            if "GET" in r.methods and "/admin" not in r.path: out.append(r)
        elif hasattr(r, "original_router"): gets(r.original_router, out)
        elif hasattr(r, "routes"): gets(r, out)
    return out

FILL = {"q": "swpzork", "query": "swpzork", "handle": "swpzorkhandle", "place": "feed", "surface": "feed", "trigger": "open", "screen": "home", "lat": "5", "lng": "5", "budget": "1000", "month": "2026-11", "convId": "swp_conv", "targetId": "swr0_towns", "h": "swpzork"}

HARVEST = {}

def urls(r, ids):
    """The addresses to try for a route: its own module's rows first, then the person, then posts."""
    import itertools, re
    names = re.findall(r"{(\w+)(?::\w+)?}", r.path); path = re.sub(r":\w+}", "}", r.path)
    need = {f.name: FILL.get(f.name, FILL.get(str(f.alias), "swpzork")) for f in (r.dependant.query_params if hasattr(r, "dependant") else ()) if f.field_info.is_required()}
    if need and not names: return [path + "?" + "&".join(f"{k}={v}" for k, v in {**need, **({"type": t} if t else {})}.items()) for t in ("", "people", "all")]
    if not names: return [path, path + "?q=swpzork&query=swpzork&limit=100", path + f"?user={WHO}&uid={WHO}&userId={WHO}&type=user&target={WHO}"]
    mod = sys.modules.get(r.endpoint.__module__); own = [m.local_table.name for m in Base.registry.mappers if m.local_table is not None and m.class_.__module__ == r.endpoint.__module__]
    used = {v.__tablename__ for v in vars(mod).values() if isinstance(v, type) and hasattr(v, "__tablename__")} if mod else set()
    tables = [*own, *sorted(used - set(own)), "posts", "sparks", "loops", "products", "live_events", "towns", "collections", "statuses", "comments"]
    c = [WHO, FO, "ser_" + WHO, "lr_" + WHO, "swp_conv", "swp_dm", "swpzorkhandle", "@swpzorkhandle", *dict.fromkeys(str(i) for t in tables for i in (ids.get(t) or ()) if i is not None)]
    got = [x for k in stems(r.path.split("{")[0].rstrip("/")) for x in HARVEST.get(k, ())]
    c = list(dict.fromkeys([*c[:4], *got[:40], *c[4:]])); c = c[:120] if len(names) == 1 else c[:14]
    return [path.format(**dict(zip(names, p))) for p in itertools.product(c, repeat=len(names))] if len(names) <= 2 else []

def stems(path: str) -> list:
    """The first words of an address, longest first: where harvest keeps what a list answered, and where urls() looks for it."""
    return ["/".join(path.split("/")[:n]) for n in (4, 3, 2)]

def harvest(client, rs, viewer, part) -> dict:
    """The ids that list routes really answer with, by the first words of their address: what a screen would follow. Only the lists that the routes in part look at (urls) are called."""
    import re
    out = {}; used = {k for r in part if "{" in r.path for k in stems(r.path.split("{")[0].rstrip("/"))}
    rs = [r for r in rs if used & set(stems(r.path))]
    for v in (ST, FO):
        viewer["id"] = v
        for r in rs:
            if "{" in r.path: continue
            a = client.get(r.path)
            if a.status_code == 200:
                found = re.findall(r'"(?:id|uid|userId|code|slug|handle|convId|token)":"([^"]{1,80})"', a.text)
                for k in set(stems(r.path)): out.setdefault(k, []).extend(x for x in found if x not in out.get(k, ()))
    return out

def shown(client, rs, ids, viewer, only=None) -> tuple[dict, dict, dict]:
    """(addresses that show the person, by route and viewer · crashes · routes whose list of addresses was cut)."""
    out, bad, cut = {}, {}, {}
    for r in rs:
        if only is not None and r.path not in only: continue
        todo = [(v, u) for v in VIEWERS for u in urls(r, ids)] if only is None else [(v, u) for v in VIEWERS for u in only[r.path].get("urls", ())]
        for v, url in todo:
            if only is None and len(out.get(r.path, {}).get(v, ())) >= 2: continue
            viewer["id"] = v; a = client.get(url)
            if a.status_code >= 500: bad.setdefault(r.path, set()).add(url)
            marks = MARKS[1:] if only is not None and r.path in IDS_ONLY else MARKS      # there the bare id may stay (whom one follows, old rows), a name or @ID never
            if a.status_code == 200 and any(m in a.text for m in marks): out.setdefault(r.path, {}).setdefault(v, set()).add(url)
        if only is None and r.path in out: out[r.path]["urls"] = set().union(*out[r.path].values())
    return out, bad, cut

SLICES = 72      # 36 slices hit the 300 s case limit on a slow CI runner (PR #589); the slices are spread over four files so CI can put them on different runners
def work(r) -> int: return {0: 4, 1: 121, 2: 197}.get(r.path.count("{"), 1)      # about as many addresses as urls() tries; a slice's time follows it
FILES = 4      # tests/test_leaving_sweep.py and _b, _c, _d: each runs a quarter of the slices
def part(k): return range(k * SLICES // FILES, (k + 1) * SLICES // FILES)
def slice_of(rs, n):
    """Neighbours by path (they follow the same lists, so a slice harvests few of them), cut into equal work."""
    out, done, total = [], 0, sum(map(work, rs))
    for r in sorted(rs, key=lambda r: r.path):
        if done * SLICES // total == n: out.append(r)
        done += work(r)
    return out

def run(S, n: int) -> dict:
    """One fixed slice of the GETs: ordinary, leaving, erased for real."""
    from app import main, routes_trust
    ids, all_, viewer = seed(S), gets(main.app.router), {"id": ST}; rs = slice_of(all_, n)
    def put(**k):
        with S() as db:
            u = db.get(M.User, WHO)
            for a, x in k.items(): setattr(u, a, x)
            db.commit()
    with opened(S, viewer) as c:
        HARVEST.clear(); HARVEST.update(harvest(c, all_, viewer, rs))
        ordinary, _, cut = shown(c, rs, ids, viewer)
        put(settings={"deleteAt": 2**45}); leaving, bad, _ = shown(c, rs, ids, viewer, ordinary)
        with S() as db: routes_trust.purge_user(db, db.get(M.User, WHO), "system"); db.commit()
        erased, bad2, _ = shown(c, rs, ids, viewer, ordinary)
    from tests.sweep_numbers import write
    write("leaving", n, rows={t: len(v) for t, v in ids.items()}, routes=len(rs), ordinary=sorted(ordinary))
    crash = lambda b: {p: u for p, u in b.items()}
    return {"routes": len(rs), "ordinary": sorted(ordinary), "uncovered": sorted({r.path for r in rs} - set(ordinary)), "leaving": {p: sorted(v) for p, v in leaving.items()}, "erased": {p: sorted(v) for p, v in erased.items()},
            "crashed": {**crash(bad), **crash(bad2)}}

PAIR = "one's own record with that one person (swap, mentorship, booking, gift, habit, wake-up, kind note, money, calls, requests one sent)"
FRIEND = "a friend: friends keep each other, as the chat does"
HUSH = "Hush: a group the viewer is in with them"
IDS_ONLY = {"/bootstrap", "/topics/{tag}", "/_site/qr/{token}"}      # the invite page puts the code that was asked for into its button and asks the database nothing; /topics/{tag}: the page says back the tag that was asked for, which the sweep fills with the id
OWN = "a list of ids or names the viewer made"
SHOWN = {**dict.fromkeys(("/addons/b15/wake", "/addons/b3/swaps", "/addons/b4/mentors", "/addons/b4/mentorships/{mid}/notes", "/addons/b5/office", "/addons/b5/office/creator/{ref}", "/addons/b5/thanks", "/addons/b7/habits",
                          "/addons/b8/away/{uid}", "/addons/b8/kindness", "/addons/b8/kindness/{uid}", "/addons/b8/reminders", "/addons/safe-arrival", "/calls", "/follow/requests", "/me/earn/members", "/me/gifts", "/me/hush-export",
                          "/me/removal-requests", "/money/me", "/status/{sid}/viewers", "/orbit/status", "/addons/b9/confession-boxes/{bid}"), PAIR),
         **dict.fromkeys(("/addons/b17/silent", "/addons/b3/wishes", "/friends", "/lifereel/{sid}", "/me/lifereel", "/moods/rings", "/status", "/status/{sid}/mood", "/users/lookup"), FRIEND),
         **dict.fromkeys(("/me/mood-mutes",), OWN),
         **dict.fromkeys(("/me/export",), "the viewer's own data download: whom they follow and wrote with, as their own record (leaving_doors KEPT)"),
         **dict.fromkeys(("/me/export",), "the viewer's own data download: whom they follow and wrote with, as their own record (leaving_doors KEPT)")}
def where(path: str) -> str:
    """The file and function behind a GET path, for a failure message that says whose line to add (tests/leaving_doors.py, SHOWN here)."""
    from app import main
    r = next((r for r in gets(main.app.router) if r.path == path), None)
    return f"{r.endpoint.__module__.replace('.', '/')}.py:{r.endpoint.__name__}" if r else "?"
def allowed(path: str) -> str | None: return SHOWN.get(path) or (HUSH if "/conv/{cid}" in path or "/convs/{cid}" in path or path in ("/conv", "/convs") else None)   # the chat list shows the same group chats /conv/{cid} does
# Every route that showed the ordinary person in the last whole run (SQLite runner on integration 9d9928c2, 1 Dec; 171 routes, the same
# total as the old per-slice LEAST). Named, not counted per slice: slices are cut by path, so new routes move routes between
# slices and a count silently tests something else (vibeloop3). A route that stops showing the person fails by its name.
MUST_SHOW = frozenset({
    '/_site/@{handle}', '/_site/p/{pid}', '/_site/search', '/addons/b10/cards', '/addons/b10/cards/friends', '/addons/b10/cards/shelf/{uid}', '/addons/b10/countdowns',
    '/addons/b10/countdowns/u/{uid}', '/addons/b10/nod', '/addons/b10/polls', '/addons/b10/polls/u/{uid}', '/addons/b10/relays', '/addons/b10/relays/{rid}',
    '/addons/b10/sunrise/u/{uid}', '/addons/b11/bucket', '/addons/b11/bucket/friends', '/addons/b11/bucket/user/{uid}', '/addons/b11/pins', '/addons/b11/shoutouts',
    '/addons/b11/shoutouts/matches', '/addons/b11/swap', '/addons/b11/throwback', '/addons/b11/throwback/{prid}', '/addons/b11/truths', '/addons/b11/truths/{gid}',
    '/addons/b12/deals', '/addons/b12/doodles', '/addons/b12/fits', '/addons/b12/fits/{fid}', '/addons/b12/milestones', '/addons/b12/milestones/{mid}',
    '/addons/b12/notes', '/addons/b12/notes/{nid_}', '/addons/b12/pets', '/addons/b12/pets/{pid}', '/addons/b13/guides', '/addons/b13/guides/{gid}',
    '/addons/b13/lang/matches', '/addons/b13/needs', '/addons/b13/needs/{vid}', '/addons/b13/questions', '/addons/b13/questions/{qid}', '/addons/b14/convs/{cid}/polls',
    '/addons/b14/convs/{cid}/roles', '/addons/b14/convs/{cid}/shop', '/addons/b14/convs/{cid}/streak', '/addons/b15/convs/{cid}/countdowns',
    '/addons/b15/convs/{cid}/gratitude', '/addons/b15/convs/{cid}/place-notes', '/addons/b15/convs/{cid}/rules', '/addons/b15/wake', '/addons/b16/convs/{cid}/packing',
    '/addons/b16/convs/{cid}/recipes', '/addons/b16/convs/{cid}/workouts', '/addons/b17/convs/{cid}/anniversary', '/addons/b17/convs/{cid}/plan-polls',
    '/addons/b17/silent', '/addons/b2/challenges/{cid}', '/addons/b2/duels', '/addons/b2/duels/{did}', '/addons/b2/spotlight', '/addons/b2/vibe-posts',
    '/addons/b3/ask/box/{ref}', '/addons/b3/goals', '/addons/b3/pulse', '/addons/b3/skills', '/addons/b3/skills/{sid}/matches', '/addons/b3/swaps', '/addons/b3/wishes',
    '/addons/b3/wishes/of/{ref}', '/addons/b4/books/feed', '/addons/b4/gems', '/addons/b4/meetups', '/addons/b4/meetups/{mid}', '/addons/b4/mentors',
    '/addons/b4/mentorships/{mid}/notes', '/addons/b4/recipes', '/addons/b4/recipes/{rid}', '/addons/b5/canvas', '/addons/b5/canvas/{cid}', '/addons/b5/missions',
    '/addons/b5/missions/creator/{ref}', '/addons/b5/moodboards', '/addons/b5/moodboards/{bid}', '/addons/b5/office', '/addons/b5/office/creator/{ref}',
    '/addons/b5/polls', '/addons/b5/polls/{pid}', '/addons/b5/thanks', '/addons/b5/thanks/user/{ref}', '/addons/b6/convs/{cid}/birthdays',
    '/addons/b6/convs/{cid}/checkins', '/addons/b6/convs/{cid}/gifts', '/addons/b6/convs/{cid}/plans', '/addons/b6/convs/{cid}/rides', '/addons/b7/convs/{cid}/lends',
    '/addons/b7/convs/{cid}/santa', '/addons/b7/convs/{cid}/trips', '/addons/b7/convs/{cid}/watch', '/addons/b7/habits', '/addons/b8/away/{uid}',
    '/addons/b8/convs/{cid}/jar', '/addons/b8/convs/{cid}/notes', '/addons/b8/kindness', '/addons/b8/kindness/{uid}', '/addons/b8/reminders',
    '/addons/b9/confession-boxes/{bid}', '/addons/b9/convs/{cid}/budgets', '/addons/b9/convs/{cid}/confession-boxes', '/addons/b9/convs/{cid}/pins',
    '/addons/b9/convs/{cid}/shelf', '/addons/b9/convs/{cid}/sprints', '/addons/b9/convs/{cid}/timezones', '/addons/convs/{cid}/pacts', '/addons/convs/{cid}/tabs',
    '/addons/kudos', '/addons/safe-arrival', '/addons/spark', '/bootstrap', '/calls', '/channels', '/channels/{cid}', '/collections', '/conv/{cid}/group', '/feed',
    '/feed/v2', '/follow/requests', '/friends', '/lifereel/{sid}', '/live', '/loops-open', '/loops/{lid}/highlights', '/loops/{lid}/join-requests',
    '/loops/{lid}/personas', '/loops/{loop_id}', '/me/audience-languages', '/me/collab-requests', '/me/earn/members', '/me/enquiries', '/me/gifts', '/me/hush-export',
    '/me/lifereel', '/me/likes', '/me/mood-mutes', '/me/removal-requests', '/me/top-fans', '/meetings', '/meetings/{mid}', '/money/me', '/moods/rings', '/onboarding/suggestions', '/orbit/status',
    '/places/nearby', '/posts/{pid}', '/posts/{pid}/comments', '/posts/{pid}/echoes', '/search', '/series/{sid}', '/sounds', '/sounds/{sid}', '/sparks/{sid}/viewers',
    '/status', '/status/{sid}/viewers', '/stickers/{stid}/responses', '/towns/{tid}/members', '/users/lookup', '/users/{uid}/enquiry-form', '/users/{uid}/face',
    '/users/{uid}/first100', '/users/{uid}/followers', '/users/{uid}/following', '/users/{uid}/pinned', '/users/{uid}/posts',
})
