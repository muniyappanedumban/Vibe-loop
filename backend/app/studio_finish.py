"""Finishing a Studio film, three parts (owner 28 Dec, from the owner's own video pipeline as reference only; all OFF, admin + per-person):
  studioCutSounds  a short own sound (pop, whoosh or ding) on every cut of the film, made by the engine itself, no file needed.
  studioEndCard    a closing card of three seconds: the person's name, one line of their own and the LoopVib mark.
  studioAllShapes  one film made in the other shapes too (9:16, 4:5, 1:1, 16:9) in one go: one job for each shape.
  studioAllLangs   the same film in other languages in one go (up to six): one job for each language; its captions are translated by our own
                   translation place, and when a voice for that language is installed and Words to voice is on for the person, the translated
                   captions are read aloud in place of the recorded voice. Else the voice stays as filmed and the film says so in its checks.
The editor sends the wishes with /studio/projects/{id}/render (studio_project.RenderIn); the worker (studio_render.run) draws and mixes them."""
from pydantic import BaseModel, Field
from .config_resolver import BASE
from .feature_registry import META

SW = ("studioCutSounds", "studioEndCard", "studioAllShapes", "studioAllLangs")
for _k in SW: BASE["features"].setdefault(_k, False); META[_k] = ("glow", "vibeloop7", "low", [])
SOUNDS = ("pop", "whoosh", "ding"); CARD_SEC = 3.0; CARD_URL = "/media/endcard.png"      # the card is drawn into the job's own folder; the url only names it inside the project
SHAPES = ("9:16", "16:9", "1:1", "4:5"); LANGS_MOST = 6; SAID_URL = "/media/said-{lang}-{n}.wav"      # a read-aloud caption lives in the job's own folder; the url only names it inside the copy


class EndCardIn(BaseModel):
    name: str = Field(default="", max_length=40); line: str = Field(default="", max_length=80)


def wanted(db, u, b) -> dict:
    """What of the three the person asked for AND is switched on for them. Anything switched off is left out without a word: the film is still made."""
    from .realtime import feature
    from .studio_project import parts
    pt = parts(db, u, b.side); out: dict = {}      # the part may be hidden by the person for themselves, or by staff for an app or everyone
    if b.cutSound in SOUNDS and pt["cutSounds"] and feature(db, u, "studioCutSounds") is True: out["cutSound"] = b.cutSound
    if b.endCard is not None and pt["endCard"] and feature(db, u, "studioEndCard") is True: out["endCard"] = {"name": b.endCard.name.strip()[:40], "line": b.endCard.line.strip()[:80]}
    if b.shapes and pt["allShapes"] and feature(db, u, "studioAllShapes") is True: out["shapes"] = [s for s in dict.fromkeys(b.shapes) if s in SHAPES]
    if b.langs and pt["allLangs"] and feature(db, u, "studioAllLangs") is True: out["langs"] = list(dict.fromkeys(b.langs))[:LANGS_MOST]
    return out


def voice_ok(db, owner) -> tuple[bool, float]:
    """Whether a language copy may be read aloud for this person (Words to voice on, their own AI not stopped), and the pause between sentences."""
    from . import avatar_use as U
    from .ai_stop import own_off
    from .realtime import feature
    gap = U.value(db, owner, "voiceGap")
    return feature(db, owner, "studioVoice") is True and not own_off(owner), (35 if gap is None else gap) / 100


def in_language(p, lang: str, voice: tuple[bool, float], tmp: str, held: dict, stop=lambda: None) -> tuple:
    """A copy of the project in this language (studioAllLangs). Every caption is translated by our own translation place; word times and the
    second line are dropped (they belong to the old words). With a voice for the language here and Words to voice on, each caption is read
    aloud at its own time on a new voice track and the recorded voice tracks are left out; else the voice stays as filmed.
    -> (project, what the checks say). Files are written into tmp and named in held, so the render finds them like any other file."""
    import os, wave
    from fastapi import HTTPException
    from . import studio_voice as SV
    from .local_ai import translate_text
    from .studio_jobs import CantMake
    from .studio_project import items
    from .video_edit import Item, Track
    p = p.model_copy(deep=True); caps = sorted(items(p, "captions"), key=lambda i: i.at)
    for i in caps:
        x = i.model_extra or {}
        if not (text := " ".join(str(x.get("text") or "").split())): continue
        stop()
        try: said = translate_text(text, lang)["text"].strip()
        except HTTPException as e: raise CantMake(f"{str(e.detail).rstrip('.')}.")
        x["text"] = said[:300] or text; x.pop("alt", None); x.pop("words", None)
    vid = SV.for_lang(lang) if voice[0] else None
    if not vid or not any((i.model_extra or {}).get("text") for i in caps): return p, f"Captions in {lang}; the voice is as filmed"
    rows = []
    for n, i in enumerate(caps):
        if not (text := (i.model_extra or {}).get("text")): continue
        stop(); f = os.path.join(tmp, f"said-{n}.wav"); SV.voice_file([{"voice": vid, "text": text}], voice[1], f, stop)
        with wave.open(f) as w: sec = w.getnframes() / w.getframerate()
        url = SAID_URL.format(lang=lang, n=n); held[url] = f
        rows.append(Item(id=f"said{n}", at=i.at, until=max(i.at + 0.1, min(i.at + sec, caps[n + 1].at if n + 1 < len(caps) else i.at + sec)), src=url))
    for t in p.tracks:
        if t.kind == "voice": t.hidden = True
    p.tracks.append(Track(id="said", kind="voice", items=rows))
    return p, f"Captions and voice in {lang}"


