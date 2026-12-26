import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { PageReads } from '../src/pageReads.ts';

const src = new URL('../src/', import.meta.url), text = (f: string) => readFileSync(new URL(f, src), 'utf8');
test('UX 55: the page says how old its oldest number is, and Refresh reads all of it again', () => {
  const p = new PageReads(), a = {}, b = {}; let told = 0, again: string[] = []; const stop = p.on(() => { told++; });
  assert.deepEqual(p.get(), { at: null, loading: false, n: 0 });
  p.put(a, { at: null, loading: true, reload: () => again.push('a') }); assert.deepEqual(p.get(), { at: null, loading: true, n: 1 });
  p.put(a, { at: 500, loading: false, reload: () => again.push('a') }); p.put(b, { at: 900, loading: false, reload: () => again.push('b') }); assert.deepEqual(p.get(), { at: 500, loading: false, n: 2 });
  const same = p.get(), n = told; p.put(b, { at: 950, loading: false, reload: () => again.push('b') }); assert.equal(p.get(), same, 'nothing new to say'); assert.equal(told, n);
  p.reload(); assert.deepEqual(again, ['a', 'b']);
  p.drop(a); assert.equal(p.get().at, 950); p.drop(a); p.drop(b); assert.equal(p.get().n, 0); stop(); p.put(a, { at: 1, loading: false, reload() {} }); const t = told; p.drop(a); assert.equal(told, t);
});
test('UX 55: every page has the line, every read of a page stands in it, and no card of numbers says only "Live data"', () => {
  const app = text('App.tsx'); assert.equal(app.split('<PageFresh reads={reads} />').length, 2); assert.match(app, /<ReadsCtx\.Provider value=\{reads\}><View key=\{afresh\} \/><\/ReadsCtx\.Provider>/);
  assert.match(text('api.ts'), /useContext\(ReadsCtx\)[\s\S]*page\.put\(me\.current, \{ at, loading, reload \}\)/);
  const pages = ['App.tsx', ...readdirSync(new URL('pages/', src)).filter(f => f.endsWith('.tsx')).map(f => 'pages/' + f)];
  const left = pages.flatMap(f => text(f).split('\n').filter(l => /<Card [^>]*title=/.test(l) && /<LivePill \/>/.test(l)).map(l => l.trim().slice(0, 90)));
  for (const l of left) assert.match(l, /setpanel|meta\[1\]|add-ons|b\.module|VibeMoji|Who this applies|Creator tiers|Available languages|Who do you want|Master switch|Backstage Pass|Country pricing|Ads by creator tier|Boosts|Feature switches|What each role may do/, l);
  const cards = pages.flatMap(f => text(f).split('\n').filter(l => /<Fresh r=\{/.test(l))); assert.ok(cards.length >= 55, String(cards.length));
});
