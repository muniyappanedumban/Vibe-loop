#!/usr/bin/env python3
"""EM-23-010: find app screens that are registered but that nothing opens (no navigate/route/deep link/push target).

Read-only static scan; prints the list and exits 1 with --strict when any are found. Placeholder text and uncalled
API routes are covered by scripts/check_placeholders.py and scripts/review_uncalled_routes.py (#394), not here.
A screen opened only from outside the app can still look unused; treat results as leads.
"""
import re, sys, pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent
def files(d, exts): return [p for p in (ROOT / d).rglob('*') if p.suffix in exts and 'node_modules' not in p.parts and 'dist' not in p.parts]
TS = files('mobile', {'.ts', '.tsx'}) + [ROOT / 'mobile/App.tsx']
src = {p: p.read_text(errors='ignore') for p in TS if p.exists()}
alltxt = '\n'.join(src.values())

# 1. screens: registered names vs names anything navigates to
reg = set(re.findall(r'<Stack\.Screen\s+name="(\w+)"', alltxt))
for m in re.finditer(r'Object\.assign\(ADDON_SCREENS,\s*\{([^}]*)\}', alltxt): reg |= {x.split(':')[0].strip() for x in m.group(1).split(',') if x.strip()}
app = (ROOT / 'mobile/App.tsx').read_text(errors='ignore')
for m in re.finditer(r'(?:const STACK|export const SCREENS)[^=]*=\s*\{(.*?)\};', alltxt, re.S):
  reg |= {x.split(':')[0].strip() for x in m.group(1).split(',') if re.match(r'\s*\w+\s*(:|$)', x)}
opened = set(re.findall(r"""(?:navigate|push|replace|go|nav|open)\(\s*['"](\w+)['"]""", alltxt))
opened |= set(re.findall(r"""(?:route|screen|target)\s*:\s*['"](\w+)['"]""", alltxt))
opened |= set(re.findall(r"""open/(\w+)""", alltxt))
backend = '\n'.join(p.read_text(errors='ignore') for p in files('backend/app', {'.py'}))
opened |= set(re.findall(r"""['"](?:screen|route)['"]\s*:\s*['"](\w+)['"]""", backend))   # push notices / server links
reg = {re.sub(r'\W', '', n) for n in reg}
unopened = sorted(n for n in reg if n and n[0].isupper() and n not in opened and n not in ('Onboarding', 'Main', 'ChatMain'))

print(f"registered screens: {len(reg)}; never opened by name: {len(unopened)}")
for n in unopened: print("  -", n)
sys.exit(1 if '--strict' in sys.argv and unopened else 0)