def cut_sound_args(kind: str, out: str) -> list[str]:
    """ffmpeg arguments that make the sound from nothing: a short tone or a breath of noise, faded so that it never clicks."""
    f = {"pop": "sine=frequency=520:duration=0.12,afade=t=out:st=0.02:d=0.1",
         "whoosh": "anoisesrc=d=0.3:c=pink:a=0.5,lowpass=f=1800,afade=t=in:d=0.08,afade=t=out:st=0.12:d=0.18",
         "ding": "sine=frequency=1320:duration=0.45,afade=t=out:st=0.03:d=0.42"}[kind]
    return ["-f", "lavfi", "-i", f, "-ar", "48000", "-ac", "2", out]


def cut_sounds(p, path: str) -> list[dict]:
    """One sound at the start of every clip but the first: the same rows the mixer takes for the SFX track (studio_render.run sounds)."""
    from .studio_project import starts_of
    starts, total = starts_of(p); sec = 0.5
    return [{"path": path, "at": at, "until": min(total, at + sec), "from": 0.0, "gain": -10.0, "duck": False, "again": False, "in": 0.0, "out": 0.0} for at in starts[1:] if at < total]


def card_for(params: dict, owner) -> dict | None:
    """The card's words: the name given, else the account's; without a name or a line there is still a card with the mark alone."""
    ec = params.get("endCard")
    if not isinstance(ec, dict): return None
    name = (ec.get("name") or "").strip() or (getattr(owner, "display_name", None) or getattr(owner, "name", None) or getattr(owner, "handle", "") or "").strip()
    return {"name": name[:40], "line": (ec.get("line") or "").strip()[:80]}


def card_clip():
    from .studio_project import Clip
    return Clip(url=CARD_URL, kind="photo", end=CARD_SEC)


def _font(text: str, px: int):
    from PIL import ImageFont
    from .timeline_render import font_for
    f = font_for(text)
    return ImageFont.truetype(f, px) if f else ImageFont.load_default()


def draw_card(card: dict, W: int, H: int, to: str) -> str:
    """The closing card as a picture of the film's size: a quiet dark ground, the name, the line, the mark at the foot. Returns the file's path."""
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (W, H), (14, 12, 30)); d = ImageDraw.Draw(im)
    for y in range(H):      # a soft light from the top, no picture of anybody
        k = y / max(1, H - 1); d.line([(0, y), (W, y)], fill=(int(14 + 28 * (1 - k)), int(12 + 18 * (1 - k)), int(30 + 46 * (1 - k))))
    def put(text: str, px: int, y: int, colour) -> int:
        if not text: return y
        f = _font(text, px); words = text.split(); lines: list[str] = []; cur = ""
        for w in words:
            t = (cur + " " + w).strip()
            if d.textlength(t, font=f) <= W * 0.84 or not cur: cur = t
            else: lines.append(cur); cur = w
        if cur: lines.append(cur)
        for ln in lines[:4]:
            d.text(((W - d.textlength(ln, font=f)) / 2, y), ln, font=f, fill=colour); y += int(px * 1.25)
        return y
    big = max(28, W // 11); y = int(H * 0.36)
    y = put(card.get("name") or "", big, y, (255, 255, 255))
    put(card.get("line") or "", max(18, W // 20), y + big // 3, (222, 220, 240))
    mark = "LoopVib"; f = _font(mark, max(16, W // 22)); d.text(((W - d.textlength(mark, font=f)) / 2, int(H * 0.86)), mark, font=f, fill=(255, 214, 10))
    im.save(to); return to
