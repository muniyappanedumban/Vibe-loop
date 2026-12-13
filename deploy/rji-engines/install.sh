#!/usr/bin/env bash
# RJI AI Studio engines installer (server, CPU). Owner-approved CPU set: OpenVoice v2 + Wav2Lip (~1.5 GB).
# Idempotent: re-running skips what is already present. Writes two wrapper binaries the admin registers.
set -euo pipefail
DIR="${RJI_ENGINES_DIR:-/srv/rji-engines}"
BIN="$DIR/bin"; MODELS="$DIR/models"; VENV="$DIR/venv"
mkdir -p "$BIN" "$MODELS"
echo "RJI engines → $DIR"

command -v python3 >/dev/null || { echo "python3 is required"; exit 1; }
command -v ffmpeg  >/dev/null || echo "WARN: ffmpeg not found; the honest fallback clip also needs it."

[ -d "$VENV" ] || python3 -m venv "$VENV"
# shellcheck disable=SC1091
. "$VENV/bin/activate"
pip install --quiet --upgrade pip

# --- voice clone: OpenVoice v2 (+ MeloTTS) ---
if [ ! -d "$MODELS/openvoice" ]; then
  echo "Installing OpenVoice v2 (~1 GB)…"
  pip install --quiet "myshell-openvoice>=2.0" "melotts>=0.1" || pip install --quiet git+https://github.com/myshell-ai/OpenVoice.git
  python - "$MODELS/openvoice" <<'PY'
import sys, os
# OpenVoice downloads its checkpoints on first import/use; cache them under the model dir.
os.environ["OPENVOICE_CKPT"] = sys.argv[1]; os.makedirs(sys.argv[1], exist_ok=True)
try:
    from openvoice import se_extractor  # noqa: F401  (triggers the checkpoint fetch)
except Exception as e:
    print("note:", e)   # the wrapper fetches on first real run if this is partial
PY
fi

# --- lip-sync: Wav2Lip weights ---
if [ ! -f "$MODELS/wav2lip/wav2lip_gan.pth" ]; then
  echo "Installing Wav2Lip (~0.5 GB)…"
  pip install --quiet "wav2lip" 2>/dev/null || true
  mkdir -p "$MODELS/wav2lip"
  # Fetch the GAN weights and the s3fd face detector from the project's published release.
  : "${WAV2LIP_GAN_URL:?Set WAV2LIP_GAN_URL to the official wav2lip_gan.pth release URL}"
  : "${S3FD_URL:?Set S3FD_URL to the official s3fd.pth release URL}"
  curl -fL "$WAV2LIP_GAN_URL" -o "$MODELS/wav2lip/wav2lip_gan.pth"
  curl -fL "$S3FD_URL"        -o "$MODELS/wav2lip/s3fd.pth"
fi

# --- wrapper binaries (the app calls these; they honour the fixed CLI contract) ---
cp "$(dirname "$0")/openvoice_cli.py" "$BIN/.rji-voiceclone.py"
cp "$(dirname "$0")/wav2lip_cli.py"   "$BIN/.rji-lipsync.py"
cat > "$BIN/rji-voiceclone" <<SH
#!/usr/bin/env bash
exec "$VENV/bin/python" "$BIN/.rji-voiceclone.py" "\$@"
SH
cat > "$BIN/rji-lipsync" <<SH
#!/usr/bin/env bash
exec "$VENV/bin/python" "$BIN/.rji-lipsync.py" "\$@"
SH
chmod +x "$BIN/rji-voiceclone" "$BIN/rji-lipsync"

echo
echo "Done. Register these in the admin panel (RJI AI → Studio):"
echo "  voiceCloneEngine bin   = $BIN/rji-voiceclone"
echo "  voiceCloneEngine model = $MODELS/openvoice"
echo "  lipSyncEngine    bin   = $BIN/rji-lipsync"
echo "  lipSyncEngine    model = $MODELS/wav2lip/wav2lip_gan.pth"
echo "Then PUT /admin/rji/studio {voiceClone:true} and {lipSync:true} (refused until the files are present)."
