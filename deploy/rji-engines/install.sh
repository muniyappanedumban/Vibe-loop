#!/usr/bin/env bash
# RJI AI Studio engines installer (server, CPU). OpenVoice v2 with MeloTTS (about 1 GB), both MIT.
# Idempotent: re-running skips what is already present. Writes the wrapper binary the admin registers.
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

# --- lip-sync: nothing is installed. The Wav2Lip files may only be used for research, so a business may not run them
# (github.com/Rudrabha/Wav2Lip, read 26 Dec 2026). Clips keep the slow zoom. What could be used later: README.md. ---

# --- wrapper binaries (the app calls these; they honour the fixed CLI contract) ---
cp "$(dirname "$0")/openvoice_cli.py" "$BIN/.rji-voiceclone.py"
cat > "$BIN/rji-voiceclone" <<SH
#!/usr/bin/env bash
exec "$VENV/bin/python" "$BIN/.rji-voiceclone.py" "\$@"
SH
chmod +x "$BIN/rji-voiceclone"

echo
echo "Done. Register these in the admin panel (RJI AI → Studio):"
echo "  voiceCloneEngine bin   = $BIN/rji-voiceclone"
echo "  voiceCloneEngine model = $MODELS/openvoice"
echo "Then PUT /admin/rji/studio {voiceClone:true} (refused until the files are present)."
