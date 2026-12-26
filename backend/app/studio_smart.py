"""Creator Studio 1.0, part 2: what is in the person's own files, and an edit plan made from it. Everything OFF (features.studioSmart).

  POST /studio/look {urls}        looks through own files on the Studio queue: pictures for the line of time, loudness, quiet parts, changes of scene,
                                  and the words with their times where the server has our own speech reader (captions.py, whisper.cpp); no service outside
  GET  /studio/look?urls=a,b      what was found so far
  POST /studio/projects/{did}/plan {text, style}   a list of suggested changes. Nothing is changed: the app shows them and the person chooses
  GET · PUT · DELETE /studio/styles                the person's own styles; POST /studio/styles/learn {urls} measures films they chose
The plan is fixed rules, not a guess machine: each suggestion says why, speech is never taken out because it was hard to hear, and an extra clip is
only ever one of the person's own files. What people say or write is only compared with word lists; it never becomes a command."""
import base64, difflib, json, math, os, re, secrets, statistics, subprocess, tempfile
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import String, literal_column, select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .config_resolver import BASE
from .feature_registry import META
from .kvutil import kv_ms
from .ratelimit import write_limit
from .security import current_user
from .studio_project import URL, CaptionLook, Look, Project, _mine, items, read, starts_of, need, parts

router = APIRouter(tags=["studio"])
BASE["features"].setdefault("studioSmart", False)
BASE["features"].setdefault("studioCharts", False); META.setdefault("studioCharts", ("glow", "vibeloop2", "normal", []))  # owner 21 Dec: a bar chart card in Studio films from the creator's own numbers (studio_render.chart_pic), OFF
NS, STYLES = "studiolook", "studiostyle"
PER_DAY, MAX_STYLES, STRIP, STEP = 100, 20, 40, 0.1
SEC_MOST = 7200


def _on(db: Session, u: M.User, part: str | None = None):
    from .realtime import feature
    if not (feature(db, u, "studioJobs") and feature(db, u, "studioProjects") is True and feature(db, u, "studioSmart") is True): raise HTTPException(404, "Not available")
    if part: need(db, u, part)


# ---- looking through a file (runs on the Studio queue) ------------------------------------------------------------------------------------

