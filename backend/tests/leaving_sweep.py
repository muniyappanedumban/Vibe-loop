"""The behaviour sweep behind test_leaving_sweep: one person with a unique id, handle and name in every table the app has, then every GET of the app called as a stranger and as a follower with the ids
filled in. First the person is an ordinary one: a route that shows them then is COVERED (it answers with data). Then they are leaving, erased, suspended: where they still come out is a hole, unless the
route stands in SHOWN with a reason. A route that never shows them proves nothing and is counted as not covered."""
import sys
import time
from contextlib import contextmanager
from sqlalchemy import inspect as insp
from app import models as M
from app.db import Base

WHO, ST, FO = "swpzorkid", "swp_st", "swp_fo"      # the person · a stranger · a follower
MARKS = ("swpzorkid", "swpzorkhandle", "Swp Zorkname")
PEOPLE = ("user_id", "author_id", "owner_id", "creator_id", "from_id", "host_id", "by", "sender", "created_by", "asker_id", "mentor_id", "viewer_id", "member_id", "fan_id", "uploader_id", "subject_id", "added_by", "reporter_id", "buyer_id", "seller_id", "target_id")
OTHER = ("to_id", "friend_id", "mentee_id", "buddy_id", "booked_by", "subscriber_id", "other_id")
STATUS = ("active", "open", "approved", "live", "released", "testing", "visible", "published", "pending", "accepted", "verified")
DAY = 86_400_000

def value(c, table, n, now, ids):
    name, t = c.name, c.type.python_type if not c.type.__class__.__name__.startswith("JSON") else dict
    fk = next(iter(c.foreign_keys), None)
    if name in OTHER: return FO
    if fk is not None and fk.column.table.name == "users" or name in PEOPLE and t is str: return WHO
    if fk is not None: return (ids.get(fk.column.table.name) or [None])[-1]
    if c.primary_key and t is str: return f"swr{n}_{table}"[: getattr(c.type, "length", 40) or 40]
    if c.primary_key and t is int and c.autoincrement: return None
    if name in ("audience", "visibility"): return "public"
    if name == "status" or name == "state": return STATUS[n % len(STATUS)]
    if t is bool: return name not in ("hidden", "held", "suspended", "deleted", "private", "close", "reminded", "anonymous", "revoked")
    if t in (int, float):
        if any(w in name for w in ("ends", "expires", "end_at", "renews", "until", "reveal", "due", "event_at", "starts_at", "start")): return now + DAY // 2 if "start" not in name else (now + DAY // 4 if n % 2 else now - 60_000)
        if name.endswith("_at") or name == "at": return None if any(w in name for w in ("publish", "delet", "revok", "hidden", "done", "reveal", "left", "ended", "closed", "cancel", "used")) else now
        return 5
    if c.default is not None and t in (dict, list): return None
    if t in (dict, list): return [] if "list" in str(c.type).lower() else {}
    if t is str:
        if name in ("day", "date"): return time.strftime("%Y-%m-%d", time.gmtime(now / 1000))
        if name == "month": return time.strftime("%Y-%m", time.gmtime(now / 1000))
        if "handle" in name or name == "owner": return None
        if c.nullable and name not in ("text", "title", "place", "category"): return None
        return f"swpword{n}"[: getattr(c.type, "length", 20) or 20]
    return None

