// R150: ready looks, Zap looks and typing colours.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import * as K from '../src/lib/magicLooks'; import { ARTS, MAX_BLINK, THEMES, problem, type Layer } from '../src/lib/layers';
import { TYPING, typingOf } from '../src/lib/typingThemeRules'; import { contrast } from '../src/lib/contrast';
const src = (p: string) => readFileSync(new URL(p, import.meta.url), 'utf8'); const road = K.MAGIC[0], camp = K.MAGIC.find(x => x.key === 'camp')!;
test('every look uses parts that exist, fits on a Blink and has a name', () => {
  const lens = src('../src/components/Lens.tsx'), names = src('../src/components/MagicPick.tsx'); assert.equal(new Set(K.MAGIC.map(x => x.key)).size, K.MAGIC.length);
  for (const x of K.MAGIC) { assert.ok(lens.includes(`key: '${x.lens}'`), x.lens); assert.ok(x.art.every(a => ARTS.includes(a)) && (!x.theme || THEMES.includes(x.theme))); assert.match(names, new RegExp(`\\b${x.key}: \\$t`));
    const l = K.magicLayers(x, 'Hello', 'Salem'); assert.ok(l.length <= MAX_BLINK - 2); for (const y of l) assert.equal(problem([], y, { max: 10, teenPublic: false }), null); }
  for (const g of K.GROUPS) assert.ok(K.MAGIC.some(x => x.group === g)); });
test('a place is only words, never numbers', () => { assert.ok(K.magicLayers(road, 'a', 'Salem').some(l => l.tag === 'place')); assert.ok(!K.magicLayers(road, 'a', '12.1, 78.2').some(l => l.tag)); assert.equal(K.townOnly('Salem 636701'), 'Salem '); });
test('a new look replaces the last one and leaves the person’s own pieces', () => {
  const mine: Layer = { kind: 'text', value: 'mine', x: 0, y: 0 }, a = K.magicLayers(camp, 'a', null), b = K.magicLayers(road, 'b', null);
  const one = K.swapLook([mine], [], a, 10)!, two = K.swapLook(one, a, b, 10)!; assert.deepEqual(two, [mine, ...b]); assert.deepEqual(K.swapLook(two, b, [], 10), [mine]); assert.equal(K.swapLook([mine], [], a, 2), null);
  const rain: Layer = { kind: 'theme', value: 'rain', x: 0, y: 0 }, on = K.swapLook([rain], [], a, 10)!; assert.deepEqual(on.filter(l => l.kind === 'theme'), [rain]);   // their own moving theme stays…
  assert.deepEqual(K.swapLook(on, a, [], 10), [rain]); });   // …also after the look is taken off
test('admin templates: filled on the phone, skipped when a blank has nothing', () => {
  const t: any = { id: '1', type: 'location', name: 'x', text: { en: 'In {city}' }, style: { animation: 'slide', size: 26 } }, f = { now: 0, auto: { time: true, place: true } };
  assert.equal(K.templateLayer(t, 'en', f, false), null); const l = K.templateLayer(t, 'en', { ...f, city: 'Salem' }, false)!; assert.deepEqual([l.value, l.anim, l.tag, l.scale], ['In Salem', 'rise', 'place', 1]); assert.equal(K.templateLayer(t, 'en', { ...f, city: 'Salem' }, true), null); });
test('a Zap: own words replace the look’s, nothing chosen sends nothing', () => {
  assert.deepEqual(K.snapLook('none', []), {}); const l = K.snapLayers(K.magicLayers(road, 'look', null), ' hi ', 'Salem'); assert.deepEqual(l.filter(x => x.kind === 'text').map(x => x.value), ['hi', 'Salem']);
  assert.ok(K.snapLook('warm', l).look!.layers.length <= MAX_BLINK); });
