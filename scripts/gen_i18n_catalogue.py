"""Regenerate backend/app/i18n_catalogue.json from mobile/src/lib/lexicon.ts (ADMIN-1).
Usage: python3 scripts/gen_i18n_catalogue.py [path/to/lexicon.ts]
name.<NewName> = NewName for every Lexicon entry; ui.* = the shared action labels agreed with the app."""
import json, re, sys, pathlib
root = pathlib.Path(__file__).resolve().parents[1]
src = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else root / "mobile/src/lib/lexicon.ts"
text = src.read_text()
block = text[text.index("export const LEXICON"):]; block = block[:block.index("};")]
names = sorted({new for _, new in re.findall(r'"([^"]+)":\s*"([^"]+)"', block)})
UI = {"ui.action.post": "Post", "ui.action.send": "Send", "ui.action.save": "Save", "ui.action.share": "Share", "ui.action.follow": "Follow",
      "ui.action.report": "Report", "ui.action.block": "Block", "ui.action.delete": "Delete", "ui.settings": "Settings",
      "ui.auth.signIn": "Sign in", "ui.auth.signOut": "Sign out"}
cat = {**{f"name.{n}": n for n in names}, **UI}
out = root / "backend/app/i18n_catalogue.json"
out.write_text(json.dumps(cat, ensure_ascii=False, indent=0, sort_keys=True) + "\n")
print(f"{len(names)} names + {len(UI)} ui keys → {out.relative_to(root)}")