def seed(S) -> dict:
    """{table: [ids]}: the person in every table, once per status word."""
    now, ids = M.now_ms(), {}
    with S() as db:
        for x, h, nm in ((WHO, "@swpzorkhandle", "Swp Zorkname"), (ST, "@swp_stranger", "Stranger"), (FO, "@swp_follower", "Follower")):
            if not db.get(M.User, x): db.add(M.User(id=x, email=f"{x}@example.com", handle=h, name=nm, role="creator", hue=1, password_hash="x", verified=True, profile={"birthDate": "1990-01-01"}, social={"privacy": {"searchEngines": True}}))
        db.commit()
        models = {m.local_table.name: m.class_ for m in Base.registry.mappers if m.local_table is not None}
        for table in Base.metadata.sorted_tables:
            cls = models.get(table.name)
            if cls is None or table.name in ("users", "kv", "audit", "audits", "audit_log"): continue
            ids.setdefault(table.name, [])
            for n in range(len(STATUS) if "status" in table.c else 2):
                kw = {}
                for p in insp(cls).column_attrs:
                    v = value(p.columns[0], table.name, n, now, ids)
                    if v is not None: kw[p.key] = v
                try:
                    with db.begin_nested(): o = cls(**kw); db.add(o); db.flush()
                    ids[table.name].append(getattr(o, insp(cls).primary_key[0].name, None))
                except Exception: pass
        db.commit()
        if not db.get(M.Conv, "swp_conv"): db.add(M.Conv(id="swp_conv", title="swp group", group=True, members=[WHO, FO], created_by=FO, state={FO: {}, WHO: {}}))
        db.merge(M.Edge(user_id=ST, kind="follow", target=FO))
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
    bare = FastAPI(); bare.router = main.app.router
    try: yield TestClient(bare, raise_server_exceptions=False)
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
    c = [WHO, "swp_conv", "swpzorkhandle", "@swpzorkhandle", *dict.fromkeys(str(i) for t in tables for i in (ids.get(t) or ()) if i is not None)]
    c = c[:60] if len(names) == 1 else c[:8]
    return [path.format(**dict(zip(names, p))) for p in itertools.product(c, repeat=len(names))] if len(names) <= 2 else []

def shown(client, rs, ids, viewer, only=None, slow=20.0) -> dict:
    out, who = {}, {}
    for r in rs:
        if only is not None and r.path not in only: continue
        t = time.time()
        for v in (ST, FO):
            viewer["id"] = v
            for url in (only[r.path] if only is not None else urls(r, ids)):
                if time.time() - t > slow: break
                try: a = client.get(url)
                except Exception: continue
                if a.status_code == 200 and any(m in a.text for m in MARKS): out.setdefault(r.path, set()).add(url); who.setdefault(v, set()).add(r.path)
                if only is None and len(out.get(r.path, ())) >= 4: break
    shown.by = who
    return out

PAIR = "one's own correspondence with that one person (swap, mentorship, booking, gift, habit, wake-up, kind note): the receiver's own record"
FRIEND = "the follower is seeded as a friend too: friends keep each other, as the chat does"
SHOWN = {"/addons/b15/wake": PAIR, "/addons/b3/swaps": PAIR, "/addons/b4/mentors": PAIR, "/addons/b4/mentorships/{mid}/notes": PAIR, "/addons/b5/office": PAIR, "/addons/b7/habits": PAIR, "/addons/b8/kindness": PAIR,
         "/addons/b8/kindness/{uid}": PAIR, "/me/gifts": PAIR, "/bootstrap": "the list of ids one follows: one's own", "/friends": FRIEND, "/moods/rings": FRIEND, "/status": FRIEND}
HUSH = "a Hush group the follower is in with them: the name stays there"
SHOWN |= dict.fromkeys(("/addons/b14/convs/{cid}/roles", "/addons/b15/convs/{cid}/gratitude", "/addons/b15/convs/{cid}/rules", "/addons/b16/convs/{cid}/weather", "/addons/b6/convs/{cid}/checkins", "/addons/b7/convs/{cid}/lends", "/conv/{cid}/group", "/me/hush-export"), HUSH)
COVERED = 95      # so many routes showed the ordinary person when this was written (102 on SQLite): fewer means that the sweep proves less

def run(S) -> dict:
    from app import main, routes_trust
    ids, rs, viewer, res = seed(S), gets(main.app.router), {"id": ST}, {}
    def put(**k):
        with S() as db:
            u = db.get(M.User, WHO)
            for a, x in k.items(): setattr(u, a, x)
            db.commit()
    with opened(S, viewer) as c:
        res["ordinary"] = shown(c, rs, ids, viewer)
        put(settings={"deleteAt": 2**45}); res["leaving"] = shown(c, rs, ids, viewer, res["ordinary"]); res["stranger"] = sorted(shown.by.get(ST, ()))
        put(settings={}, suspended=True); res["suspended"] = shown(c, rs, ids, viewer, res["ordinary"])
        put(suspended=False)
        with S() as db: routes_trust.purge_user(db, db.get(M.User, WHO), "system"); db.commit()
        res["erased"] = shown(c, rs, ids, viewer, res["ordinary"]); res["strangerErased"] = sorted(shown.by.get(ST, ()))
    res["routes"] = len(rs); res["uncovered"] = sorted({r.path for r in rs} - set(res["ordinary"])); return res


ERASED = set()      # routes that may still give the bare id of an erased account to a stranger: none
