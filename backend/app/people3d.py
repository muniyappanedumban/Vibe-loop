"""The 3D workshop for staff (switch avatarWorkshop, OFF): our own invented people drawn on our server by a free program (Blender), one at a time.

Nothing is installed and nothing is fetched. The owner puts the program into RJI_ENGINES_DIR (deploy/rji-engines/README.md) and staff register its two paths on this card
(PUT /admin/rji/studio {people3dEngine}); then a test picture has to work before the switch can go on. Only people of data/shipped_assets.json can be drawn: no photo, no address,
no person's own avatar and no free text can be sent. A result publishes nothing. It waits for a person's eye; to reach the app it goes through the repository and a rights reviewer.
  GET  /admin/people3d                        state, rules, jobs, people, what the program can make
  POST /admin/people3d/jobs                   {do: test|make, person, as, poses, move}
  GET  /admin/people3d/jobs/{jid}/file/{name} a finished file, for staff only
  POST /admin/people3d/jobs/{jid}             {do: ok|mend|drop, why}
Jobs are rows of the Studio queue (KV "studiojob", type people3d) with their own worker below, so films and 3D work never wait for each other. The program:
  <bin> --data <model> --person ID --as png,blend --poses plain,blink --move "" --side 900 --samples 96 --device cpu|gpu --threads N --out DIR
  writes DIR/progress.json {n, of} on the way and DIR/result.json {files: [names], checks: [{key, ok, says, todo}], note}; <model>/list.json {kinds, poses, moves, people: [{id, sha256}]}."""
import datetime as dt, hashlib, json, logging, os, re, secrets, shutil, signal, subprocess, sys, time, zipfile
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M, studio_desk as SD, studio_jobs as SJ
from .db import get_db
from .kvutil import kv_lock, kv_ms
from .perms import perm, user_perms
from .security import audit

log = logging.getLogger("vibeloop.people3d"); router = APIRouter(tags=["people3d"]); READ, STAFF = perm("config.read"), perm("config")
SWITCH, TYPE, IST = "avatarWorkshop", "people3d", dt.timezone(dt.timedelta(hours=5, minutes=30))
KINDS = {"png": ("image/png", b"\x89PNG\r\n\x1a\n"), "blend": ("application/octet-stream", (b"BLENDER", b"\x28\xb5\x2f\xfd")), "glb": ("model/gltf-binary", b"glTF"), "fbx": ("application/octet-stream", b"Kaydara FBX Binary"), "zip": ("application/zip", b"PK"), "mp4": ("video/mp4", None)}
AS = ("png", "blend", "glb", "gltf", "fbx", "obj", "mp4"); NAME = re.compile(r"[a-z][A-Za-z0-9_-]{0,80}\.(png|blend|glb|fbx|zip|mp4)"); ID = r"^[a-z][A-Za-z0-9_]{1,30}$"
LOST = 120_000      # a running job says every few seconds that it is alive; silent for two minutes: its server is gone


def folder(jid: str = "") -> str:
    """Below the media folder but one level down: neither the copy to the store nor /media/{name} ever looks there."""
    from .render import media_dir
    return os.path.join(media_dir(), ".people3d", jid) if jid else os.path.join(media_dir(), ".people3d")


# ---------- is it there? ----------
def _cfg(db: Session) -> dict:
    from .rji_studio import config
    return config(db)

def _place(cfg: dict) -> dict: return dict((cfg.get("engines") or {}).get(TYPE) or {})

def can(cfg: dict) -> dict | None:
    """What the installed program can make, from its own list; None: not installed."""
    from .rji_avatar import present
    if not present(cfg, TYPE): return None
    try: v = json.loads(open(os.path.join(_place(cfg)["model"], "list.json"), encoding="utf-8").read(400_000))
    except (OSError, ValueError): return None
    if not isinstance(v, dict) or not isinstance(v.get("people"), list): return None
    word = lambda k: [x for x in v.get(k) or [] if isinstance(x, str) and re.fullmatch(r"[a-z][A-Za-z0-9]{0,20}", x)]      # noqa: E731
    return {"kinds": [k for k in AS if k in word("kinds")], "poses": word("poses"), "moves": word("moves"), "people": {p["id"]: p.get("sha256") for p in v["people"] if isinstance(p, dict) and re.match(ID, str(p.get("id")))}}

