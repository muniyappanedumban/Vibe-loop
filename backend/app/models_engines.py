"""Models and engines (owner 27 Dec): one admin page that shows every free model and program the platform can use, whether its
files are on this server, which switch opens it and who may use it. Read-only: nothing is fetched, installed or paid for here.
GET /admin/models-engines (config.read). Every row is free (open licence or LoopVib's own work); a paid model never gets a row.
The checks come from the modules that use the files: rji_models (talking models, Ollama), rji_models.others (speech, search),
captions (whisper), render (ffmpeg), rji_avatar (voice, lips, 3D workshop), magic_edit (picture tools without a free engine)."""
import os
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .perms import perm

router = APIRouter(tags=["models-engines"])
READ = perm("config.read")
PAGES = {"talk": "rjiModels", "studio": "studioadmin", "captions": "studioadmin", "search": "search", "render": "studioadmin", "magic": "studioadmin", "phone": "rjiModels", "camera": "switchdesk", "indian": "switchdesk", "voices": "switchdesk"}
# files the owner keeps on the Mac (.coord/MODELS_INVENTORY.md); copying them to the server is the release step, never done from here
INVENTORY = [
    {"id": "whisper-small", "name": "Whisper small (speech to words)", "job": "Auto captions of a film", "licence": "MIT", "source": "huggingface.co/ggerganov/whisper.cpp", "group": "captions", "switch": "autoCaptions", "place": "server"},
    {"id": "qwen2.5-1.5b-q4", "name": "Qwen 2.5 1.5B (phone file)", "job": "RAJI answers on the phone without the server", "licence": "Apache-2.0", "source": "huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF", "group": "phone", "switch": "rji", "place": "phone"},
    {"id": "selfie-segmenter", "name": "Person cut-out (phone)", "job": "Blur or change the background on calls and photos", "licence": "Apache-2.0", "source": "mediapipe selfie_segmenter", "group": "phone", "switch": "callBackground", "place": "phone"},
    {"id": "ffmpeg-lgpl", "name": "FFmpeg (LGPL build)", "job": "Cuts, joins and shrinks video and sound", "licence": "LGPL-2.1-or-later", "source": "ffmpeg.org", "group": "render", "switch": "videoRender", "place": "server"},
]


def _row(**r) -> dict:
    r.setdefault("free", True); r.setdefault("place", "server"); r.setdefault("page", PAGES.get(r.get("group", ""), "rjiModels")); return r