test('typing colours are readable and unknown ones are ignored', () => { for (const [a, b] of Object.values(TYPING)) assert.ok(contrast(a, b) >= 4.5, a); assert.equal(typingOf('toString'), null); assert.equal(typingOf(null), null); });
test('all three switches are off until the admin turns them on', () => { const py = src('../../backend/app/config_resolver.py'); for (const k of ['magicLooks', 'snapLooks', 'typingThemes']) assert.ok(py.includes(`BASE["features"]["${k}"] = False`)); });
test('a Zap: words, the look\'s words and the town stay clear of the camera\'s buttons, and the fields fit a small phone', () => {
  const look = [{ kind: 'text' as const, value: 'Window seat', x: 0.5, y: 0.82 }];
  for (const l of [...K.snapLayers([], 'Vanakkam', 'Salem'), ...K.snapLayers(look, '', 'Salem'), ...K.snapLayers(look, 'Vanakkam', '')]) assert.ok(l.y >= 0.27 && l.y <= 0.32, `${l.value} ${l.y}`);
  const [w, t] = K.snapLayers([], 'x'.repeat(40), 'Salem'); assert.ok(t.y < w.y, 'the town is above: the words grow downwards, up to two lines');
  assert.equal(w.scale, 0.85, 'long words are smaller'); const small = [{ kind: 'text' as const, value: 'y'.repeat(30), x: 0.5, y: 0.5, scale: 0.6 }];
  assert.equal(K.snapLayers(small, 'Hi', '')[0].scale, 0.6, 'a look keeps its own smaller size'); assert.equal(K.snapLayers([{ ...small[0], scale: 1.2 }], '', '')[0].scale, 0.85, "a look's long words are smaller too"); assert.equal(K.snapLayers([], 'Vanakkam', '')[0].scale, 1.2);
  assert.equal(look[0].y, 0.82, 'the look itself is not changed');
  assert.match(readFileSync(new URL('../src/chat/screens/Parity.tsx', import.meta.url), 'utf8'), /field: \{ minWidth: 0,/);
});

test('in the editor, which copies every piece and gives it an id, a look is still replaced and taken off; a moved piece stays', async () => {
  const { lNew, lSet } = await import('../src/lib/layerDoc'); const a = K.magicLayers(camp, 'a', null), b = K.magicLayers(road, 'b', null);
  const put = (h: any, before: Layer[], next: Layer[]) => lSet(h, K.swapLook(h.now, before, next, 10) as any); const bare = (h: any) => h.now.map(({ id, ...l }: any) => l);
  let h = put(lNew(), [], a); assert.ok(h.now.every((l: any) => K.placed(l, a))); h = put(h, a, b); assert.deepEqual(bare(h), b); assert.deepEqual(put(h, b, []).now, []);
  const moved = lSet(h, h.now.map((l: any, i: number) => (i ? l : { ...l, x: 0.4 })) as any); assert.equal(put(moved, b, []).now.length, 1);
});
test('an own look keeps words, drawings and a theme, never a place, a hidden piece, a picture or an own font', () => {
  const t = (o: Partial<Layer>): Layer => ({ kind: 'text', value: ' Rain ', x: 0.5, y: 0.5, ...o });
  const out = K.ownPieces([t({ font: 'own:1', id: 'a' } as Partial<Layer>), t({ tag: 'place', value: 'Salem' }), t({ hidden: true } as Partial<Layer>), t({ kind: 'emoji' }), t({ kind: 'theme', value: 'rain' })]);
  assert.deepEqual(out.map(l => [l.kind, l.value]), [['text', 'Rain'], ['theme', 'rain']]); assert.ok(!('font' in out[0]) && !('id' in out[0]));
});
test('looks by place (placeLooks, OFF): eight kinds of place in the one list, shown only with the switch, never a town the person did not type', () => {
  const p = K.MAGIC.filter(x => x.group === 'place'); assert.equal(p.length, 8); for (const a of ['gopuram', 'lighthouse', 'arch', 'fort', 'houseboat', 'bridge']) assert.ok(p.some(x => x.art.includes(a as any)), a); assert.ok(K.GROUPS.includes('place'));
  const pick = src('../src/components/MagicPick.tsx'); assert.match(pick, /placeOn = own && f\.placeLooks === true/); assert.match(pick, /GROUPS\.filter\(x => x !== 'place' \|\| placeOn\)/);
  const l = K.magicLayers(p[0], '', 'Ooty'); assert.ok(l.some(y => y.kind === 'text' && y.tag === 'place' && y.value === 'Ooty') && !l.some(y => y.kind === 'text' && !y.tag));
  assert.ok(!K.magicLayers(p[0], '', null).some(y => y.kind === 'text'), 'no town typed: no town on the photo');
});
