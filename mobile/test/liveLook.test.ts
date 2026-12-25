// Live light / dark / glass: no restart, the open screen stays. Pure parts are run; the wiring is read from the source.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';
import { noteScroll, markLookChange, scrollAfterLook, liveSheet, rebuildSheets, keep, restore, relookTokens, setDresser, canRelook } from '../src/theme/liveSheet.ts';
import { rootKey } from '../src/theme/themeVersion.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran

test('a live sheet keeps its identity and takes the new colours', () => {
  const C = { bg: '#fff', ink: '#000' };
  const s = liveSheet(() => ({ box: { backgroundColor: C.bg }, text: { color: C.ink } }));
  const same = s;
  C.bg = '#000'; C.ink = '#fff'; rebuildSheets();
  assert.equal(s, same); assert.equal(s.box.backgroundColor, '#000'); assert.equal(s.text.color, '#fff');
});

test('tokens go back to shipped before the look is dressed again, so dark returns to light and a scale is not applied twice', () => {
  const C: any = { bg: '#fff', line: '#eee' }; const T: any = { body: { fontSize: 14 } }; const G: any = ['#1', '#2'];
  keep(C, T, G);
  const s = liveSheet(() => ({ a: { backgroundColor: C.bg, borderColor: C.line, fontSize: T.body.fontSize } }));
  let dark = true;
  assert.equal(canRelook(), false); assert.equal(relookTokens(), false);
  setDresser(() => { if (dark) Object.assign(C, { bg: '#000', line: '#222', extra: 1 }); T.body.fontSize = Math.round(T.body.fontSize * 1.5); G[0] = dark ? '#9' : '#1'; });
  assert.equal(relookTokens(), true); assert.deepEqual(s.a, { backgroundColor: '#000', borderColor: '#222', fontSize: 21 });
  assert.equal(relookTokens(), true); assert.equal(s.a.fontSize, 21); assert.equal(G[0], '#9');
  dark = false; relookTokens();
  assert.deepEqual(s.a, { backgroundColor: '#fff', borderColor: '#eee', fontSize: 21 }); assert.equal('extra' in C, false); assert.deepEqual(G, ['#1', '#2']);
  restore(); assert.equal(T.body.fontSize, 14);
});

test('the root is keyed by language and look version', () => { assert.equal(rootKey('en', 3), 'en-3'); assert.notEqual(rootKey('en', 3), rootKey('en', 4)); });

test('wiring: a mode change dresses the tokens again and redraws; the app opens on the same screen; no module-level sheet is left static', () => {
  const ap = __RFS('src/theme/appearance.ts', 'utf8'), app = __RFS('App.tsx', 'utf8'), ix = __RFS('index.ts', 'utf8');
  assert.match(ap, /if \(restart\) applyNow\(\);/); assert.match(ap, /relookTokens\(\)\) \{ L\.markLookChange\(Date\.now\(\)\); require\('\.\/themeVersion'\)\.remountTheme\(\); return; \}/);
  assert.match(app, /key=\{rootKey\(uiLang, lookV\)\} initialState=\{lookState\.current\}/); assert.match(app, /lookState\.current = navRef\.isReady\(\) \? navRef\.getRootState\(\)/);
  assert.match(ix, /keep\(C, T, tok\.S, tok\.R, tok\.ICON, tok\.PRISM, tok\.VIVID, CC, cth\.AQUA, cth\.BUBBLE_THEMES, cui\.ct, at\.NAV, at\.TOKENS\)/); assert.match(ix, /setDresser\(\(\) => \{ dress\(\); applyA11y\(\); \}\)/);
  assert.match(ap, /function applyNow\(\) \{\n  began = null;/);      // isDark must answer from the new choice, not from the start of the app
  const ex = __RFS('src/screens/Extras.tsx', 'utf8'); assert.match(ex, /\['light', 'dark', 'glass', 'system', 'schedule'\]\.filter\(k => allowed\('social'\)\.includes\(k\) && allowed\('chat'\)\.includes\(k\)\)/);
  const left: string[] = [];
  const walk = (d: string) => { for (const e of readdirSync(d, { withFileTypes: true })) { const n = e.name, p = join(d, n); if (e.isDirectory()) walk(p); else if (/\.tsx?$/.test(n) && /^(export )?const \w+ = StyleSheet\.create\(/m.test(__RFS(p, 'utf8'))) left.push(p); } };
  walk('src'); assert.deepEqual(left, []);
  assert.doesNotMatch(__RFS('src/screens/Extras.tsx', 'utf8'), /restarts once to apply it\.\"\)\}<\/Text>\s*\n\s*<Choices options=\{opts\(\)\}/);
});

test('a page opens where it was scrolled to, only right after a look change and only for its own route', () => {
  noteScroll('Settings-1', 640); noteScroll(undefined, 5);
  assert.equal(scrollAfterLook('Settings-1', 1000), 0);                      // no look change yet
  markLookChange(10_000);
  assert.equal(scrollAfterLook('Settings-1', 10_500), 640); assert.equal(scrollAfterLook('Home-1', 10_500), 0); assert.equal(scrollAfterLook('Settings-1', 14_000), 0);
});