def ready(cfg: dict, device: str) -> bool:
    t = _place(cfg).get("test") or {}; return can(cfg) is not None and t.get("ok") is True and t.get("looked") is True and t.get("device") == device

def _why_not(cfg: dict, device: str) -> str | None:
    if can(cfg) is None: return "the program is not installed on this server"
    return None if ready(cfg, device) else "make the test picture first, look at it and press Good"

def may_turn_on(db: Session, before: dict | None, after: dict | None) -> None:
    """Asked by every settings change (routes_config). OFF always goes."""
    old, new = ((x or {}).get("features") or {} for x in (before, after))
    if new.get(SWITCH) is True and old.get(SWITCH) is not True and (w := _why_not(_cfg(db), SD.rules(db)["people3dDevice"])): raise HTTPException(409, f"The 3D workshop can't be turned on yet: {w}. Open Studio Tools, Avatars, Workshop")

def on(db: Session) -> bool:
    from .realtime import feature
    return feature(db, None, "avatarWorkshop") is True

def shipped_people() -> dict:
    """recipe -> its line in the written list. Only these can be drawn."""
    from .look_checks import recipe_of
    from .rights import shipped
    return {recipe_of(x): x for x in shipped()["assets"] if x["type"] == "avatar"}


# ---------- jobs ----------
def _rows(db: Session, *w): return select(M.KV).where(M.KV.ns == SJ.NS, M.KV.value["type"].as_string() == TYPE, *w)
def _is(*s): return M.KV.value["status"].as_string().in_(s)
def _today(db: Session) -> int:
    """Ordered today in India, also what was thrown away since."""
    r = db.get(M.KV, SD.KEY); v = ((r.value if r else None) or {}).get("people3dDay") or {}; return int(v.get("n") or 0) if v.get("day") == str(dt.datetime.now(IST).date()) else 0

def one_more(db: Session, p: dict) -> None:
    """After allow(), under the same lock."""
    if p["do"] == "make": SD._put(db, {"people3dDay": {"day": str(dt.datetime.now(IST).date()), "n": _today(db) + 1}})

def newest(db: Session) -> dict:
    """person -> their newest drawing a person called good, for the list of checks."""
    out: dict = {}
    for r in db.scalars(_rows(db, _is("done")).order_by(kv_ms("at")).limit(1000)):
        if r.value["params"]["do"] == "make" and r.value.get("look") == "ok": out[r.value["params"]["person"]] = r.value
    return out

def allow(db: Session, p: dict) -> None:
    """The guard for a new job and for "Try again" on the desk. The caller has the lock of the rules, so two at once can't both take the last place of a day."""
    from .ai_stop import refuse
    refuse(db); c = _cfg(db); r = SD.rules(db); k = can(c)
    if k is None: raise HTTPException(409, "The program is not installed on this server")
    if p["person"] not in shipped_people() or p["person"] not in k["people"]: raise HTTPException(404, "Only people of our own list can be drawn")
    if bad := next((x for x in p["as"] if x not in k["kinds"]), None): raise HTTPException(409, f"The installed program can't make {bad} yet")
    if [x for x in p["poses"] if x not in k["poses"]] or (p["move"] and p["move"] not in k["moves"]): raise HTTPException(400, "The program doesn't know this pose or movement")
    if p["do"] == "test": return
    if not on(db): raise HTTPException(409, "The 3D workshop is switched off")
    if not ready(c, r["people3dDevice"]): raise HTTPException(409, "Make the test picture first, look at it and press Good")
    if _today(db) >= r["people3dPerDay"]: raise HTTPException(429, f"Up to {r['people3dPerDay']} a day")

