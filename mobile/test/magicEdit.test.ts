import { test } from 'node:test';
import assert from 'node:assert/strict';
import { makeTray } from '../src/lib/tray.ts';
import { shadesOf, underOf } from '../src/lib/shades.ts';

const photo = (n: string) => ({ uri: n, name: n, mime: 'image/jpeg', size: 1, kind: 'image' }) as any;
const made = (n: string) => ({ url: `/media/${n}.jpg`, uri: `http://x/media/${n}.jpg`, kind: 'image' }) as any;
const tray = (max: number) => makeTray({ upload: async () => ({ url: '' }), changed: () => {}, max: () => max } as any);
test('finished sizes go behind the photos, all or none', () => {
  const t = tray(3); t.add([photo('a')]); assert.equal(t.appendRemote([made('b'), made('c')]), true); assert.deepEqual(t.items.map(x => x.status), ['ready', 'done', 'done']);
  assert.equal(t.appendRemote([made('d')]), false); assert.equal(t.items.length, 3);
});
test('a magic result replaces only the photo it was made from', () => {
  const t = tray(3); t.add([photo('a'), photo('b')]); const was = t.items[0]; assert.equal(t.swapDone(was, made('m')), true);
  assert.equal(t.items[0].url, '/media/m.jpg'); assert.equal(t.items[0].id, was.id); assert.equal(t.items[1].file.uri, 'b'); assert.equal(t.swapDone(was, made('n')), false); assert.equal(t.items[0].url, '/media/m.jpg');
});
test('nothing changes while the post is being sent', () => { const t = tray(3); t.add([photo('a')]); const free = t.hold(); assert.equal(t.appendRemote([made('b')]), false); assert.equal(t.swapDone(t.items[0], made('m')), false); void free; });
test('seven shades, the colour itself in the middle', () => { const s = shadesOf('#2F6BFF'); assert.equal(s.length, 7); assert.equal(s[3], '#2F6BFF'); assert.equal(underOf('#FFFFFF'), '#0E1838'); assert.equal(underOf('#0E1838'), '#FFFFFF'); });