def quiet_parts(db10: list[float], least: float = 0.8, floor: float = 0.1) -> tuple[list[list[float]], bool]:
    """Loudness per tenth of a second → the quiet parts, measured against this file's own noise, so a noisy street isn't "never quiet" and a soft
    voice isn't "always quiet". Second answer: is there no sound to speak of at all.
    floor: the share of the time that is surely quiet; turns_of asks with less, so that a softer second voice is not taken for a pause."""
    if not db10: return [], True
    s = sorted(db10); low, high = s[int(len(s) * floor)], s[min(len(s) - 1, len(s) * 9 // 10)]
    if high < -50: return [], True
    if high - low < 8: return [], False      # one even noise: what is a pause can't be told, so none is claimed
    line = low + (high - low) * 0.3; out, at = [], None
    for i, v in enumerate([*db10, 0.0]):
        if v < line and i < len(db10): at = i if at is None else at
        elif at is not None:
            if (i - at) * STEP >= least: out.append([round(at * STEP, 2), round(i * STEP, 2)])
            at = None
    return out, False


def heard_words(data: dict) -> list[dict]:
    """whisper.cpp's full answer, one word per piece → [{w, at, until, sure}]."""
    out = []
    for seg in data.get("transcription") or []:
        w = " ".join(str(seg.get("text") or "").split()); off = seg.get("offsets") or {}
        if not w or re.fullmatch(r"[\[(].*[\])]|[^\w]+", w): continue
        p = [float(t["p"]) for t in seg.get("tokens") or [] if isinstance(t.get("p"), (int, float)) and not str(t.get("text", "")).startswith("[_")]
        a, z = float(off.get("from") or 0) / 1000, float(off.get("to") or 0) / 1000
        out.append({"w": w[:60], "at": round(a, 2), "until": round(max(z, a + 0.05), 2), "sure": round(sum(p) / len(p), 2) if p else None})
    return out


def look_at(job: dict) -> dict:
    """One file, looked through once. Every step is the Studio's own engine on this disk, with its time limit and only real media containers."""
    from . import studio_ffmpeg as SF
    from .captions import THREADS, TIMEOUT_SEC, capable, whisper_bin, whisper_model
    from .db import SessionLocal
    from .render import path_of, release
    from .routes_uploads import probe_duration
    from .studio_jobs import CantMake, EngineWaiting
    from .studio_render import Run, seen_sound
    import array
    b = SF.binary()
    if not b: raise EngineWaiting()
    src = path_of(job["src"])
    if not src: raise CantMake("The file is gone.")
    go = Run(job["id"], b, 4)
    try:
        sec = probe_duration(src) or 0
        if not 0 < sec <= SEC_MOST: raise CantMake("The length of this file can't be read.")
        got: dict = {"sec": round(sec, 2), "strip": None, "shots": [], "quiet": [], "silent": True, "wave": [], "words": None, "look": None}
        with tempfile.TemporaryDirectory(prefix="look-") as tmp:
            if job["params"]["kind"] == "video":
                n = max(1, min(STRIP, int(sec))); f = os.path.join(tmp, "s.jpg")
                go.go([*SF.ONLY, "-i", src, "-map", "0:v:0", "-vf", f"fps={n / sec:.6f},scale=-2:72,tile={n}x1:nb_frames={n}", "-frames:v", "1", "-c:v", "mjpeg", "-q:v", "6", "-f", "image2", "-update", "1", f])
                if os.path.exists(f) and os.path.getsize(f) < 400_000:
                    with open(f, "rb") as h: got["strip"] = {"n": n, "img": "data:image/jpeg;base64," + base64.b64encode(h.read()).decode()}
                t = go.go([*SF.ONLY, "-i", src, "-map", "0:v:0", "-vf", "scale=-2:180,select='gt(scene,0.3)',showinfo", "-an", "-f", "null", "-"])
                from .video_ops import parse_scenes
                got["shots"] = [round(x, 2) for x in parse_scenes(t)][:2000]
                st = os.path.join(tmp, "look.txt"); go.go([*SF.ONLY, "-i", src, "-map", "0:v:0", "-vf", f"fps={min(1, 60 / sec):.5f},scale=-2:180,signalstats,metadata=print:file={st}", "-an", "-f", "null", "-"])
                from .video_ops import means
                if os.path.exists(st):
                    with open(st, encoding="utf-8", errors="replace") as h: y, sat, _, _ = means(h.read())
                    got["look"] = {"light": round(y), "colour": round(sat)}
            if seen_sound(b, src):
                raw = os.path.join(tmp, "s.raw"); go.go([*SF.ONLY, "-i", src, "-map", "0:a:0", "-ac", "1", "-ar", "8000", "-f", "s16le", "-c:a", "pcm_s16le", raw]); loud = []
                with open(raw, "rb") as h:
                    while chunk := h.read(int(8000 * STEP) * 2):
                        x = array.array("h", chunk[:len(chunk) // 2 * 2]); r = math.sqrt(sum(v * v for v in x) / max(1, len(x))); loud.append(20 * math.log10(max(r, 1) / 32768))
                os.remove(raw); got["quiet"], got["silent"] = quiet_parts(loud); k = max(1, math.ceil(len(loud) / 2000))
                got["wave"] = [max(0, min(100, round((max(loud[i:i + k]) + 60) / 60 * 100))) for i in range(0, len(loud), k)]
                if not got["silent"] and capable() and (job.get("params") or {}).get("words", True):
                    wav = os.path.join(tmp, "s.wav"); go.go([*SF.ONLY, "-i", src, "-map", "0:a:0", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", wav]); base = os.path.join(tmp, "w")
                    try:
                        subprocess.run([whisper_bin(), "-m", whisper_model(), "-f", wav, "-ml", "1", "-sow", "-ojf", "-of", base, "-l", "auto", "-t", str(THREADS), "-np"], check=True, timeout=max(TIMEOUT_SEC, int(sec * 3)), capture_output=True)
                        with open(base + ".json", encoding="utf-8", errors="replace") as h: d = json.load(h)
                        got["words"] = heard_words(d)[:20000]; got["lang"] = str((d.get("result") or {}).get("language") or "")[:8]
                    except (subprocess.SubprocessError, OSError, ValueError): got["words"] = None      # not heard: said so, nothing is made up
        go.ask(); mid = job["src"][7:].split(".")[0]
        with SessionLocal() as db:
            db.merge(M.KV(ns=NS, key=mid, value={**got, "owner": job["owner"], "at": M.now_ms()})); db.commit()
        return {"out": None, "size": None}
    finally: release(src)


class UrlsIn(BaseModel): urls: list[str] = Field(min_length=1, max_length=40)


def _files(db: Session, u: M.User, urls: list[str]) -> dict[str, M.MediaFile]:
    if any(not re.fullmatch(URL, x) for x in urls): raise HTTPException(400, "Choose files of yours")
    rows = {m.id: m for m in db.scalars(select(M.MediaFile).where(M.MediaFile.id.in_({x[7:].split(".")[0] for x in urls}), M.MediaFile.owner_id == u.id))}
    out = {x: rows.get(x[7:].split(".")[0]) for x in urls}
    if any(m is None or m.view_once for m in out.values()): raise HTTPException(404, "Only your own files can be used")
    return out


def _found(db: Session, u: M.User, files: dict[str, M.MediaFile]) -> dict[str, dict]:
    rows = {r.key: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.in_({m.id for m in files.values()})))}
    return {x: v for x, m in files.items() if (v := rows.get(m.id)) and v.get("owner") == u.id}


def reads(db: Session, u: M.User) -> bool:
    """Speech is read only while staff and the person both want it; a person's own "no" to smart help counts here too."""
    from .ai_stop import own_off
    return parts(db, u)["words"] and not own_off(u)


@router.post("/studio/look")
def ask_look(b: UrlsIn, u: M.User = Depends(write_limit("upload_init")), db: Session = Depends(get_db)):
    from . import studio_jobs as SJ
    _on(db, u); words = reads(db, u); f = _files(db, u, b.urls); have = _found(db, u, f); day = M.now_ms() - 86_400_000
    mine = [r.value for r in db.scalars(select(M.KV).where(*SJ._where("owner", u.id), kv_ms("at") > day).limit(1001)) if r.value.get("type") == "project_look"]
    going = {j["src"] for j in mine if j.get("status") in ("queued", "running")}; n = 0
    for x, m in f.items():
        if x in have or x in going or m.kind not in ("video", "audio"): continue
        if m.scan_status != "clean": raise HTTPException(409, "A file is still being checked")
        if len(mine) + n >= PER_DAY: raise HTTPException(429, "That is all for today. Try again tomorrow")
        jid = "sj_" + secrets.token_hex(8); n += 1
        db.add(M.KV(ns=SJ.NS, key=jid, value={"id": jid, "owner": u.id, "type": "project_look", "src": x, "side": "glow", "status": "queued", "at": M.now_ms(), "tries": 0, "params": {"kind": m.kind, "words": words}, "watermark": None}))
    db.commit(); return found(",".join(f), u, db)


@router.get("/studio/look")
def found(urls: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from . import studio_jobs as SJ
    from .captions import capable
    _on(db, u); f = _files(db, u, [x for x in urls.split(",") if x][:40]); have = _found(db, u, f); jobs = {}
    for r in db.scalars(select(M.KV).where(*SJ._where("owner", u.id)).order_by(kv_ms("at")).limit(1001)):
        if r.value.get("type") == "project_look": jobs[r.value.get("src")] = r.value.get("status")
    return {"speech": capable() and reads(db, u), "items": {x: ({"state": "done", **{k: have[x].get(k) for k in ("sec", "strip", "shots", "quiet", "silent", "wave", "words", "lang", "look")}} if x in have else {"state": jobs.get(x) or "none"}) for x in f}}


# ---- the plan (pure) ----------------------------------------------------------------------------------------------------------------------

FILLERS = {"um", "umm", "uh", "uhh", "uhm", "er", "erm", "ah", "ahh", "hmm", "hm", "mmm", "ம்", "ம்ம்", "அஹ்", "உம்", "उम", "अं", "हम्म", "അം", "ఉమ్", "ಉಮ್"}
ASKS = {      # what the sentence asks for; Indian words in their own letters and as people type them
    "pauses": r"pause|silen|quiet part|gap|இடைவெளி|நிசப்த|idaiveli|चुप|खामोश|chup|విరామ|ನಿಶ್ಯಬ್ದ|നിശബ്ദ",
    "takes": r"\btakes?\b|repeat|said twice|retake|best one|திரும்ப|thirumba|दोबारा|dobara",
    "fillers": r"\bums?\b|\buh|filler|ம்ம்|உம்",
    "words": r"caption|subtitle|\bwords\b|வார்த்தை|எழுத்து|vaarth|ezhuth|शब्द|लिख|కాప్షన్|ಪದ|വാക്ക",
    "softer": r"(music|song|பாட்டு|இசை|paattu|गाना|gaana).{0,24}(soft|lower|down|quiet|less|குறை|korai|kammi|कम|kam)|(soft|lower|quiet|less).{0,16}(music|song)",
    "louder": r"(music|song|பாட்டு|இசை|paattu|गाना|gaana).{0,24}(loud|\bup\b|more|அதிக|adhiga|ज़्यादा|zyada)|loud\w*.{0,10}(music|song)",
    "clean": r"noise|clean.{0,12}(voice|sound)|சத்தம்|இரைச்சல்|शोर|shor\b",
    "extra": r"b-?roll|extra clip|extra pic|cutaway", "zoom": r"zoom|closer", "style": r"my style|என் ஸ்டைல்|mera style|en style",
    "tall": r"\btall\b|reel|shorts?\b|vertical|9:16", "square": r"square|1:1", "wide": r"\bwide\b|youtube|landscape|16:9"}


def asked(text: str) -> dict:
    t = text.lower(); out = {k: True for k, rx in ASKS.items() if re.search(rx, t)}
    if m := re.search(r"(\d{1,4})\s*(seconds?|secs?|s\b|minutes?|mins?|m\b|நொடி|நிமிட|सेकंड|मिनट|nodi|nimisham)", t): out["seconds"] = int(m.group(1)) * (60 if re.match(r"m|நிமிட|मिनट|nimi", m.group(2)) else 1)
    return out


def lines_of(words: list[dict], gap: float = 0.6) -> list[dict]:
    """The words in spoken lines: a new one after a pause or the end of a sentence."""
    out: list[dict] = []
    for w in words:
        if out and w["at"] - out[-1]["until"] < gap and not re.search(r"[.!?।]$", out[-1]["words"][-1]["w"]): out[-1]["words"].append(w); out[-1]["until"] = w["until"]
        else: out.append({"at": w["at"], "until": w["until"], "words": [w]})
    return out


def _plain(line: dict) -> list[str]: return [x for w in line["words"] if (x := re.sub(r"[^\wऀ-ൿ]", "", w["w"].lower())) and x not in FILLERS]


def takes_of(lines: list[dict]) -> list[dict]:
    """The same line said again soon after: the groups, and which one to keep. The fullest wins, then the steadiest, then the last one said."""
    out, used = [], set()
    for i, a in enumerate(lines):
        if i in used or len(_plain(a)) < 3: continue
        group = [i]
        for j in range(i + 1, min(i + 8, len(lines))):
            x, y = _plain(lines[group[-1]]), _plain(lines[j])
            if lines[j]["at"] - lines[group[-1]]["until"] > 30: break
            if len(y) < 2: continue
            k = min(len(x), len(y)); start = difflib.SequenceMatcher(None, x[:k], y[:k]).ratio()
            if difflib.SequenceMatcher(None, x, y).ratio() >= 0.75 or (k >= 3 and k >= 0.4 * max(len(x), len(y)) and start >= 0.85): group.append(j)
        if len(group) < 2: continue
        used |= set(group); full = max(len(_plain(lines[g])) for g in group)
        def mark(g): w = lines[g]["words"]; s = [x["sure"] for x in w if x.get("sure") is not None]; hum = sum(1 for x in w if re.sub(r"\W", "", x["w"].lower()) in FILLERS); return (len(_plain(lines[g])) >= full * 0.9, -hum, round(sum(s) / len(s), 1) if s else 0, g)
        best = max(group, key=mark); out.append({"lines": group, "keep": best})
    return out


def captions_of(lines: list[dict], per: int) -> list[dict]:
    out = []
    for ln in lines:
        ws = [w for w in ln["words"] if re.sub(r"\W", "", w["w"].lower()) not in FILLERS]
        for i in range(0, len(ws), per):
            part = ws[i:i + per]; out.append({"from": part[0]["at"], "until": round(max(part[-1]["until"], part[0]["at"] + 0.4), 2), "text": " ".join(w["w"] for w in part), "words": [{"at": w["at"]} for w in part]})
    return out


def plan_of(p: Project, seen: dict[str, dict], names: dict[str, str], text: str, style: dict | None) -> list[dict]:
    """Suggestions, each with what it changes in plain numbers. Times are those of the file, so they stay right whatever is done first."""
    a = asked(text); none = not a; steps: list[dict] = []; used = {}
    for c in p.clips:
        if c.kind == "video": used.setdefault(c.url, []).append((c.start, c.end, c.speed))
    kept = lambda u, s, e: any(min(e, z) - max(s, b) > 0.05 for b, z, _ in used[u])      # noqa: E731
    left = lambda xs: sum(max(0.0, min(x["to"], z) - max(x["from"], b)) / v for x in xs for b, z, v in used[x["url"]])      # noqa: E731  what it really takes out of the film as it is now
    def add(kind: str, says: str, why: str, edits: list, on: bool = True, saves: float = 0):
        if edits: steps.append({"id": f"{kind}{len(steps)}", "kind": kind, "says": says, "why": why, "on": on, "saves": round(saves, 1), "edits": edits})
    cut = lambda u, s, e: {"op": "cut", "url": u, "from": round(s, 2), "to": round(e, 2)}      # noqa: E731
    gone: dict[str, list] = {u: [] for u in used}
    for u in used:
        v = seen.get(u) or {}; lines = lines_of(v.get("words") or [])
        if none or a.get("takes"):
            for g in takes_of(lines):
                drop = [i for i in g["lines"] if i != g["keep"] and kept(u, lines[i]["at"], lines[i]["until"])]
                if not drop or not kept(u, lines[g["keep"]]["at"], lines[g["keep"]]["until"]): continue
                e = [cut(u, lines[i]["at"], lines[i + 1]["at"] if i + 1 < len(lines) and lines[i + 1]["at"] - lines[i]["until"] < 3 else lines[i]["until"]) for i in drop]; gone[u] += [(x["from"], x["to"]) for x in e]
                says = " ".join(w["w"] for w in lines[g["keep"]]["words"])[:60]
                add("takes", f"Keep take {g['lines'].index(g['keep']) + 1} of “{says}”", f"You said it {len(g['lines'])} times", [*e, {"op": "note", "url": u, "takes": [{"n": k + 1, "from": lines[i]["at"], "to": lines[i]["until"], "keep": i == g["keep"]} for k, i in enumerate(g["lines"])]}], saves=left(e))
        if none or a.get("fillers"):
            e = [cut(u, w["at"], w["until"]) for w in v.get("words") or [] if re.sub(r"\W", "", w["w"].lower()) in FILLERS and kept(u, w["at"], w["until"]) and not any(s <= w["at"] < z for s, z in gone[u])]
            add("fillers", f"Take out “um” and “uh”, {len(e)} times", "Short sounds between words", e[:200], saves=left(e))
        if none or a.get("pauses"):
            talk = v.get("words") or []
            # a word the reader heard is never cut, however quiet it was
            e = [cut(u, s + 0.2, z - 0.2) for s, z in v.get("quiet") or [] if z - s >= 0.9 and left([cut(u, s + 0.2, z - 0.2)]) >= 0.3 and not any(w["at"] < z - 0.2 and w["until"] > s + 0.2 for w in talk) and not any(b <= s + 0.2 < x for b, x in gone[u])]
            add("pauses", f"Take out {len(e)} long pause{'s' if len(e) != 1 else ''}", "Nobody speaks there", e[:200], saves=left(e))
    if (none or a.get("words")) and not items(p, "captions"):
        per = int((style or {}).get("capWords") or 5); e = [{"op": "captions", "url": u, "items": captions_of(lines_of(v["words"]), per)[:600]} for u in used if (v := seen.get(u)) and v.get("words")]
        add("words", "Words on the film", "From what was said. You can change each line", [x for x in e if x["items"]])
    if a.get("clean"): add("clean", "Less noise behind the voice", "On every clip with sound", [{"op": "clean"}])
    if (a.get("softer") or a.get("louder")) and items(p, "music"): add("music", "Softer music" if a.get("softer") else "Louder music", "You asked for it", [{"op": "music", "by": -6 if a.get("softer") else 5}])
    for k, s, n in (("tall", "9:16", "Tall"), ("square", "1:1", "Square"), ("wide", "16:9", "Wide")):
        if a.get(k) and p.shape != s: add("shape", f"{n} film, {s}", "You asked for it", [{"op": "shape", "shape": s}]); break
    if none or a.get("extra"):
        spoken = [(u, ln) for u in used for ln in lines_of((seen.get(u) or {}).get("words") or [])]; e = []
        for url, name in names.items():
            if url in used or any((i.model_extra or {}).get("src") == url for i in items(p, "broll")): continue
            nw = {x for x in re.split(r"[\W_\d]+", name.lower()) if len(x) >= 4}
            best = max(((len(nw & set(_plain(ln))), u, ln) for u, ln in spoken), key=lambda x: x[0], default=(0, "", {}))
            if best[0] and kept(best[1], best[2]["at"], best[2]["until"]): e.append({"op": "extra", "src": url, "name": name, "url": best[1], "from": best[2]["at"], "to": round(min(best[2]["until"], best[2]["at"] + 4), 2)})
        add("extra", f"Your extra clips at {len(e)} place{'s' if len(e) != 1 else ''}", "Their names match what you say there", e[:20], on=bool(a.get("extra")))
    if a.get("zoom") or (style or {}).get("zoom"):
        e = [{"op": "zoom", "url": u, "from": ln["at"], "to": ln["until"]} for u in used for ln in lines_of((seen.get(u) or {}).get("words") or []) if 1.2 <= ln["until"] - ln["at"] <= 12 and re.search(r"[!?]$", ln["words"][-1]["w"]) and kept(u, ln["at"], ln["until"])][:6]
        add("zoom", f"Come closer on {len(e)} key line{'s' if len(e) != 1 else ''}", "Lines said as a question or with force", e, on=bool(a.get("zoom")))
    if style: add("style", f"Your style “{style['name']}”", "Words, colours and music as you saved them", [{"op": "style", "style": {k: style.get(k) for k in ("captions", "look", "musicGain", "shape")}}])
    if a.get("seconds"):
        now = starts_of(p)[1] - sum(s["saves"] for s in steps)
        if now > a["seconds"] + 0.5: add("length", f"End at {a['seconds']} seconds", "What comes after is taken out last; you can choose other parts instead", [{"op": "short", "seconds": a["seconds"]}], saves=now - a["seconds"])
    return steps


class PlanIn(BaseModel): text: str = Field(default="", max_length=500); style: str | None = Field(default=None, max_length=40)


@router.post("/studio/projects/{did}/plan")
def plan(did: str, b: PlanIn, u: M.User = Depends(write_limit("upload_init")), db: Session = Depends(get_db)):
    from .captions import capable
    _on(db, u, "smart"); d = _mine(db, u, did); p = read(d.body); names = {str(f.get("url")): str(f.get("name") or "")[:80] for f in d.body.get("files") or [] if isinstance(f, dict) and re.fullmatch(URL, str(f.get("url") or ""))}
    vids = {c.url for c in p.clips if c.kind == "video"}; f = _files(db, u, sorted(vids)) if vids else {}; have = _found(db, u, f); st = next((s for s in _styles(db, u.id) if s["id"] == b.style), None) if b.style else None
    if b.style and not st: raise HTTPException(404, "That style is gone")
    return {"version": d.version, "steps": plan_of(p, have, names, b.text, st), "unseen": [x for x in f if x not in have], "speech": capable() and any((v.get("words") for v in have.values())), "silent": bool(have) and all(v.get("silent") for v in have.values())}


# ---- long to short ------------------------------------------------------------------------------------------------------------------------

def shorts_of(v: dict) -> list[dict]:
    """The liveliest stretches of 15 to 30 seconds of a long film (video_ops.clips_of), starting and ending at a change of scene or in a pause, and
    never in the middle of a word. Told as what it is: loud and lively, not "the best"."""
    from .video_ops import clips_of
    wave, sec = v.get("wave") or [], float(v.get("sec") or 0)
    if not wave or v.get("silent"): return []
    energy = [max(wave[int(i / sec * len(wave)):int((i + 1) / sec * len(wave)) + 1] or [0]) / 100 for i in range(int(sec))]; words = v.get("words") or []
    bounds = [b for b in [*(v.get("shots") or []), *((a + z) / 2 for a, z in v.get("quiet") or [])] if not any(w["at"] < b < w["until"] for w in words)]; out = []
    for c in clips_of(energy, bounds, sec):
        for w in words:
            if w["at"] < c["at"] < w["until"]: c["at"] = w["at"]
            if w["at"] < c["until"] < w["until"]: c["until"] = w["until"]
        out.append({"from": c["at"], "to": c["until"], "says": " ".join(w["w"] for w in words if c["at"] <= w["at"] < c["until"])[:80]})
    return out


@router.get("/studio/shorts")
def shorts(url: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "shorts"); v = _found(db, u, _files(db, u, [url])).get(url); return {"ready": v is not None, "items": shorts_of(v) if v else []}


# ---- before posting: how the film starts, and whose turn it is (page 99: E040, E048) ---------------------------------------------------------
for _k in ("openingGuess", "voiceTurns"): BASE["features"].setdefault(_k, False); META[_k] = ("glow", "LoopVib15", "normal", ["studioSmart"])
GREET = re.compile(r"^(hi+|hey+|hello+|hallo|namaste|namaskar\w*|vanakkam|salaam|good (morning|evening|afternoon)|welcome( back)?|வணக்கம்|नमस्ते|नमस्कार|నమస్కారం|നമസ്കാരം|ನಮಸ್ಕಾರ)(?!\w)", re.I)      # not \\b: a vowel sign at the end is no letter to it


def _moves(v: dict) -> bool | None:
    """Do the first pictures of the strip differ? None: they lie too far apart to tell."""
    import cv2, numpy as np
    s = v.get("strip") or {}; n, sec = int(s.get("n") or 0), float(v.get("sec") or 0)
    if any(0 < x <= 3 for x in v.get("shots") or []): return True
    if n < 2 or sec / n > 1.6: return None
    p = cv2.imdecode(np.frombuffer(base64.b64decode(s["img"].split(",", 1)[1]), np.uint8), cv2.IMREAD_GRAYSCALE)
    if p is None: return None
    w = p.shape[1] // n; first = [p[:, i * w:(i + 1) * w].astype(np.float32) for i in range(min(n, math.ceil(3 * n / sec) + 1))]; return max(float(np.abs(a - b).mean()) for a, b in zip(first, first[1:])) >= 6


def opening_of(v: dict) -> dict:
    """The first three seconds of a film before it is posted, from what look_at found: [{key, ok, says}] and an estimate. What can't be told is left out, not guessed."""
    rows: list[dict] = []; add = lambda key, ok, yes, no: rows.append({"key": key, "ok": bool(ok), "says": yes if ok else no})      # noqa: E731
    sec = float(v.get("sec") or 0); wave = v.get("wave") or []
    if (m := _moves(v)) is not None: add("moves", m, "The picture changes at once", "The picture hardly changes. Start with something that moves")
    if v.get("silent") or not wave: add("sound", False, "", "It has no sound. Put words on the picture, or a sound")
    else:
        a = [x for i, x in enumerate(wave) if i * sec / len(wave) < 3]; mid = statistics.median(x for x in wave); late = next((i * sec / len(wave) for i, x in enumerate(wave) if x >= max(20, mid - 12)), sec)
        add("sound", late <= 0.8, "The sound begins at once", f"The sound begins only after {min(late, 99):.1f} seconds"); add("loud", max(a) >= mid - 5, "The start is as loud as the rest", "The start is softer than the rest")
    if words := v.get("words"):
        add("words", words[0]["at"] <= 1.5, "The first word comes at once", f"The first word comes after {words[0]['at']:.0f} seconds"); add("point", not GREET.match(" ".join(w["w"] for w in words[:3])), "It begins with what it is about", "It begins with a greeting. Say first what people will see")
    good = sum(r["ok"] for r in rows) / len(rows)
    return {"estimate": "strong" if good >= 0.8 else "middle" if good >= 0.5 else "weak", "checks": rows, "says": "An estimate from your own film. It is no promise of views."}


def _one(db: Session, u: M.User, key: str, url: str) -> dict | None:
    from .realtime import feature
    _on(db, u)
    if feature(db, u, key) is not True: raise HTTPException(404, "Not available")
    f = _files(db, u, [url]); return _found(db, u, f).get(url)


@router.get("/studio/opening")
def opening(url: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """ready false: ask POST /studio/look for this film first."""
    v = _one(db, u, "openingGuess", url)
    if v and not v.get("strip"): raise HTTPException(400, "Choose a video")
    return {"ready": v is not None, **(opening_of(v) if v else {})}


@router.get("/studio/turns")
def turns(url: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .captions import turns_of
    v = _one(db, u, "voiceTurns", url); return {"ready": v is not None, **(turns_of(v) if v else {})}


# ---- my brand -----------------------------------------------------------------------------------------------------------------------------

class Brand(BaseModel):
    name: str = Field(default="", max_length=60); logo: str | None = Field(default=None, pattern=URL); colours: list[str] = Field(default_factory=list, max_length=5)


BRAND = "studiobrand"


@router.get("/studio/brand")
def brand(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .media_links import view
    _on(db, u, "brand"); r = db.get(M.KV, (BRAND, u.id)); v = r.value if r else {"name": "", "logo": None, "colours": []}; return {**v, "view": view(db, v.get("logo"), u.id) if v.get("logo") else {}}


@router.put("/studio/brand")
def put_brand(b: Brand, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "brand")
    if any(not re.fullmatch(r"#[0-9A-Fa-f]{6}", c) for c in b.colours): raise HTTPException(400, "A colour looks like #1A2B3C")
    if b.logo and _files(db, u, [b.logo])[b.logo].kind != "image": raise HTTPException(400, "Choose a picture as the logo")
    db.merge(M.KV(ns=BRAND, key=u.id, value=b.model_dump())); db.commit(); return brand(u, db)


# ---- my styles ----------------------------------------------------------------------------------------------------------------------------

class Style(BaseModel):
    id: str | None = Field(default=None, pattern=r"^st_[a-f0-9]{8}$"); name: str = Field(min_length=1, max_length=40); shotSec: float | None = Field(default=None, ge=0.3, le=60); capWords: int = Field(default=5, ge=1, le=12)
    captions: CaptionLook | None = None; look: Look | None = None; musicGain: float | None = Field(default=None, ge=-40, le=6); shape: Literal["9:16", "16:9", "1:1", "4:5"] | None = None; zoom: bool = False


def _styles(db: Session, uid: str) -> list[dict]:
    r = db.get(M.KV, (STYLES, uid)); return list((r.value.get("items") if r else None) or [])


@router.get("/studio/styles")
def styles(u: M.User = Depends(current_user), db: Session = Depends(get_db)): _on(db, u, "styles"); return {"items": _styles(db, u.id), "max": MAX_STYLES}


@router.put("/studio/styles")
def put_style(b: Style, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Saved only when the person presses Save; a style never changes by itself. The version counts up, the last five are kept to go back to."""
    _on(db, u, "styles"); db.get(M.User, u.id, with_for_update=True); r = db.get(M.KV, (STYLES, u.id)); xs = _styles(db, u.id); old = next((s for s in xs if s["id"] == b.id), None)
    if b.id and not old: raise HTTPException(404, "That style is gone")
    if not old and len(xs) >= MAX_STYLES: raise HTTPException(409, f"You can keep up to {MAX_STYLES} styles")
    v = b.model_dump(mode="json"); s = {**v, "id": b.id or "st_" + secrets.token_hex(4), "version": (old["version"] + 1) if old else 1, "at": M.now_ms(), "was": ([{k: x for k, x in old.items() if k != "was"}, *old.get("was", [])][:5] if old else [])}
    xs = [s if x["id"] == s["id"] else x for x in xs] if old else [s, *xs]
    if r: r.value = {"items": xs}
    else: db.add(M.KV(ns=STYLES, key=u.id, value={"items": xs}))
    db.commit(); return s


@router.delete("/studio/styles/{sid}")
def drop_style(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "styles"); r = db.get(M.KV, (STYLES, u.id), with_for_update=True)
    if not r or not any(s["id"] == sid for s in r.value["items"]): raise HTTPException(404, "That style is gone")
    r.value = {"items": [s for s in r.value["items"] if s["id"] != sid]}; db.commit(); return {"ok": True}


def learnt(xs: list[dict]) -> list[dict]:
    """What can really be measured in the films, and how sure it is. Words burnt into a picture can't be read here, so they are asked, never guessed."""
    shots = [b - a for v in xs for a, b in zip([0, *v.get("shots", [])], [*v.get("shots", []), v["sec"]]) if b - a >= 0.3]; cuts = sum(len(v.get("shots") or []) for v in xs); out = []
    if shots:
        m = statistics.median(shots); mid = [x for x in shots if 0.5 * m <= x <= 2 * m]; sure = "sure" if cuts >= 10 and len(mid) >= 0.6 * len(shots) else "perhaps" if cuts >= 3 else "unsure"
        out.append({"key": "shotSec", "value": round(m, 1), "sure": sure})
    pace = [len(v["words"]) / (v["words"][-1]["until"] - v["words"][0]["at"]) * 60 for v in xs if len(v.get("words") or []) >= 20]
    if pace: out.append({"key": "wordsPerMinute", "value": round(statistics.mean(pace)), "sure": "sure" if len(pace) >= 2 else "perhaps"})
    lk = [v["look"] for v in xs if v.get("look")]
    if lk:
        y, s = statistics.mean(x["light"] for x in lk), statistics.mean(x["colour"] for x in lk); apart = max(abs(x["light"] - y) for x in lk)
        out += [{"key": "light", "value": max(-100, min(100, round((y - 115) / 1.2))), "sure": "sure" if len(lk) >= 3 and apart < 15 else "perhaps"}, {"key": "colour", "value": max(-100, min(100, round((s - 40) * 1.5))), "sure": "perhaps"}]
    q = [sum(b - a for a, b in v.get("quiet") or []) / v["sec"] for v in xs if not v.get("silent")]
    if q: out.append({"key": "quietShare", "value": round(statistics.mean(q) * 100), "sure": "sure" if len(q) >= 3 else "perhaps"})
    return out


class LearnIn(BaseModel): urls: list[str] = Field(min_length=3, max_length=5)


@router.post("/studio/styles/learn")
def learn(b: LearnIn, u: M.User = Depends(write_limit("upload_init")), db: Session = Depends(get_db)):
    """Only numbers are taken from the films (how long a picture stays, how bright): none of their pictures, sounds or words are kept in a style."""
    _on(db, u, "styles"); f = _files(db, u, b.urls)
    if any(m.kind != "video" for m in f.values()): raise HTTPException(400, "Choose videos")
    have = _found(db, u, f); return {"waiting": [x for x in f if x not in have], "found": learnt(list(have.values())) if len(have) == len(f) else []}


def erase(db: Session, uid: str) -> None:
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS, literal_column("(kv.value ->> 'owner')", String) == uid)): db.delete(r)
    for ns in (STYLES, BRAND):
        if r := db.get(M.KV, (ns, uid)): db.delete(r)