def _out(j: dict) -> dict:
    p = j.get("params") or {}; return {**{k: j.get(k) for k in ("id", "status", "progress", "at", "doneAt", "sec", "files", "checks", "look", "why", "by", "error", "log", "note")}, **{k: p.get(k) for k in ("do", "person", "as", "poses", "move")}}

def why_waiting(db: Session, test: bool = False) -> str | None:
    """Why nothing starts now. What waits is never lost."""
    from .ai_stop import stopped
    from .rji_gateway import free_ram_mb
    r = SD.rules(db)
    if stopped(db) or r["stopped"]: return "stopped"
    if not test and not on(db): return "off"
    c = _cfg(db)
    if can(c) is None: return "missing"
    if not test and not ready(c, r["people3dDevice"]): return "test"      # another program or another processor since it was ordered
    if _weigh(folder()) + r["people3dMostMb"] * 1024 ** 2 > r["people3dTotalGb"] * 1024 ** 3: return "full"
    if SD.free_gb() < r["diskLeftGb"]: return "space"
    if (m := free_ram_mb()) is not None and m < r["people3dMemoryGb"] * 1024: return "memory"      # None: not known on this machine
    return "night" if not test and r["people3dNight"] and not 1 <= dt.datetime.now(IST).hour < 5 else None


@router.get("/admin/people3d")
def board(a: M.User = Depends(READ), db: Session = Depends(get_db)):
    from .media_costs import _rates
    from .rji_gateway import free_ram_mb
    money = "finance.read" in user_perms(db, a)      # the owner's own price of an hour is on the page of costs: only who may read that page sees it here
    c = _cfg(db); r = SD.rules(db); k = can(c); m = free_ram_mb(); n = size = 0
    for d, _, fs in os.walk(folder()):
        for f in fs:
            try: size += os.path.getsize(os.path.join(d, f)); n += 1
            except OSError: pass
    return {"on": on(db), "installed": k is not None, "registered": bool(_place(c)), "ready": ready(c, r["people3dDevice"]), "test": _place(c).get("test"), "rules": {x: v for x, v in r.items() if x.startswith(TYPE)}, "limits": {x: v for x, v in SD.LIMITS.items() if x.startswith(TYPE)}, "diskLeftGb": r["diskLeftGb"],
            "memoryGb": None if m is None else round(m / 1024, 1), "room": {"bytes": size, "files": n, "freeGb": SD.free_gb()}, "today": _today(db), "waits": why_waiting(db), "testWaits": why_waiting(db, True), "kinds": k["kinds"] if k else [], "poses": k["poses"] if k else [], "moves": k["moves"] if k else [],
            "people": [{"id": i, "says": x["says"], "here": bool(k) and i in k["people"]} for i, x in sorted(shipped_people().items())], "jobs": [_out(x.value) for x in db.scalars(_rows(db).order_by(kv_ms("at").desc()).limit(30))], "took": SD.took(db, M.now_ms() - 30 * 86_400_000, M.now_ms()), "money": money, "hourPaise": (_rates(db)["workPerHour"] or None) if money else None}


class JobIn(BaseModel):
    model_config = {"extra": "forbid"}
    do: Literal["test", "make"]; person: str = Field("", max_length=31, pattern=r"^([a-z][A-Za-z0-9_]{1,30})?$"); as_: list[Literal["png", "blend", "glb", "gltf", "fbx", "obj", "mp4"]] = Field(["png"], alias="as", min_length=1, max_length=7)
    poses: list[str] = Field(["plain"], min_length=1, max_length=12); move: str = Field("", max_length=21)