def rows(db: Session) -> list[dict]:
    from . import captions, magic_edit, people3d, rji_avatar, rji_models, rji_studio
    from .render import FFMPEG
    out = []
    cfg = rji_models.config(db); have = rji_models.installed(cfg); picked = rji_models.chosen(cfg)
    for k, m in rji_models.MODELS.items():
        if m.get("business") is not True: continue          # research-only licences never get a row: nothing of theirs is installed or asked
        here = have is not None and k in have
        out.append(_row(id=k, name=k, job="RAJI talks and drafts", licence=m.get("licence", ""), source="ollama.com/library/" + k.split(":")[0], group="talk", switch="rji", present=here, chosen=k in picked,
                        size=m.get("size", ""), waits=None if here else "The model server could not be asked." if have is None else f"The owner pulls {k} on the model server ({m.get('size', '')})."))
    OTHERS = {"whisper-large-v3-turbo": ("captions", "autoCaptions"), "raji-sorter": ("talk", "rji"), "multilingual-e5-small": ("search", "meaningSearch"), "bge-reranker-v2-m3": ("search", "answerSorter")}
    for o in rji_models.others(db):
        g, sw = OTHERS.get(o["id"], ("talk", "rji"))
        out.append(_row(id=o["id"], name=o["name"], job=o["job"], licence=o["licence"], source=o["source"], group=g, switch=sw, present=bool(o["ready"]), waits=o["waits"]))
    wb, wm = captions.whisper_bin(), captions.whisper_model()
    for x in INVENTORY:
        if x["id"] == "whisper-small": here = bool(wb and wm and "small" in os.path.basename(wm)); waits = None if here else "The whisper program (WHISPER_BIN) and the file ggml-small.bin (WHISPER_MODEL) on the server."
        elif x["id"] == "ffmpeg-lgpl": here = bool(FFMPEG); waits = None if here else "ffmpeg on the server's path."
        else: here = False; waits = "Travels inside the app at the next app build; the server holds no copy."
        out.append(_row(**x, present=here, waits=waits))
    st = rji_studio.config(db)
    for name in rji_avatar.NAMES:
        lic = rji_avatar.LICENCES.get(name) or {}
        if name == "people3d": here = people3d.can(st) is not None; ok = True; prog = "Blender (the staff's 3D workshop)"; licence = "GPL-2.0-or-later (program only; the pictures are ours)"; src = "blender.org"; sw = people3d.SWITCH
        else: here = rji_avatar.present(st, name); ok = rji_avatar.may_use(name); prog = lic.get("program") or name; licence = lic.get("licence") or "chosen by the staff"; src = lic.get("source") or ""; sw = "rjiStudio"      # the engine's own on/off is a Studio setting (studioOn), under the rjiStudio switch
        waits = None if here else lic.get("note") if ok is False else "The program and its files in the engines folder of the server (RJI_ENGINES_DIR), then entered under Studio Tools."
        out.append(_row(id=name, name=prog, job={"voiceClone": "A voice from a short sample", "lipSync": "Lips that follow a voice", "textToVideo": "A short film from words", "textToImage": "A picture from words", "people3d": "3D people for avatars"}[name],
                        licence=licence, source=src, group="studio", switch=sw, present=here, business=ok, waits=waits, studioOn=bool(st.get(name)) if name != "people3d" else None))
    for t in sorted(magic_edit.WAITING):
        out.append(_row(id="magic-" + t, name={"picture": "Picture from words", "change": "Change a part of a picture"}[t], job="Magic tools", licence="none free yet", source="", group="magic", switch=magic_edit.TOOLS[t],
                        present=False, waits="No free program does this well enough yet. The paid lock stays closed, so the tool stays off."))
    # 28 Dec (vibeloop13): the rows the other admin pages already know, so this one page shows every free model and program once.
    # Read from their own modules; no new switch, nothing fetched. The four local files already listed above keep their inventory row.
    from . import engine_packs, local_ai, models_local, own_places
    seen = {r["id"] for r in out} | {"qwen-phone", "whisper-small", "selfie-segmenter", "ffmpeg-lgpl"}      # qwen-phone is the inventory's qwen2.5-1.5b-q4
    for l in models_local.local(db):
        if l["id"] in seen: continue
        wake = l["id"] == "raji-wake-words"
        out.append(_row(id=l["id"], name=l["name"], job=l["job"], licence=l["licence"], source=l["folder"], group="phone" if wake else "talk", switch=l["switches"][0], switches=l["switches"],
                        place="phone" if wake else "server", present=bool(l["present"]), size=f"{l['mb']} MB" if l.get("mb") else "", waits=("; ".join(l["waits"]) + ".") if l["waits"] else None))
    for pk, (pname, uses, files) in engine_packs.PACKS.items():
        here = engine_packs.here(pk); lic = engine_packs.LICENCES.get(pk) or ("", "Apache-2.0, said in the model card of each file", "")
        out.append(_row(id="pack-" + pk, name=lic[0] or pname, job=pname + " (" + ", ".join(uses) + ")", licence=lic[1], source=", ".join(sorted({f[0].split("/")[2] for f in files.values()})), group="camera", switch=uses[0], switches=list(uses),
                        place="server" if pk in engine_packs.SERVER else "phone", present=here, size=f"{round(engine_packs.bytes_of(pk) / 1e6)} MB",
                        waits=None if here else "The server fetches the files once from their fixed addresses when a staff member turns the pack on (page Files for the camera)."))
    places = own_places._rows(db)
    for k, (sw, prog, lic, src, langs, words) in own_places.PLACES.items():
        here = bool(places.get(k))
        out.append(_row(id="indian-" + k, name=prog, job=words.split(".")[0], licence=lic, source=src.replace("https://", ""), group="indian", switch=sw, present=here, size=f"{len(langs)} languages",
                        waits=None if here else "A machine of our own that runs it, its address entered on the Switch desk, and the switch on."))
    pb, voices, kb = local_ai.piper_bin(), local_ai.voice_files(), local_ai.second_bin()
    out.append(_row(id="piper", name="Piper", job="RAJI's voice and Read aloud, made on this server", licence="MIT (program); each voice names its own data set", source="github.com/rhasspy/piper", group="voices", switch="speechOutput",
                    present=bool(pb and voices), size=f"{len(voices)} voice file{'' if len(voices) == 1 else 's'}", waits=None if pb and voices else "The piper program (PIPER_BIN) and a folder of voices (PIPER_VOICES) on the server."))
    out.append(_row(id="kokoro", name="Kokoro 82M", job="A second speaker for English and Hindi", licence="Apache-2.0 (code and voices); espeak-ng (GPL) for Hindi is a program of its own", source="huggingface.co/hexgrad/Kokoro-82M", group="voices", switch="secondVoice",
                    present=bool(kb), waits=None if kb else "A small start file (KOKORO_BIN) that runs the kokoro package on the server, with its voices and about 1.2 GB of memory while it speaks."))
    return out


@router.get("/admin/models-engines")
def models_engines(a: M.User = Depends(READ), db: Session = Depends(get_db)):
    from . import feature_center as FC, paid_ai
    from .config_resolver import resolve
    rules = FC.rules_of(db); items = rows(db); feats = resolve(db, None, narrow=False)["features"]      # the same reading as the feature centre
    for r in items:
        r["on"] = feats.get(r["switch"]) is True if r.get("switch") else False; r["rule"] = rules.get(r["switch"]) if r.get("switch") else None
    return {"at": M.now_ms(), "present": sum(r["present"] for r in items), "total": len(items), "paidOpen": paid_ai.on(db), "servers": len(paid_ai.servers()), "items": items}
