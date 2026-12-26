"""Words to voice for Studio (features.studioVoice, OFF): the free voices that are installed on our own server (local_ai.py: PIPER_BIN and PIPER_VOICES) read a text aloud, sentence by sentence, so the captions know their times.
A voice is a file <language>.onnx or <language>-<name>.onnx. No voice here: the tool is not offered, and captions still work (quiet). Never anybody's real voice: these are our own voices, and what they say always carries the label "Made voice".
  voice_file(parts, gap, out)   the work itself, without a database: Studio jobs and RAJI Studio (rji_studio.py) both use it
  speak(job)                    the Studio job "tts" (studio_jobs.py)"""
import os, re, secrets, shutil, subprocess, tempfile, wave
from . import local_ai

NO_VOICE = "There is no voice for this language here yet. Captions still work."
MOST = 240      # letters in one sentence read in one go
EACH, PIECES, TIME = 20, 60, 180      # up to 20 sentences are read one by one, so their times are exact; more are put together to about MOST letters, 60 goes at most, 180 seconds for all of it
LONG = "This text takes too long to read aloud. Make it shorter or split it."
SHORT = frozenset("rs dr mr mrs ms no nos st prof smt sri shri vs रु रू डॉ प्रो ரூ திரு திருமதி டாக்டர்".split())      # a full stop after these ends no sentence; the phone has the same list (lib/people.ts)


def voices() -> list[dict]:
    d = os.environ.get("PIPER_VOICES") or ""
    if not (local_ai.piper_bin() and d and os.path.isdir(d)): return []
    out = [(m[1], m[2], f[:-5]) for f in os.listdir(d) if (m := re.fullmatch(r"([a-z]{2,3})(?:-([A-Za-z0-9]{1,20}))?\.onnx", f)) and m[1] in local_ai.CODES and local_ai.allowed(os.path.join(d, f))]
    return [{"id": i, "lang": l, "name": n or ""} for l, n, i in sorted(out, key=lambda x: (local_ai.CODES.index(x[0]), x[1] or ""))]


def path_of(voice: str) -> str | None: return os.path.join(os.environ["PIPER_VOICES"], voice + ".onnx") if any(v["id"] == voice for v in voices()) else None
def for_lang(lang: str) -> str | None: return next((v["id"] for v in voices() if v["lang"] == lang), None)


def _ends(text: str) -> list[str]:
    """Where a sentence ends. Not after "Rs.", "Dr." or one capital letter, and not before a small letter: a price or a name stays in one breath."""
    out = []
    for line in re.split(r"\n+", text):
        a = 0
        for m in re.finditer(r"[.!?।॥؟۔]\s+", line):
            if m[0][0] == ".":
                w = re.split(r"\s", line[a:m.start()])[-1].lstrip("(\"'“‘")
                if w.lower() in SHORT or re.fullmatch(r"[A-Z]", w) or re.match(r"[a-z]", line[m.end():]): continue
            out.append(line[a:m.start() + 1]); a = m.end()
        out.append(line[a:])
    return out


def cut(text: str) -> list[str]:
    """Sentences, none longer than one go: first at the full stops of every script, then at commas, then between words. The same as the phone's (lib/people.ts sentences; both read tests/voice_sentences.json)."""
    out = []
    for s in _ends(text):
        s = " ".join(s.split())
        while len(s) > MOST:
            k = max(s.rfind(c, 40, MOST) for c in (", ", "; ", "، ")); k = k + 1 if k > 0 else s.rfind(" ", 1, MOST)
            if k <= 0: k = MOST
            out.append(s[:k].strip()); s = s[k:].strip()
        if s: out.append(s)
    return out


def quiet(text: str, at: float = 0.0) -> list[dict]:
    """Captions for a text nobody reads aloud: as long as one needs to read them. The phone counts the same way (lib/people.ts quietLines)."""
    out = []
    for s in cut(text): n = round(max(1.6, 0.38 * len(s.split())), 2); out.append({"at": round(at, 2), "until": round(at + n, 2), "text": s}); at += n
    return out


def goes(texts: list[str]) -> list[list[list[str]]]:
    """For each text what is read in one go, each a list of its captions. The voice starts anew for every go: many short sentences go together."""
    per = [cut(t) for t in texts]
    if sum(map(len, per)) <= EACH: return [[[s] for s in p] for p in per]
    out = []
    for p in per:
        g: list[list[str]] = []
        for s in p:
            if g and len(aloud(g[-1])) + 2 + len(s) <= MOST:
                if len(g[-1][-1]) + len(s) < 40: g[-1][-1] += " " + s      # no caption for a single letter
                else: g[-1].append(s)
            else: g.append([s])
        out.append(g)
    return out


