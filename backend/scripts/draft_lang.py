"""Draft missing app strings for one language with the local free model (owner OK 13 Dec: local free models in Ollama; gemma3:4b by default, qwen2.5:7b wrote wrong Tamil in a check on 20 Dec).
Writes only into the pack's "draft" block: source=machine, reviewed=false, shown only while features.langDrafts is on.
Never touches "strings" (reviewed). Resumable: saves after every batch; run again to go on. Stops if free memory falls under 30%.
  python3 backend/scripts/draft_lang.py ta [max_batches]"""
import json, os, re, subprocess, sys, time, urllib.request
from pathlib import Path

LANG = {"ta": "Tamil", "hi": "Hindi", "te": "Telugu", "kn": "Kannada", "ml": "Malayalam", "bn": "Bengali", "mr": "Marathi", "gu": "Gujarati", "pa": "Punjabi"}
HERE = os.path.join(os.path.dirname(__file__), "..", "app", "i18n_packs")
MODEL, URL, BATCH = os.environ.get("DRAFT_MODEL", "gemma3:4b"), "http://127.0.0.1:11434/api/generate", 25
HOLES = re.compile(r"\{[^{}]*\}|%[sd]|\$\{[^}]*\}|\\n")
EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F]")
KEEP = ("LoopVib", "RAJI", "Glow", "Hush", "VibeMap")      # names stay as they are


def free_pct() -> int:
    try: return int(re.search(r"(\d+)%", subprocess.run(["memory_pressure"], capture_output=True, text=True).stdout.splitlines()[-1]).group(1))
    except Exception: return 100

def ok(en: str, tr: str) -> bool:
    return bool(tr.strip()) and tr.strip() != en.strip() and sorted(HOLES.findall(en)) == sorted(HOLES.findall(tr)) \
        and not EMOJI.search(tr) and all(n in tr for n in KEEP if n in en) and len(tr) < 4 * len(en) + 40

def ask(lang: str, items: dict[str, str]) -> dict[str, str]:
    prompt = (f"Translate these app interface texts from English to {LANG[lang]} for Indian users. Short, natural, everyday words. "
              f"Keep every {{placeholder}}, %s and \\n exactly. Keep the names {', '.join(KEEP)} in English letters. No emoji. "
              "Answer only with a JSON object with the same keys.\n" + json.dumps(items, ensure_ascii=False))
    body = json.dumps({"model": MODEL, "prompt": prompt, "format": "json", "stream": False, "options": {"temperature": 0.2}}).encode()
    with urllib.request.urlopen(urllib.request.Request(URL, body, {"Content-Type": "application/json"}), timeout=600) as r:
        out = json.loads(json.loads(r.read())["response"])
    return {k: v for k, v in out.items() if k in items and isinstance(v, str) and ok(items[k], v)}

def main(lang: str, max_batches: int) -> None:
    en = json.loads(Path(HERE, "_app_strings.json").read_text(encoding="utf-8")); path = os.path.join(HERE, f"{lang}.json"); pack = json.loads(Path(path).read_text(encoding="utf-8"))
    draft = pack.setdefault("draft", {}); have = set(draft) | set(pack.get("strings") or {})
    todo = [k for k, v in en.items() if k not in have and isinstance(v, str) and v.strip() and not EMOJI.search(v)]
    print(f"{lang}: {len(todo)} to draft", flush=True); done = 0
    for n in range(0, len(todo), BATCH):
        if n // BATCH >= max_batches: break
        if free_pct() < 30: print("memory under 30%, stopping", flush=True); break
        keys = todo[n:n + BATCH]
        try: got = ask(lang, {k: en[k] for k in keys})
        except Exception as e: print("batch failed:", str(e)[:120], flush=True); time.sleep(5); continue
        draft.update(got); done += len(got)
        pack["meta"].update({"source": "machine", "reviewed": False, "updatedAt": time.strftime("%Y-%m-%d")})
        tmp = path + ".tmp"; Path(tmp).write_text(json.dumps(pack, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"); os.replace(tmp, path)
        print(f"{lang}: +{len(got)}/{len(keys)} (total new {done})", flush=True)

if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 10**9)
