#!/usr/bin/env python3
"""RJI AI lip-sync wrapper (Wav2Lip). Fixed CLI the app calls; swap the body to change engines.
  rji-lipsync --model <wav2lip_gan.pth> --face <photo> --audio <wav> --out <out.mp4>
Writes <out.mp4> with the photo's mouth synced to the audio, or exits non-zero so the app falls back to the zoom clip."""
import argparse, os, subprocess, sys


def main() -> int:
    ap = argparse.ArgumentParser()
    for a in ("--model", "--face", "--audio", "--out"):
        ap.add_argument(a, required=True)
    g = ap.parse_args()
    try:
        import wav2lip  # noqa: F401  (the installed package exposes inference)
        os.makedirs(os.path.dirname(g.out) or ".", exist_ok=True)
        # Wav2Lip ships an inference entry point; call it with CPU and the GAN checkpoint.
        cmd = [sys.executable, "-m", "wav2lip.inference", "--checkpoint_path", g.model,
               "--face", g.face, "--audio", g.audio, "--outfile", g.out, "--nosmooth"]
        subprocess.run(cmd, check=True, timeout=600)
        return 0 if os.path.exists(g.out) and os.path.getsize(g.out) > 0 else 1
    except Exception as e:
        print(f"lipsync unavailable: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
