"""RAJI Studio engines (owner 12 Dec: approved the CPU set — OpenVoice-class voice clone + Wav2Lip-class lip-sync).

Honest and zero-cost. This module does NOT ship any model. It wraps a wrapper script the OWNER installs on the server
and registers in admin (KV "studio" → engines.{voiceClone,lipSync} = {"bin": <path>, "model": <path>}). An engine counts as
present only when both its files exist on disk; otherwise everything here returns None / raises "engine_waiting", and the
caller falls back to the honest Piper + slow-zoom clip. Nothing is faked: no clone and no lip-sync happens without the real
binary and weights the owner put there. Suggested install (server, CPU): OpenVoice v2 (~1 GB) for voiceClone.
Lips: no program may be used today (LICENCES below). The admin cannot turn either switch on until usable() is true for it."""
import os
import subprocess

NAMES = ("voiceClone", "lipSync", "textToVideo", "textToImage", "people3d")      # people3d: the staff's 3D workshop, its own rules in people3d.py. textToImage: the admin's OFF switch only; no route makes a picture until an engine is installed and tested
# The licence of each program, read at its own page on 26 Dec 2026. business: may a business use it? Only True lets the switch be on or the program run; None = not settled, so no.
LICENCES = {
    "voiceClone": {"program": "OpenVoice v2 with MeloTTS, by MyShell", "licence": "MIT", "business": True, "source": "github.com/myshell-ai/OpenVoice, huggingface.co/myshell-ai/OpenVoiceV2, github.com/myshell-ai/MeloTTS",
                   "note": "The makers write: free for commercial use. Keep their copyright note with the files.", "instead": ""},
    "lipSync": {"program": "Wav2Lip", "licence": "No open licence: personal and research use only", "business": False, "source": "github.com/Rudrabha/Wav2Lip",
                "note": "The makers write: any form of commercial use is strictly prohibited, because the files were trained on the LRS2 films. The switch stays off and nothing is installed.",
                "instead": "Today: the slow zoom with subtitles, or a drawn person whose mouth follows the loudness of the voice. Could be asked for later: MuseTalk 1.5 (github.com/TMElyralab/MuseTalk): code MIT, its makers allow business use, "
                           "but they send you to the owners of the HDTF films, and the face files it needs have terms of their own. SadTalker is Apache 2.0 now, but also needs face files of others. Neither may be used before those terms are read."},
}

def may_use(name: str) -> bool:
    """A program without a line here (the staff's own choice of program) is judged by its own rules, not by this list."""
    return name not in LICENCES or LICENCES[name]["business"] is True


# Reading voices (Piper): the data set each was made from, as its own MODEL_CARD at huggingface.co/rhasspy/piper-voices says (read 26 Dec 2026). The name is "dataset" in the voice's .onnx.json,
# or "dataset-quality" where one quality has another origin. False: business use forbidden. None: not settled. Both are refused, as is a name that is not here.
_NC, _SA, _BY, _PD, _CC0, _OPEN = ("CC BY-NC-SA 4.0", False), ("CC BY-SA 4.0", True), ("CC BY 4.0", True), ("Public domain", True), ("CC0", True), ("Its page is not clear", None)
_RYAN = ("Made from a voice for research only (CC BY-NC-SA 4.0)", False)
VOICES = {"google": _SA, "northern_english_male": _SA, "southern_english_female": _SA, "alba": _BY, "aru": _BY, "vctk": _BY, "hifi_tts_92": _BY, "libritts": _BY, "padmavathi": _BY, "venkatesh": _BY, "cori": ("Public domain or CC BY 4.0", True),
          "bryce": _PD, "john": _PD, "kristin": _PD, "ljspeech": _PD, "norman": _PD, "joe": _CC0, "kathleen": _CC0, "mike": _CC0, "reza_ibrahim": _CC0, "chitwan": _CC0, "sam": ("Apache 2.0", True), "aegis_female": ("MIT", True), "fasih": ("MIT", True),
          "jenny_dioco": ("Its own: business use allowed, call the voice \"Jenny (Dioco)\"", True),
          "pratham": _NC, "priyamvada": _NC, "semaine": _NC, "hfc_female": _NC, "hfc_male": _NC, "ryan": _NC, "l2arctic": ("CC BY-NC 4.0", False), "alan": ("All rights reserved", False), "lessac": ("Research licence", False),
          "southern_english_female-low": _RYAN, "kathleen-low": _RYAN, "amy-low": _RYAN, "libritts_r": ("CC BY 4.0, but made from a voice with a research licence", None),
          "meera": _OPEN, "arjun": _OPEN, "amy": _OPEN, "danny": _OPEN, "kusal": _OPEN, "arctic": ("Seven speakers free, eleven not clear", None), "rohan": ("IIT Madras, its paper could not be opened", None), "maya": ("IIT Madras, its paper could not be opened", None)}