@router.post("/admin/people3d/jobs")
def add(b: JobIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    kv_lock(db, *SD.KEY); k = can(_cfg(db)); p = {"do": b.do, "person": b.person, "as": list(dict.fromkeys(b.as_)), "poses": list(dict.fromkeys(b.poses)), "move": b.move}
    if b.do == "test": p = {"do": "test", "person": next((i for i in sorted(shipped_people()) if k and i in k["people"]), ""), "as": ["png"], "poses": ["plain"], "move": ""}
    allow(db, p); one_more(db, p); jid = "sj_" + secrets.token_hex(8); j = {"id": jid, "owner": a.id, "by": a.handle, "type": TYPE, "side": "glow", "status": "queued", "at": M.now_ms(), "tries": 0, "params": p}
    db.add(M.KV(ns=SJ.NS, key=jid, value=j)); audit(db, a.handle, "people3d.job", f"{jid} {b.do} {p['person']} {','.join(p['as'])}"); db.commit(); return _out(j)

def _get(db: Session, jid: str, lock: bool = False):
    r = db.get(M.KV, (SJ.NS, jid[:40]), with_for_update=lock)
    if not r or r.value.get("type") != TYPE: raise HTTPException(404, "Not found")
    return r

@router.get("/admin/people3d/jobs/{jid}/file/{name}")
def get_file(jid: str, name: str, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    v = _get(db, jid).value; p = os.path.join(folder(v["id"]), name)
    if name not in {f["name"] for f in v.get("files") or []} or not os.path.isfile(p): raise HTTPException(404, "Not found")
    audit(db, a.handle, "people3d.file", f"{v['id']} {name}"); db.commit()
    return FileResponse(p, media_type=KINDS[name.rsplit(".", 1)[1]][0], filename=name, headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})

class SayIn(BaseModel): do: Literal["ok", "mend", "drop"]; why: str = Field("", max_length=300)

@router.post("/admin/people3d/jobs/{jid}")
def say(jid: str, b: SayIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    r = _get(db, jid, True); v = r.value
    if v["status"] in ("queued", "running"): raise HTTPException(409, "Stop it first" if b.do == "drop" else "It is not finished")
    if b.do != "drop" and v["status"] != "done": raise HTTPException(409, "There is nothing to look at")
    if b.do == "mend" and len(b.why.strip()) < 3: raise HTTPException(400, "Say what should be mended")
    if b.do == "drop": db.delete(r)
    else:
        r.value = {**v, "look": b.do, "why": b.why.strip()}
        if v["params"]["do"] == "test": _test(db, lambda e: {**e["test"], "looked": b.do == "ok"} if (e.get("test") or {}).get("job") == v["id"] else None)
    audit(db, a.handle, f"people3d.{b.do}", f"{jid} {b.why.strip()}"[:200]); db.commit()
    if b.do == "drop": shutil.rmtree(folder(v["id"]), ignore_errors=True)
    return {"ok": True}


# ---------- the worker: one job at a time, in one process of all servers (jobs.start keeps one leader) ----------
class SwitchedOff(Exception): pass

def _alive(j: dict, part: float) -> None:
    """Still wanted? Stop on the desk, a deleted account and the switch end it within seconds."""
    from . import jobs
    from .ai_stop import stopped
    from .db import SessionLocal
    with SessionLocal() as db:
        if stopped(db): raise SwitchedOff()      # the emergency stop: back to its place, made again when the stop is off
        r = db.get(M.KV, (SJ.NS, j["id"]), with_for_update=True)
        if not r or r.value.get("status") != "running" or r.value.get("startedAt") != j["startedAt"]: raise SJ.Cancelled()
        if j["params"]["do"] == "make" and not on(db): raise SwitchedOff()
        r.value = {**r.value, "progress": round(min(0.99, part), 2), "seen": M.now_ms()}; db.commit()
    jobs.beat(TYPE, 30)

def _progress(d: str) -> float:
    try: v = json.loads(open(os.path.join(d, "progress.json"), encoding="utf-8").read(1000)); return max(0.0, float(v["n"]) / max(1.0, float(v["of"])))
    except (OSError, ValueError, KeyError, TypeError): return 0.0

def _weigh(d: str) -> int:
    n = 0
    for r, _, fs in os.walk(d):
        for f in fs:
            try: n += os.path.getsize(os.path.join(r, f))
            except OSError: pass      # gone meanwhile: the program writes while this looks
    return n

def _end(p: subprocess.Popen) -> None:
    """The program and everything it started."""
    try: os.killpg(p.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError): pass
    p.wait()

def _open(path: str, kind: str) -> None:
    """The server opens what it was given: the ending of a name proves nothing."""
    magic = KINDS[kind][1]; head = open(path, "rb").read(32)
    if magic and not head.startswith(magic): raise SJ.CantMake(f"The program gave a broken {kind} file.")
    if kind == "png":
        from PIL import Image
        from . import image_limits  # noqa: F401
        try:
            with Image.open(path) as im: im.verify()
        except Exception: raise SJ.CantMake("The program gave a broken png file.")
    if kind == "zip":
        try: names = zipfile.ZipFile(path).namelist()
        except zipfile.BadZipFile: raise SJ.CantMake("The program gave a broken zip file.")
        if any(n.startswith(("/", "\\")) or ".." in n.split("/") for n in names): raise SJ.CantMake("The program gave a zip file with unsafe names.")
    if kind == "mp4":
        from .routes_uploads import probe_duration
        if not probe_duration(path): raise SJ.CantMake("The program gave a broken mp4 file.")

def _checks(rows) -> list[dict]:
    from .look_checks import row
    from .person_words import SAYS, says
    word = lambda x: says(str(x["key"]), x["ok"] is True) if x["key"] in SAYS or str(x["key"]).startswith("moves_") else str(x["says"])      # noqa: E731
    return [row(str(x["key"])[:24], x["ok"] is True, word(x)[:200], str(x.get("todo") or "")[:200]) for x in (rows if isinstance(rows, list) else [])[:40] if isinstance(x, dict) and x.get("key") and x.get("says") and "ok" in x]

def make(j: dict, cfg: dict, rules: dict, stop=None) -> dict:
    from .look_checks import row
    from .rji_avatar import present
    k = can(cfg)
    if k is None or not present(cfg, TYPE): raise SJ.EngineWaiting()
    e = _place(cfg); p = j["params"]; d = folder(j["id"]); test = p["do"] == "test"; at = time.monotonic(); most = rules["people3dMaxMin"] * 60; room = rules["people3dMostMb"] * 1024 ** 2
    shutil.rmtree(d, ignore_errors=True); os.makedirs(d, mode=0o700)
    cmd = [e["bin"], "--data", e["model"], "--person", p["person"], "--as", ",".join(p["as"]), "--poses", ",".join(p["poses"]), "--move", p["move"], "--side", str(256 if test else rules["people3dSide"]), "--samples", str(16 if test else rules["people3dSamples"]),
           "--device", rules["people3dDevice"], "--threads", str(max(1, (os.cpu_count() or 2) - 1)), "--out", d] + (["--style", str(cfg["style"])] if cfg.get("style") else [])      # the program the owner puts on the server reads --style (photoreal, owner 29 Dec)
    note = os.path.join(d, "log.txt")
    with open(note, "wb") as out:      # none of the server's own settings and keys go to the program
        try: run = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=out, stderr=out, cwd=d, start_new_session=True, env={"PATH": "/usr/local/bin:/usr/bin:/bin", "HOME": d, "TMPDIR": d, "LANG": "C.UTF-8"})
        except OSError: raise SJ.CantMake("The program could not be started. Look at its file and its rights on the server.")
    try:
        try: os.setpriority(os.PRIO_PROCESS, run.pid, 19)
        except OSError: pass
        if sys.platform == "linux":
            try: open(f"/proc/{run.pid}/oom_score_adj", "w").write("1000")      # when memory runs out, this goes first and not the server
            except OSError: pass
        seen = 0.0
        while run.poll() is None:
            if stop is not None and stop.is_set(): raise SwitchedOff()      # this server goes down: the work goes back to its place
            if time.monotonic() - seen > 3: _alive(j, _progress(d)); seen = time.monotonic()
            if time.monotonic() - at > most: raise SJ.CantMake(f"It took longer than {rules['people3dMaxMin']} minutes. Take a smaller picture, less fine, or allow more minutes.")
            if _weigh(d) > room: raise SJ.CantMake(f"Its files grew over {rules['people3dMostMb']} MB.")
            try: run.wait(timeout=1)
            except subprocess.TimeoutExpired: pass
    finally: _end(run)
    if run.returncode:      # its last words, for staff only
        x = open(note, "rb").read()[-4000:].decode("utf-8", "replace").strip().splitlines(); raise Failed("The program stopped with an error.", (x[-1] if x else "")[:200])
    try: res = json.loads(open(os.path.join(d, "result.json"), encoding="utf-8").read(400_000)); names = res["files"]; assert isinstance(names, list) and names
    except (OSError, ValueError, KeyError, TypeError, AssertionError): raise SJ.CantMake("The program ended without saying what it made.")
    files = []
    for n in dict.fromkeys(names):
        q = os.path.join(d, str(n))
        if not isinstance(n, str) or not NAME.fullmatch(n) or os.path.islink(q) or not os.path.isfile(q): raise SJ.CantMake("The program named a file that is not there.")
        _open(q, n.rsplit(".", 1)[1]); files.append({"name": n, "bytes": os.path.getsize(q), "sha256": hashlib.file_digest(open(q, "rb"), "sha256").hexdigest()})
    if sum(f["bytes"] for f in files) > room: raise SJ.CantMake(f"Its files are over {rules['people3dMostMb']} MB.")
    for n in os.listdir(d):
        if n not in {f["name"] for f in files}: q = os.path.join(d, n); shutil.rmtree(q, ignore_errors=True) if os.path.isdir(q) and not os.path.islink(q) else os.remove(q)
    x = shipped_people().get(p["person"]); same = bool(x) and x["recipe"]["sha256"] == k["people"].get(p["person"])
    rows = [*_checks(res.get("checks")), row("source", same, "Drawn from the recipe of our own list", "Copy the newest tools/people3d to the server, then draw again.")]
    return {"files": files, "checks": rows, "note": str(res.get("note") or "")[:300] or None, "sec": round(time.monotonic() - at, 1), "recipe": k["people"].get(p["person"])}

class Failed(SJ.CantMake):
    def __init__(s, says: str, log_: str): super().__init__(says); s.log = log_


def lost(db: Session) -> None:
    """Jobs whose server went away: once more, then never again, so a picture that is too big for the memory can't restart for ever."""
    for r in db.scalars(_rows(db, _is("running")).with_for_update(skip_locked=True)):
        if M.now_ms() - int(r.value.get("seen") or r.value.get("startedAt") or 0) < LOST: continue
        t = int(r.value.get("tries") or 0) + 1; r.value = {**r.value, "tries": t, "progress": None, "startedAt": None, **({"status": "failed", "doneAt": M.now_ms(), "error": "The server stopped while this was drawn. Take a smaller picture."} if t >= 2 else {"status": "queued"})}
    db.commit()

def turn(db: Session, stop=None) -> str | None:
    """One round: the next job that may start now, tests first. Returns its id when one ran."""
    lost(db); start = None; waits: dict = {}; kv_lock(db, *SD.KEY)      # until the commit below: two servers can't both find nothing running
    if db.scalar(_rows(db, _is("running")).limit(1)): db.rollback(); return None      # also when this server became the leader while another one still draws
    for r in sorted(db.scalars(_rows(db, _is("queued")).order_by(kv_ms("at")).limit(200)), key=lambda r: r.value["params"]["do"] != "test"):
        test = r.value["params"]["do"] == "test"
        if test not in waits: waits[test] = why_waiting(db, test)
        if waits[test] is None: start = r.key; break
    if not start: db.rollback(); return None
    r = db.get(M.KV, (SJ.NS, start), with_for_update=True, populate_existing=True)
    if not r or r.value.get("status") != "queued": db.rollback(); return None
    r.value = {**r.value, "status": "running", "startedAt": M.now_ms(), "seen": M.now_ms(), "error": None}; j = dict(r.value); cfg, rules = _cfg(db), SD.rules(db); cfg["style"] = __import__("app.me3d_page", fromlist=["style_text"]).style_text(db); db.commit(); began = time.monotonic()      # owner 29 Dec: the standing photoreal style text, when its switch is on
    try: upd = {"status": "done", "look": "checking", **make(j, cfg, rules, stop)}
    except (SJ.EngineWaiting, SwitchedOff): upd = {"status": "queued", "startedAt": None}
    except SJ.Cancelled: upd = {"status": "cancelled"}
    except SJ.CantMake as e: upd = {"status": "failed", "error": str(e), "log": getattr(e, "log", None)}
    except Exception as e: log.exception("a 3D job failed"); upd = {"status": "failed", "error": "It couldn't be made.", "log": type(e).__name__}
    if upd["status"] != "done": shutil.rmtree(folder(j["id"]), ignore_errors=True)
    if upd["status"] != "queued": upd["doneAt"] = M.now_ms()
    r = db.get(M.KV, (SJ.NS, j["id"]), with_for_update=True, populate_existing=True)
    if not r: shutil.rmtree(folder(j["id"]), ignore_errors=True)      # the account is gone, and its work with it
    elif r.value.get("status") == "running" and r.value.get("startedAt") == j["startedAt"]:
        r.value = {**r.value, **upd, "progress": None}
        if j["params"]["do"] == "test" and upd["status"] in ("done", "failed"): _tested(db, cfg, rules, upd, j["id"])
        if upd["status"] == "done":
            from .look_checks import count
            count(db, "workshop", upd["checks"])
    if r: r.value = {**r.value, "workSec": round(float(r.value.get("workSec") or 0) + time.monotonic() - began, 1)}
    db.commit(); return j["id"]

def _test(db: Session, change) -> None:
    """The kept test of the registered program; None from change: leave it."""
    row = kv_lock(db, "rji", "studio", {}); v = dict(row.value or {}); e = dict((v.get("engines") or {}).get(TYPE) or {}); t = change(e)
    if t is not None: row.value = {**v, "engines": {**v["engines"], TYPE: {**e, "test": t}}}

def _tested(db: Session, cfg: dict, rules: dict, upd: dict, jid: str) -> None:
    """The test belongs to one program and one kind of processor. Another place registered meanwhile: it says nothing about that one. It counts once a person looked at the picture (say)."""
    was = _place(cfg); _test(db, lambda e: {"ok": upd["status"] == "done", "looked": None, "job": jid, "at": M.now_ms(), "sec": upd.get("sec"), "device": rules["people3dDevice"], "why": upd.get("error")} if (e.get("bin"), e.get("model")) == (was.get("bin"), was.get("model")) else None)

def sweep(db: Session) -> int:
    """Finished work older than the days on the Retention page goes, and folders nobody has a job for (an erased account)."""
    from .routes_retention import days
    keep = days(db, "workshopFilesDays"); n = 0
    if keep:
        for r in db.scalars(_rows(db, _is("done", "failed", "cancelled"), kv_ms("at") < M.now_ms() - keep * 86_400_000).limit(1000)): db.delete(r); n += 1
        db.commit()
    for d in os.listdir(folder()) if os.path.isdir(folder()) else []:
        if db.get(M.KV, (SJ.NS, d)) is None: shutil.rmtree(folder(d), ignore_errors=True)
    return n

def loop(stop):
    from .db import SessionLocal
    from .rights import file_shipped
    filed, swept = False, 0.0
    while not stop.wait(20):
        with SessionLocal() as db:
            try:
                if not filed: file_shipped(db); db.commit(); filed = True      # once after each start: a release may have brought other files
                turn(db, stop)
                if time.monotonic() - swept > 3600 or not swept: swept = time.monotonic(); sweep(db)
            except Exception: db.rollback(); log.exception("3D workshop")
