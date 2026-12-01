import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { makeTray } from '../src/lib/tray.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const NO: any = { aspect: 'orig', zoom: 1, cx: 0.5, cy: 0.5, rotate: 0, flip: false, filter: 'none', light: 0 };
const f = (uri: string): any => ({ uri, name: uri, mime: 'image/jpeg', size: 1, kind: 'image' });
function setup(max = 10) {
  const ups: { file: any; prog: (p: number) => void; ok: (u: string) => void; bad: () => void }[] = []; const seen: any[] = [];
  const t = makeTray({ upload: (file, prog) => new Promise((ok, no) => ups.push({ file, prog, ok: u => ok({ url: u }), bad: () => no(new Error('net')) })), changed: s => seen.push(s), max: () => max, noEdit: NO });
  return { t, ups, seen, tick: () => new Promise(r => setImmediate(r)) };
}
test("a replaced photo never gets the old one's url, progress or failure", { timeout: 2000 }, async () => {
  const { t, ups } = setup(); t.add([f('A')]); const id = t.items[0].id; const p = t.retry(id);
  t.replace(id, f('B')); ups[0].prog(0.7); ups[0].ok('/media/a'); assert.equal(await p, '/media/a');
  assert.deepEqual([t.items[0].file.uri, t.items[0].url, t.items[0].status, t.items[0].progress], ['B', undefined, 'ready', 0]);
  const all = t.uploadAll(); assert.equal(ups[1].file.uri, 'B'); ups[1].ok('/media/b'); assert.deepEqual(await all, ['/media/b']);
});
test("the old upload's failure does not mark the new photo as failed", { timeout: 2000 }, async () => { const { t, ups } = setup(); t.add([f('A')]); const id = t.items[0].id; const p = t.retry(id); t.replace(id, f('B')); ups[0].bad(); await assert.rejects(p); assert.equal(t.items[0].status, 'ready'); });
test('while publishing nothing changes what is posted', { timeout: 2000 }, async () => {
  const { t, ups, tick } = setup(); t.add([f('A'), f('B')]); const [a, b] = t.items.map(x => x.id); const before = t.items.map(x => x.file.uri);
  const all = t.uploadAll(); assert.equal(t.locked, true);
  assert.deepEqual([t.add([f('C')]), t.replace(a, f('X')), t.remove(b), t.move(a, 1), t.clear(), t.setEdit(a, NO), t.editAll(NO), t.addRemote([])], Array(8).fill(false));
  assert.equal(await t.retry(b), ''); assert.equal(ups.length, 1);
  ups[0].ok('/a'); await tick(); ups[1].ok('/b'); assert.deepEqual(await all, ['/a', '/b']);
  assert.deepEqual(t.items.map(x => x.file.uri), before); assert.equal(t.items[0].edit, undefined); assert.equal(t.locked, false); assert.equal(t.replace(a, f('X')), true);
});
test('a failed publish unlocks, keeps finished items and can be repeated', { timeout: 2000 }, async () => {
  const { t, ups, tick } = setup(); t.add([f('A'), f('B')]); const all = t.uploadAll(); ups[0].ok('/a'); await tick(); ups[1].bad(); await assert.rejects(all);
  assert.equal(t.locked, false); assert.equal(t.items[1].status, 'failed'); const again = t.uploadAll(); await tick(); assert.equal(ups.length, 3); ups[2].ok('/b'); assert.deepEqual(await again, ['/a', '/b']);
});
test('a hold lasts past uploadAll and releasing twice is safe', { timeout: 2000 }, async () => {
  const { t, ups, seen } = setup(); t.add([f('A')]); const release = t.hold(); assert.equal(seen.at(-1).locked, true);
  const all = t.uploadAll(); ups[0].ok('/a'); await all; assert.equal(t.locked, true); release(); release(); assert.equal(t.locked, false); assert.equal(seen.at(-1).locked, false);
  const other = t.hold(); release(); assert.equal(t.locked, true); other();
});
test('the list works as before: limit, order, edits, remote items', () => {
  const { t } = setup(2); t.add([f('A'), f('B'), f('C')]); assert.equal(t.items.length, 2); t.move(t.items[0].id, 1); assert.deepEqual(t.items.map(x => x.file.uri), ['B', 'A']);
  t.move(t.items[0].id, -1); t.setEdit(t.items[0].id, { ...NO, cx: 0.2 }); t.editAll({ ...NO, rotate: 90, cx: 0.9 }); assert.deepEqual(t.items.map(x => [x.edit!.rotate, x.edit!.cx]), [[90, 0.2], [90, 0.5]]);
  t.replace(t.items[0].id, f('D')); assert.equal(t.items[0].edit!.rotate, 90); t.remove(t.items[1].id); assert.equal(t.items.length, 1);
  t.addRemote([{ url: '/media/v.mp4', uri: 'u', kind: 'video' }]); assert.deepEqual([t.items[0].url, t.items[0].status, t.items[0].file.mime, t.items[0].file.name], ['/media/v.mp4', 'done', 'video/mp4', 'v.mp4']); t.clear(); assert.equal(t.items.length, 0);
});
// Static checks that the screens use it (not render tests).
const read = (p: string) => __RFS(new URL(p, import.meta.url), 'utf8');
test('every screen with a tray holds it while posting, and lets go in finally', () => {
  for (const p of ['screens/Studio', 'screens/PostMedia', 'screens/Business', 'chat/screens/People']) {
    const s = read(`../src/${p}.tsx`); assert.match(s, /if \(tray\.isLocked\(\)\) return;[\s\S]{0,80}const release = tray\.hold\(\);/, p); assert.match(s, /finally \{ release\(\);|\.finally\(release\)/, p);
  }
  assert.match(read('../src/lib/media.ts'), /makeTray\(/);
});
test('the tray view is disabled while held', () => { const s = read('../src/components/MediaTray.tsx'); assert.ok((s.match(/disabled=\{tray\.locked/g) ?? []).length >= 6); assert.match(s, /visible=\{!!editId && !tray\.locked\}/); assert.match(s, /if \(!\(replaceId \? tray\.replace/); });
test('a late filter result: only the same, unedited item in a free list', () => {
  const { t } = setup(); t.add([f('A')]); const was = t.items[0]; const id = was.id;
  const release = t.hold(); assert.equal(t.swapRemote(was, '/media/n.jpg', 'u'), false); release();
  { const { t: o } = setup(); o.add([f('A'), f('C')]); const old = o.items[0]; o.replace(old.id, f('B')); assert.equal(o.swapRemote(old, '/n', 'u'), false); assert.deepEqual(o.items.map(x => x.file.uri), ['B', 'C']); }
  t.setEdit(id, NO); assert.equal(t.swapRemote(was, '/media/n.jpg', 'u'), false);
  t.replace(id, f('B')); assert.equal(t.swapRemote(was, '/media/n.jpg', 'u'), false); assert.equal(t.items[0].file.uri, 'B');
  assert.equal(t.swapRemote(t.items[0], '/media/n.jpg', 'u'), true); assert.deepEqual([t.items[0].url, t.items[0].file.uri, t.items[0].status], ['/media/n.jpg', 'u', 'done']);
});
test('Live Lens leaves only once, and never stays locked with nothing behind it', () => {
  const s = read('../src/chat/screens/Parity.tsx'); const body = s.slice(s.indexOf('export function LiveCamera')).split(/\nexport /)[0];
  assert.equal(/setTimeout\(\(\) => navigation\.goBack/.test(body), false); assert.match(body, /setTimeout\(leave, 600\)/);
  const src = /const leave = (\(\) => \{.*\});/.exec(body)![1];
  const run = (focused: boolean, can: boolean) => { const did: string[] = []; new Function('navigation', `(${src})()`)({ isFocused: () => focused, canGoBack: () => can, goBack: () => did.push('back'), navigate: (n: string) => did.push(n) }); return did; };
  assert.deepEqual([run(true, true), run(true, false), run(false, true), run(false, false)], [['back'], ['ChatMain'], [], []]);
});
