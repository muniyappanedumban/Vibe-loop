# RJI AI Studio engines (owner-approved CPU set)

These are the **server-side** model engines for RJI AI Studio's lip-sync and voice clone.
Nothing here runs on anyone's phone, and nothing downloads until you run `install.sh` on the server.
The app never ships the weights; it only calls the wrapper scripts this installer writes.

## What it installs (one time, on the server)
| Engine | Library | Download | What it does |
|---|---|---|---|
| voiceClone | OpenVoice v2 (+ MeloTTS base) | ~1.0 GB | Speaks a script in the person's own sampled voice |
| lipSync | Wav2Lip (+ s3fd face detector) | ~0.5 GB | Lip-syncs the person's photo to the voice track |

Total ~1.5 GB, CPU-only. A 15–30 s clip renders in a few minutes on CPU (seconds on a GPU).

## Install
```
cd deploy/rji-engines
RJI_ENGINES_DIR=/srv/rji-engines ./install.sh         # default: /srv/rji-engines
```
It creates a venv, fetches the weights from the official sources, and writes two wrapper binaries:
- `$RJI_ENGINES_DIR/bin/rji-voiceclone`   (model: `$RJI_ENGINES_DIR/models/openvoice`)
- `$RJI_ENGINES_DIR/bin/rji-lipsync`      (model: `$RJI_ENGINES_DIR/models/wav2lip/wav2lip_gan.pth`)
It prints the exact paths to register.

## Turn it on (admin, after install)
In the admin panel → RJI AI → Studio, register the paths and switch each engine on:
```
PUT /admin/rji/studio
{ "voiceCloneEngine": {"bin": ".../bin/rji-voiceclone", "model": ".../models/openvoice"},
  "lipSyncEngine":    {"bin": ".../bin/rji-lipsync",    "model": ".../models/wav2lip/wav2lip_gan.pth"} }
PUT /admin/rji/studio { "voiceClone": true }     # refused (409) unless the files are really present
PUT /admin/rji/studio { "lipSync": true }
```
The switch is **refused** until the files exist on disk — so it can never be "on" while faked.
Each person is still asked for a fresh consent before their voice is cloned, and every clip keeps its AI-made label.

## Contract the app expects (so you can swap engines)
- `rji-voiceclone --model <dir> --ref <sample.wav> --text <script> --lang <code> --out <out.wav>` → writes `out.wav`
- `rji-lipsync   --model <pth> --face <photo> --audio <wav> --out <out.mp4>` → writes `out.mp4`
Exit non-zero (or write nothing) when it cannot; the app then falls back to the honest Piper + zoom clip.

## The 3D workshop (switch "3D workshop", OFF; not installed by `install.sh`)
Draws our own invented people (`tools/people3d`) for staff, in admin: Studio Tools, Avatars, Workshop. This helper **fetches nothing**: it only copies the scripts and writes down
where the program and the files are that you put on the server yourself.

You need: Blender 4.5 (GPL, blender.org), the free body files the scripts name (MakeHuman, MPFB and face units, CC0; folders `mpfb`, `fu`, `sys`, `shirts`), `python3`, and tools/people3d of the version that is live.
```
python3 deploy/rji-engines/people3d_cli.py --setup --data /srv/rji-engines/people3d --bin /srv/rji-engines/bin/rji-people3d \
  --scripts tools/people3d --files /srv/rji-engines/people3d-files --blender /srv/rji-engines/blender/blender
```
It prints two paths. Save them on the card, make the test picture, look at it and press Good, then switch it on. The switch is refused before that. Run the helper again after every release that
changes `tools/people3d`; otherwise the check "source" says that the recipe is older than ours.

- Containers: both the api and the worker have to see `/srv/rji-engines` (read-only is enough) and share the media folder. The base image also needs the system libraries that Blender asks for (`ldd blender`).
- A normal processor is slow: expect minutes for one picture of 900 points (estimate; the test picture shows the real time). Work waits while less memory is free than the value on the card. "A graphics card" needs a card Blender knows.
- It makes pictures (PNG), Blender files, and the whole person as GLB, GLTF (zip), FBX, OBJ (zip) and a short film (MP4, at most 6 seconds, 540 points wide). GLB, GLTF and FBX carry 52 bones, weights, 12 face shapes and the
  skin picture; OBJ has no bones and no shapes, that format can't hold them. Clothes are plain colours there. Films need `ffmpeg` and movements need `node` on the server; without them the card doesn't offer them (run the setup again after installing one).
- A movement belongs to a 3D file or a film. Its numbers come from `backend/app/assets/eye/body_fit.mjs`, which the setup copies. A film without a movement is one turn round the person.
- Contract: `rji-people3d --data DIR --person ID --as png,blend,glb --poses plain,blink --move wave --side N --samples N --device cpu|gpu --threads N --out DIR` writes `progress.json {n, of}`,
  the files and `result.json {files, checks: [{key, ok, says, todo}], note}`; `DIR/list.json` holds `{kinds, poses, moves, people: [{id, sha256}]}`. It gets none of the server's settings or keys.