def aloud(g: list[str]) -> str: return " ".join(s if s[-1] in ".!?।॥؟۔,;" else s + "," for s in g[:-1]) + (" " if len(g) > 1 else "") + g[-1]
def too_long(texts: list[str]) -> bool: return sum(map(len, goes(texts))) > PIECES


def voice_file(parts: list[dict], gap: float, out: str, stop=lambda: None, most: float | None = None) -> dict:
    """parts: [{voice, text}] in order -> {sec, lines: [{at, until, text, turn}]}, and the sound as one wav at `out`. stop() is asked before each go and may raise. most: seconds; longer is not read to its end. A text that takes too long is refused, so nobody else waits for it."""
    import time
    import numpy as np
    from .studio_jobs import CantMake
    exe, pieces, lines, rate, at = local_ai.piper_bin(), [], [], None, 0.0
    if not exe: raise RuntimeError(NO_VOICE)
    todo = goes([p["text"] for p in parts]); end = time.monotonic() + TIME
    if sum(map(len, todo)) > PIECES: raise CantMake(LONG)
    with tempfile.TemporaryDirectory(prefix="voice-") as tmp:
        for t, p in enumerate(parts):
            if not (model := path_of(p["voice"])): raise RuntimeError(NO_VOICE)
            for g in todo[t]:
                stop(); f = os.path.join(tmp, "s.wav"); left = end - time.monotonic()
                if left <= 1: raise CantMake(LONG)
                try: subprocess.run([exe, "--model", model, "--output_file", f], input=aloud(g), text=True, check=True, timeout=min(60, left), capture_output=True)
                except subprocess.TimeoutExpired: raise CantMake(LONG) from None
                with wave.open(f) as w:
                    if w.getsampwidth() != 2: raise RuntimeError("the voice gave another kind of sound")
                    x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)[::w.getnchannels()]; r = w.getframerate()
                rate = rate or r
                if r != rate: x = np.interp(np.arange(round(len(x) * rate / r)) * r / rate, np.arange(len(x)), x).astype(np.int16)      # two voices, one film
                if pieces: q = np.zeros(round(gap * rate), dtype=np.int16); pieces.append(q); at += len(q) / rate
                n = len(x) / rate; pieces.append(x); all_ = sum(map(len, g))
                for s in g: k = n * len(s) / all_; lines.append({"at": round(at, 2), "until": round(at + k, 2), "text": s, "turn": t}); at += k      # read together: each caption gets its share by its letters
                if most and at > most: raise CantMake("This text is too long for one clip")
    if not lines: raise RuntimeError("no words")
    with wave.open(out, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
        for x in pieces: w.writeframes(x.tobytes())
    return {"sec": round(at, 2), "lines": lines}


def speak(job: dict) -> dict:
    """The Studio job: reads it, keeps the sound as the person's own file, marked as a made voice."""
    from . import avatar_use as U, models as M, studio_ffmpeg as SF
    from .ai_stop import OWN, now_stopped, own_off
    from .db import SessionLocal
    from .render import media_dir
    from .studio_jobs import CantMake, EngineWaiting
    p = job.get("params") or {}; parts = p.get("turns") or [{"voice": p.get("lang") or "", "text": p.get("text") or ""}]; fmt = p.get("format") or "wav"
    if not all(path_of(x["voice"]) for x in parts): raise CantMake(NO_VOICE)
    def stop():
        if now_stopped(): raise EngineWaiting()
    with SessionLocal() as db:
        from .realtime import feature
        owner = db.get(M.User, job["owner"])
        if owner is None or feature(db, owner, "studioVoice") is not True: raise CantMake("Words to voice is switched off just now.")      # asked again: it may have waited
        if own_off(owner): raise CantMake(OWN + ".")
        gap = U.value(db, owner, "voiceGap")
    mid = secrets.token_hex(12); enc, mime, ext = SF.AUDIO[fmt]
    with tempfile.TemporaryDirectory() as tmp:
        raw = made = os.path.join(tmp, "v.wav"); got = voice_file(parts, (35 if gap is None else gap) / 100, raw, stop)
        if fmt != "wav":
            b = SF.binary()
            if not b: raise EngineWaiting()
            made = os.path.join(tmp, f"v.{ext}"); subprocess.run([b, "-hide_banner", "-nostdin", "-y", *SF.ONLY, "-i", raw, "-map_metadata", "-1", "-c:a", enc, "-b:a", f"{int(p.get('bitrate') or 128)}k", *(["-strict", "-2", "-ac", "2"] if enc == "vorbis" else []), made], capture_output=True, timeout=SF.TIMEOUT, check=True)
        final = os.path.join(media_dir(), f"{mid}.{ext}"); shutil.move(made, final)
    lines = got["lines"] if p.get("turns") else [{k: v for k, v in x.items() if k != "turn"} for x in got["lines"]]
    return {**SF._keep(job, final, mid, ext, mime, "audio", (U.VOICE,)), "sec": got["sec"], "lines": lines}
