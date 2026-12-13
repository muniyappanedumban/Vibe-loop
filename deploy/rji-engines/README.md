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
