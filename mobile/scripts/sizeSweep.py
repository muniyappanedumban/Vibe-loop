#!/usr/bin/env python3
"""Redesign 19 Dec (vibeloop6): point hard-coded fontSize / padding numbers in mobile/src at vfs()/vsp() from
theme/tokens.ts, so one dial (SIZE_SCALE) sizes the whole app. Safe to run again: already-wrapped values are skipped.
Skips art, drawing and game files, the theme folder, and any line that draws with Svg."""
import os, re
from pathlib import Path
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src')
SKIP_PATH = ('/theme/', '/games', 'Games', 'CanvasArt', 'momentScenes', 'vibemoji', 'bubblemoji', 'filterCatalog', 'guideArt',
             'MokshaPatam', 'FaceLensLayer', 'callBackdrops', 'iconkit', 'Icon.tsx', 'Art', 'Draw', 'Sticker', 'Meme')
SVG_LINE = re.compile(r'<(Svg|Path|Rect|Circle|Ellipse|G|Line|Polygon|Polyline|SvgText|TSpan|Text x=)\b')
FONT = re.compile(r'(?<![\w.])fontSize: ?(\d+(?:\.\d+)?)(?=[\s,}])')
PAD = re.compile(r'(?<![\w.])(padding(?:Horizontal|Vertical|Top|Bottom|Left|Right)?): ?(\d+(?:\.\d+)?)(?=[\s,}])')
changed = 0
for d, _, files in os.walk(ROOT):
    for f in files:
        p = os.path.join(d, f).replace(os.sep, '/')
        if not f.endswith('.tsx') or any(s in p for s in SKIP_PATH): continue
        src = Path(p).read_text(encoding='utf8'); out = []
        for line in src.split('\n'):
            if not SVG_LINE.search(line):
                line = FONT.sub(lambda m: f'fontSize: vfs({m.group(1)})', line)
                line = PAD.sub(lambda m: m.group(0) if m.group(2) == '0' else f'{m.group(1)}: vsp({m.group(2)})', line)
            out.append(line)
        new = '\n'.join(out)
        if new == src: continue
        need = [n for n in ('vfs', 'vsp') if f'{n}(' in new and not re.search(r'import \{[^}]*\b' + n + r'\b[^}]*\} from \'[./]*theme/tokens\'', new)]
        if need:
            rel = os.path.relpath(os.path.join(ROOT, 'theme', 'tokens'), os.path.dirname(p)).replace(os.sep, '/')
            rel = rel if rel.startswith('.') else './' + rel
            lines = new.split('\n'); i = next((k for k, l in enumerate(lines) if l.startswith('import ')), 0)
            lines.insert(i, f"import {{ {', '.join(need)} }} from '{rel}';"); new = '\n'.join(lines)
        Path(p).write_text(new, encoding='utf8'); changed += 1
print(f'sizeSweep: {changed} files changed')
