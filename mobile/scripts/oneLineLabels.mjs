// Owner polish 19 Dec: one-line labels on buttons, tabs and headers that may clip ta/hi at 360 dp.
// A label = a <Text numberOfLines={1}> whose own line or the 2 lines above open a button/tab, or a header Text (role or h2/h3 style).
import { readFileSync, writeFileSync, readdirSync, statSync } from 'node:fs'; import { join } from 'node:path';
const walk = d => readdirSync(d).flatMap(f => { const p = join(d, f); return statSync(p).isDirectory() ? walk(p) : p.endsWith('.tsx') ? [p] : []; });
const CTL = /accessibilityRole="(button|tab)"/, HEAD = /<Text[^>]*(accessibilityRole="header"|style=\{\[?(T|ct)\.h[23]\b|sky\.type\.title)/;
const ONE = /<Text\b([^>]*?)numberOfLines=\{1\}(?![^>]*adjustsFontSizeToFit)/g;
export function scan(root, fix = false) {
  const left = [];
  for (const f of walk(root)) {
    const L = readFileSync(f, 'utf8').split('\n'); let changed = false;
    L.forEach((l, i) => {
      if (!/numberOfLines=\{1\}/.test(l)) return;
      const near = [L[i - 2] ?? '', L[i - 1] ?? '', l].join('\n');
      if (!(CTL.test(near) || HEAD.test(l))) return;
      if (!ONE.test(l)) return; ONE.lastIndex = 0;
      if (fix) { L[i] = l.replace(ONE, (m) => m.replace('numberOfLines={1}', 'numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}')); changed = true; }
      else left.push(`${f}:${i + 1}`);
    });
    if (changed) writeFileSync(f, L.join('\n'));
  }
  return left;
}
if (process.argv[2] === '--fix') console.log('fixed; left', scan(new URL('../src', import.meta.url).pathname, true).length);
else console.log(scan(new URL('../src', import.meta.url).pathname).join('\n'));
