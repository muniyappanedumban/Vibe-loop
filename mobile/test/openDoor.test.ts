// Owner 16 Dec: people see only what is on. The page rule is the gate's own; buttons follow it only while hideOffButtons is on.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { createRequire } from 'node:module'; import { readFileSync, readdirSync, statSync } from 'node:fs';
import { doorShown, pageOpen } from '../src/lib/openDoor.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const require = createRequire(import.meta.url); const babel = require('@babel/core'); const plugin = require('../scripts/babel-open-doors.js');
const out = (code: string, filename = '/x/src/a.tsx') => babel.transformSync(code, { filename, configFile: false, babelrc: false, parserOpts: { plugins: ['jsx', 'typescript'] }, plugins: [plugin] }).code as string;
const cfg = (on: boolean, screens = {}) => ({ features: { hideOffButtons: on }, screens, modules: { social: true, chat: true } });
test('off: every button stays; on: only a button to a page that is off goes', () => {
  assert.equal(doorShown(cfg(false, { Blog: false }), () => 'Blog'), true);
  assert.equal(doorShown(cfg(true, { Blog: false }), () => 'Blog'), false); assert.equal(doorShown(cfg(true, { Blog: true }), () => 'Blog'), true);
  assert.equal(pageOpen(cfg(true), 'Blog'), true);
});
test('a page that is nothing without its catalogue entry is closed when that entry is off on both sides, and no button leads to it', () => {
  const off = (hush: string[], glow: string[]) => ({ ...cfg(true), catalog: { off: { hush, glow } } });
  for (const [page, mod] of [['Tasks', 'M036'], ['Calendar', 'M035'], ['Timers', 'M038'], ['Notes', 'M037'], ['FocusModes', 'M025']]) {
    assert.equal(pageOpen(cfg(true), page), true, page); assert.equal(pageOpen(off([mod], []), page), true, `${page}: one side is enough`);
    assert.equal(pageOpen(off([mod], [mod]), page), false, page); assert.equal(pageOpen(off(['*'], ['*']), page), false, page); assert.equal(doorShown(off([mod], [mod]), () => page), false, page);
  }
  assert.equal(pageOpen(off(['M038.A01', 'M038.A02', 'M038.A03'], ['M038']), 'Timers'), true, 'its own timer is left'); assert.equal(pageOpen(off(['*'], ['*']), 'Wellbeing'), true, 'any other page');
});
test('a name that cannot be read keeps its button', () => { assert.equal(doorShown(cfg(true), () => { throw new Error('x'); }), true); assert.equal(doorShown(cfg(true), () => undefined), true); });
test('what the build step touches', () => {
  assert.match(out(`const a = <Btn onPress={() => navigation.navigate('Blog')} />;`), /__door\(\(\) => 'Blog'\) \? null/);
  assert.match(out(`const a = <V><Row onPress={() => { setOpen(false); navigation.navigate('Blog', { id }); }} /></V>;`), /__door/);
  for (const row of [`<Pressable onPress={() => navigation.navigate(x.route, x.params)} />`, `<Row onPress={x.route ? () => navigation.navigate(x.route!) : undefined} />`, `<Row onPress={() => { try { navigation.navigate(i.action!.route); } catch {} }} />`])
    assert.match(out(`const a = ${row};`), /__door\(\(\) => \w+(\.action)?!?\.route\)/, row);
  for (const same of [`<Pressable onPress={x => navigation.navigate(x.route)} />`, `<Pressable onPress={() => navigation.navigate(make().route)} />`, `<Card onPress={() => navigation.navigate('PostDetail', { id })} />`, `<Btn onPress={() => navigation.navigate(a ? 'B' : 'C')} />`, `<Btn onPress={() => { save(); navigation.navigate('B'); }} />`, `<Btn onPress={save} />`])
    assert.doesNotMatch(out(`const a = ${same};`), /__door/, same);
  assert.doesNotMatch(out(`const a = <Btn onPress={() => navigation.navigate('B')} />;`, '/x/node_modules/y/src/a.tsx'), /__door/);
});
test('the whole app still builds through it, and many buttons are covered', () => {
  const walk = (d: string): string[] => readdirSync(d).flatMap(f => { const p = `${d}/${f}`; return statSync(p).isDirectory() ? walk(p) : p.endsWith('.tsx') ? [p] : []; }); let n = 0;
  for (const f of walk('src')) { const s = __RFS(f, 'utf8'); if (s.includes('navigate(')) n += (out(s, `/x/${f}`).match(/globalThis\.__door &&/g) ?? []).length; }
  assert.ok(n > 640, String(n)); console.log('buttons covered', n);
});
