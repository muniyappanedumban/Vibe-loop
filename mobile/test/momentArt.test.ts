// R114 port: the moving drawings (lib/momentArt + components/MomentArt), OFF behind features.momentArt.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { finalFrame, framesOf, layerXml, sceneOf } from '../src/lib/momentArt';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const at = (p: string) => __RFS(new URL(p, import.meta.url), 'utf8');
const KEYS = new Set(JSON.parse(at('../src/lib/motionCatalogue.json')).map((r: any) => r.key));
const comp = at('../src/components/MomentArt.tsx');

test('all 210 catalogue moments have a drawing; data parses into three layers and key frames', () => {
  const moments = [...KEYS].filter((k: any) => k.startsWith('both.moment_')) as string[];
  assert.equal(moments.length, 210);
  for (const k of moments) { const x = sceneOf(k); assert.ok(x, k); assert.equal(x!.layers.length, 3); for (const m of x!.moves) for (const fr of Object.values(framesOf(m))) { assert.equal(fr[0][0], 0); assert.equal(fr[fr.length - 1][0], 1); } }
  assert.equal(sceneOf('both.moment_nope_99'), null); assert.deepEqual(framesOf('0'), {}); assert.deepEqual(framesOf('nope'), {});
  const xml = layerXml(sceneOf('both.moment_onetap_40')!, 1, 'u1_');
  assert.match(xml, /^<svg [^>]*viewBox="-6 -2 122 104"/); assert.match(xml, /id="u1_1"/); assert.match(xml, /fill="url\(#u1_1\)"/); assert.match(xml, /<\/svg>$/);
});
test('reduced motion goes straight to the final frame', () => {
  assert.deepEqual(finalFrame({ o: [[0, 0], [1, 1]], y: [[0, -40], [0.55, 0], [0.72, -9], [1, 0]] }), { o: 1, y: 0 });
  assert.match(comp, /const still = reduced \|\| !moves;/);
  assert.match(comp, /if \(!on \|\| !x \|\| still\) \{ v\.setValue\(1\); return; \}/);
  assert.match(comp, /still \? \(DEG\.has\(k\) \? `\$\{end\[k\]\}deg` : end\[k\]\)/);
});
test('switch OFF renders nothing; the flag is registered OFF on the server', () => {
  assert.match(comp, /const on = useFeature\('momentArt'\);/); assert.match(comp, /if \(!on \|\| !x\) return null;/);
  assert.match(at('../../backend/app/r171_make.py'), /"momentArt"\):/);
});
test('every wired key is in the catalogue and has a drawing', () => {
  const wired = new Set<string>();
  const onetap = at('../src/screens/OneTap.tsx'); assert.match(onetap, /<MomentArt motionKey=\{stateMotion\(o\.app, o\.state\)\} trigger=\{o\.state\} \/>/);
  for (const m of onetap.matchAll(/'(both\.moment_onetap_(?:40|42|43|44|48|50|51|61))'/g)) wired.add(m[1]);
  for (const m of at('../src/screens/WorthIt.tsx').matchAll(/<MomentArt motionKey="(both\.moment_[a-z]+_\d\d)"/g)) wired.add(m[1]);
  for (const f of ['../src/screens/OneTap.tsx', '../src/components/HomeDistrict.tsx', '../src/components/Sponsored.tsx']) for (const m of at(f).matchAll(/<MomentArt motionKey="(both\.moment_[a-z]+_\d\d)"/g)) wired.add(m[1]);
  for (const m of at('../src/screens/Nearby.tsx').matchAll(/['"](both\.moment_[a-z]+_\d\d)['"]/g)) wired.add(m[1]);
  assert.equal(wired.size, 34);
  const none = at('../src/lib/motionNoScreen.ts'); for (const k of wired) assert.ok(!none.includes(`'${k}'`), `${k} has a screen now`);
  for (const k of wired) { assert.ok(KEYS.has(k), k); assert.ok(sceneOf(k), k); }
});
test('app motion places marked "not applicable": real keys, one reason each, and none of them is used in the app', async () => {
  const { MOTION_NOT_APPLICABLE } = await import('../src/lib/motionNotApplicable.ts'); const { readdirSync } = await import('node:fs');
  const src = new URL('../src/', import.meta.url); const all = MOTION_NOT_APPLICABLE.flatMap(x => x.keys);
  const text = (readdirSync(src, { recursive: true }) as string[]).filter(f => f.endsWith('.tsx')).map(f => __RFS(new URL(f, src), 'utf8')).join('\n');
  assert.equal(new Set(all).size, all.length); for (const x of MOTION_NOT_APPLICABLE) assert.ok(x.why.length > 20 && x.keys.length);
  for (const k of all) { assert.ok(KEYS.has(k), k); assert.ok(!text.includes(`'${k}'`) && !text.includes(`"${k}"`), k); }
});