def voice_facts(path: str) -> dict:
    """What we know of one voice file: {set, licence, business, used, says}. Without a readable .onnx.json only the file's own name can speak against it; staff are told."""
    import json, re
    name = kind = ""
    try:
        with open(path + ".json", encoding="utf-8") as f: d = json.load(f)
        name = str(d.get("dataset") or "").strip().lower(); kind = str((d.get("audio") or {}).get("quality") or "").strip().lower()
    except (OSError, ValueError, AttributeError): pass
    if not name:
        bad = next((w for w in re.split(r"[^a-z0-9_]+", os.path.basename(path).lower()) if w in VOICES and VOICES[w][1] is not True), None)
        if not bad: return {"set": "", "licence": "", "business": None, "used": True, "says": f"{os.path.basename(path)}.json is missing or does not name its data set, so nobody can tell whose voice this is. Put it beside the voice."}
        name = bad
    lic, ok = VOICES.get(f"{name}-{kind}") or VOICES.get(name) or ("Not on our list", None)
    return {"set": name, "licence": lic, "business": ok, "used": ok is True, "says": "" if ok else "Refused: its licence forbids business use." if ok is False else "Refused until its licence is read and allows business use."}

_TIMEOUT = 600          # a CPU render is slow; cap it so a stuck engine can't hold the loop forever


def _cfg(cfg: dict, name: str) -> dict | None:
    e = (cfg.get("engines") or {}).get(name) or {}
    return e if isinstance(e, dict) and e.get("bin") and e.get("model") else None


def allowed_path(p: str) -> bool:
    """Audit 12 Dec: an engine is a program the server runs, so it may only live in the owner's engines folder (RJI_ENGINES_DIR, set at deploy).
    In production nothing runs without that folder; on a developer's machine without it any path is accepted, as before."""
    root = os.environ.get("RJI_ENGINES_DIR", "").strip()
    if not root:
        from .config import ENV
        return ENV != "prod"
    root = os.path.realpath(root); real = os.path.realpath(p or "")
    return real == root or real.startswith(root + os.sep)


def present(cfg: dict, name: str) -> bool:
    """True only when the owner-installed binary AND its weights are both really on disk, inside the engines folder."""
    e = _cfg(cfg, name)
    return bool(e) and allowed_path(e["bin"]) and allowed_path(e["model"]) and os.path.isfile(e["bin"]) and os.path.exists(e["model"])


def usable(cfg: dict, name: str) -> bool:
    """On disk, and its licence allows it."""
    return may_use(name) and present(cfg, name)


def _run(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True, timeout=_TIMEOUT, capture_output=True)


def clone_voice(cfg: dict, sample_path: str, text: str, lang: str, out_wav: str) -> str:
    """Speak `text` in the person's own sampled voice. Raises engine_waiting if the engine isn't really installed."""
    e = _cfg(cfg, "voiceClone")
    if not usable(cfg, "voiceClone"): raise RuntimeError("engine_waiting: no voice-clone engine installed")
    _run([e["bin"], "--model", e["model"], "--ref", sample_path, "--text", text, "--lang", lang, "--out", out_wav])
    if not os.path.exists(out_wav) or os.path.getsize(out_wav) == 0: raise RuntimeError("engine_waiting: voice-clone engine produced nothing")
    return out_wav


def lipsync(cfg: dict, photo: str, wav: str, out_mp4: str) -> str:
    """Lip-sync the person's photo to `wav`. Raises engine_waiting if the engine isn't really installed."""
    e = _cfg(cfg, "lipSync")
    if not usable(cfg, "lipSync"): raise RuntimeError("engine_waiting: no lip-sync engine installed")
    _run([e["bin"], "--model", e["model"], "--face", photo, "--audio", wav, "--out", out_mp4])
    if not os.path.exists(out_mp4) or os.path.getsize(out_mp4) == 0: raise RuntimeError("engine_waiting: lip-sync engine produced nothing")
    return out_mp4


def text_video(cfg: dict, prompt: str, sec: int, out_mp4: str) -> str:
    """A short clip from a text prompt (owner 13 Dec: built OFF, CPU by default, GPU by config). Raises engine_waiting if no engine is really installed."""
    e = _cfg(cfg, "textToVideo")
    if not present(cfg, "textToVideo"): raise RuntimeError("engine_waiting: no text-to-video engine installed")
    _run([e["bin"], "--model", e["model"], "--prompt", prompt, "--seconds", str(int(sec)), "--device", "gpu" if cfg.get("device") == "gpu" else "cpu", "--out", out_mp4])
    if not os.path.exists(out_mp4) or os.path.getsize(out_mp4) == 0: raise RuntimeError("engine_waiting: text-to-video engine produced nothing")
    return out_mp4
