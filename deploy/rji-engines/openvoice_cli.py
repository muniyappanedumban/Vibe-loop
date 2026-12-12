#!/usr/bin/env python3
"""RJI AI voice-clone wrapper (OpenVoice v2). Fixed CLI the app calls; swap the body to change engines.
  rji-voiceclone --model <dir> --ref <sample.wav> --text <script> --lang <code> --out <out.wav>
Writes <out.wav> in the person's own sampled voice, or exits non-zero so the app falls back to Piper.
Never clones without a real sample path the caller passed (the app only passes a consented one)."""
import argparse, sys


def main() -> int:
    ap = argparse.ArgumentParser()
    for a in ("--model", "--ref", "--text", "--lang", "--out"):
        ap.add_argument(a, required=True)
    g = ap.parse_args()
    try:
        import os
        import torch  # noqa: F401
        from openvoice.api import ToneColorConverter
        from openvoice import se_extractor
        from melo.api import TTS
        os.makedirs(os.path.dirname(g.out) or ".", exist_ok=True)
        lang = {"hi": "HI", "hi-Latn": "HI", "en": "EN", "ta": "EN", "te": "EN", "bn": "EN"}.get(g.lang, "EN")
        tts = TTS(language=lang, device="cpu")
        spk = list(tts.hps.data.spk2id.values())[0]
        base = g.out + ".base.wav"
        tts.tts_to_file(g.text, spk, base, speed=1.0)
        conv = ToneColorConverter(f"{g.model}/converter/config.json", device="cpu")
        conv.load_ckpt(f"{g.model}/converter/checkpoint.pth")
        target_se, _ = se_extractor.get_se(g.ref, conv, vad=True)
        src_se = torch.load(f"{g.model}/base_speakers/ses/{lang.lower()}.pth", map_location="cpu")
        conv.convert(audio_src_path=base, src_se=src_se, tgt_se=target_se, output_path=g.out)
        return 0 if os.path.exists(g.out) and os.path.getsize(g.out) > 0 else 1
    except Exception as e:
        print(f"voiceclone unavailable: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
