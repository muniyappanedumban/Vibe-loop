"""RJI AI Studio engines (owner 12 Dec: approved the CPU set — OpenVoice-class voice clone + Wav2Lip-class lip-sync).

Honest and zero-cost. This module does NOT ship any model. It wraps a wrapper script the OWNER installs on the server
and registers in admin (KV "studio" → engines.{voiceClone,lipSync} = {"bin": <path>, "model": <path>}). An engine counts as
present only when both its files exist on disk; otherwise everything here returns None / raises "engine_waiting", and the
caller falls back to the honest Piper + slow-zoom clip. Nothing is faked: no clone and no lip-sync happens without the real
binary and weights the owner put there. Suggested installs (server, CPU): OpenVoice v2 (~1 GB) for voiceClone, Wav2Lip
(~0.5 GB) for lipSync. The admin cannot turn either switch on until present() is true for it."""
import os
import subprocess

NAMES = ("voiceClone", "lipSync")
_TIMEOUT = 600          # a CPU render is slow; cap it so a stuck engine can't hold the loop forever


def _cfg(cfg: dict, name: str) -> dict | None:
    e = (cfg.get("engines") or {}).get(name) or {}
    return e if isinstance(e, dict) and e.get("bin") and e.get("model") else None


def present(cfg: dict, name: str) -> bool:
    """True only when the owner-installed binary AND its weights are both really on disk."""
    e = _cfg(cfg, name)
    return bool(e) and os.path.isfile(e["bin"]) and os.path.exists(e["model"])


def _run(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True, timeout=_TIMEOUT, capture_output=True)


def clone_voice(cfg: dict, sample_path: str, text: str, lang: str, out_wav: str) -> str:
    """Speak `text` in the person's own sampled voice. Raises engine_waiting if the engine isn't really installed."""
    e = _cfg(cfg, "voiceClone")
    if not present(cfg, "voiceClone"): raise RuntimeError("engine_waiting: no voice-clone engine installed")
    _run([e["bin"], "--model", e["model"], "--ref", sample_path, "--text", text, "--lang", lang, "--out", out_wav])
    if not os.path.exists(out_wav) or os.path.getsize(out_wav) == 0: raise RuntimeError("engine_waiting: voice-clone engine produced nothing")
    return out_wav


def lipsync(cfg: dict, photo: str, wav: str, out_mp4: str) -> str:
    """Lip-sync the person's photo to `wav`. Raises engine_waiting if the engine isn't really installed."""
    e = _cfg(cfg, "lipSync")
    if not present(cfg, "lipSync"): raise RuntimeError("engine_waiting: no lip-sync engine installed")
    _run([e["bin"], "--model", e["model"], "--face", photo, "--audio", wav, "--out", out_mp4])
    if not os.path.exists(out_mp4) or os.path.getsize(out_mp4) == 0: raise RuntimeError("engine_waiting: lip-sync engine produced nothing")
    return out_mp4
