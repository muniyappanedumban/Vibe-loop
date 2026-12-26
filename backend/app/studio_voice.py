"""Words to voice for Studio (features.studioVoice, OFF): the free voices that are installed on our own server (local_ai.py: PIPER_BIN and PIPER_VOICES) read a text aloud, sentence by sentence, so the captions know their times.
A voice is a file <language>.onnx or <language>-<name>.onnx. No voice here: the tool is not offered, and captions still work (quiet). Never anybody's real voice: these are our own voices, and what they say always carries the label "Made voice".
  voice_file(parts, gap, out)   the work itself, without a database: Studio jobs and RAJI Studio (rji_studio.py) both use it
  speak(job)                    the Studio job "tts" (studio_jobs.py)"""
import os, re, secrets, shutil, subprocess, tempfile, wave
from . import local_ai

NO_VOICE = "There is no voice for this language here yet. Captions still work."
MOST = 240      # letters in one sentence read in one go


def voices() -> list[dict]:
    d = os.environ.get("PIPER_VOICES") or ""
    if not (local_ai.piper_bin() and d and os.path.isdir(d)): return []
    out = [(m[1], m[2], f[:-5]) for f in os.listdir(d) if (m := re.fullmatch(r"([a-z]{2,3})(?:-([A-Za-z0-9]{1,20}))?\.onnx", f)) and m[1] in local_ai.CODES]
    return [{"id": i, "lang": l, "name": n or ""} for l, n, i in sorted(out, key=lambda x: (local_ai.CODES.index(x[0]), x[1] or ""))]


def path_of(voice: str) -> str | None: return os.path.join(os.environ["PIPER_VOICES"], voice + ".onnx") if any(v["id"] == voice for v in voices()) else None
def for_lang(lang: str) -> str | None: return next((v["id"] for v in voices() if v["lang"] == lang), None)


def cut(text: str) -> list[str]:
    """Sentences, none longer than one go: first at the full stops of every script, then at commas, then between words."""
    out = []
    for s in re.split(r"(?<=[.!?।॥؟۔])\s+|\n+", text):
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


def voice_file(parts: list[dict], gap: float, out: str, stop=lambda: None) -> dict:
    """parts: [{voice, text}] in order -> {sec, lines: [{at, until, text, turn}]}, and the sound as one wav at `out`. stop() is asked before each sentence and may raise."""
    import numpy as np
    exe, pieces, lines, rate, at = local_ai.piper_bin(), [], [], None, 0.0
    if not exe: raise RuntimeError(NO_VOICE)
    with tempfile.TemporaryDirectory(prefix="voice-") as tmp:
        for t, p in enumerate(parts):
            if not (model := path_of(p["voice"])): raise RuntimeError(NO_VOICE)
            for s in cut(p["text"]):
                stop(); f = os.path.join(tmp, "s.wav"); subprocess.run([exe, "--model", model, "--output_file", f], input=s, text=True, check=True, timeout=60, capture_output=True)
                with wave.open(f) as w:
                    if w.getsampwidth() != 2: raise RuntimeError("the voice gave another kind of sound")
                    x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)[::w.getnchannels()]; r = w.getframerate()
                rate = rate or r
                if r != rate: x = np.interp(np.arange(round(len(x) * rate / r)) * r / rate, np.arange(len(x)), x).astype(np.int16)      # two voices, one film
                if pieces: q = np.zeros(round(gap * rate), dtype=np.int16); pieces.append(q); at += len(q) / rate
                n = len(x) / rate; pieces.append(x); lines.append({"at": round(at, 2), "until": round(at + n, 2), "text": s, "turn": t}); at += n
    if not lines: raise RuntimeError("no words")
    with wave.open(out, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
        for x in pieces: w.writeframes(x.tobytes())
    return {"sec": round(at, 2), "lines": lines}


def speak(job: dict) -> dict:
    """The Studio job: reads it, keeps the sound as the person's own file, marked as a made voice."""
    from . import avatar_use as U, models as M, studio_ffmpeg as SF
    from .ai_stop import stopped
    from .db import SessionLocal
    from .render import media_dir
    from .studio_jobs import CantMake, EngineWaiting
    p = job.get("params") or {}; parts = p.get("turns") or [{"voice": p.get("lang") or "", "text": p.get("text") or ""}]; fmt = p.get("format") or "wav"
    if not all(path_of(x["voice"]) for x in parts): raise CantMake(NO_VOICE)
    def stop():
        with SessionLocal() as db:
            if stopped(db): raise EngineWaiting()
    with SessionLocal() as db: gap = U.value(db, db.get(M.User, job["owner"]), "voiceGap")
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
