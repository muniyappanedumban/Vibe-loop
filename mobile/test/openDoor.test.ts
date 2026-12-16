// Owner 16 Dec: people see only what is on. The page rule is the gate's own; buttons follow it only while hideOffButtons is on.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { createRequire } from 'node:module'; import { readFileSync, readdirSync, statSync } from 'node:fs';
import { doorShown, pageOpen } from '../src/lib/openDoor.ts';
const require = createRequire(import.meta.url); const babel = require('@babel/core'); const plugin = require('../scripts/babel-open-doors.js');
const out = (code: string, filename = '/x/src/a.tsx') => babel.transformSync(code, { filename, configFile: false, babelrc: false, parserOpts: { plugins: ['jsx', 'typescript'] }, plugins: [plugin] }).code as string;
const cfg = (on: boolean, screens = {}) => ({ features: { hideOffButtons: on }, screens, modules: { social: true, chat: true } });
test('off: every button stays; on: only a button to a page that is off goes', () => {
  assert.equal(doorShown(cfg(false, { Blog: false }), () => 'Blog'), true);
  assert.equal(doorShown(cfg(true, { Blog: false }), () => 'Blog'), false); assert.equal(doorShown(cfg(true, { Blog: true }), () => 'Blog'), true);
  assert.equal(pageOpen(cfg(true), 'Blog'), true);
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
  for (const f of walk('src')) { const s = readFileSync(f, 'utf8'); if (s.includes('navigate(')) n += (out(s, `/x/${f}`).match(/globalThis\.__door &&/g) ?? []).length; }
  assert.ok(n > 640, String(n)); console.log('buttons covered', n);
});
